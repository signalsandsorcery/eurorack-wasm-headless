/*
 * Plaits + Rings/Clouds Headless WebAssembly C ABI Wrapper (WEB_INSTRUMENT_ABI_V1)
 *
 * Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
 * (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.
 *
 * Copyright 2012-2022, Émilie Gillet (MIT License)
 * Copyright 2026, Signals & Sorcery contributors (MIT License)
 *
 * See LICENSE.MIT in the repository root.
 */

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "plaits/dsp/dsp.h"
#include "plaits/dsp/voice.h"
#include "stmlib/utils/buffer_allocator.h"
#include "wasm/eurorack_space_fx.h"

#ifdef __EMSCRIPTEN__
#include <emscripten/emscripten.h>
#define WASM_EXPORT EMSCRIPTEN_KEEPALIVE
#else
#define WASM_EXPORT
#endif

namespace {

constexpr int32_t kAbiBlockSize = 32;
constexpr size_t kSubBlockSize = 16;  // 2 * 16 = 32 (<= plaits::kMaxBlockSize = 24)
constexpr int32_t kMaxPolyphony = 16;
constexpr int32_t kDefaultPolyphony = 16;
constexpr size_t kVoiceBufferBytes = 16384;

std::string g_last_error;
std::map<std::string, std::vector<uint8_t>> g_staged_assets;

template <typename F, typename R>
R Guarded(R on_failure, F&& fn) {
  try {
    g_last_error.clear();
    return fn();
  } catch (const std::exception& e) {
    g_last_error = e.what();
  } catch (...) {
    g_last_error = "unknown C++ exception";
  }
  return on_failure;
}

inline float Clamp(float v, float lo, float hi) {
  return v < lo ? lo : (v > hi ? hi : v);
}

bool IsSafeAssetPath(const char* rel_path) {
  if (!rel_path || rel_path[0] == '\0') {
    return false;
  }
  if (rel_path[0] == '/' || rel_path[0] == '\\') {
    return false;
  }
  std::string path(rel_path);
  if (path.find('\\') != std::string::npos) {
    return false;
  }
  size_t start = 0;
  while (start <= path.size()) {
    size_t slash = path.find('/', start);
    std::string seg = (slash == std::string::npos)
        ? path.substr(start)
        : path.substr(start, slash - start);
    if (seg.empty() || seg == "..") {
      return false;
    }
    if (slash == std::string::npos) {
      break;
    }
    start = slash + 1;
  }
  return true;
}

const uint8_t* UnwrapFxpChunk(const uint8_t* bytes, int32_t len, int32_t* out_len) {
  if (len >= 60 && std::memcmp(bytes, "CcnK", 4) == 0 &&
      std::memcmp(bytes + 8, "FPCh", 4) == 0) {
    uint32_t chunk_be = (static_cast<uint32_t>(bytes[56]) << 24) |
                        (static_cast<uint32_t>(bytes[57]) << 16) |
                        (static_cast<uint32_t>(bytes[58]) << 8) |
                        static_cast<uint32_t>(bytes[59]);
    int32_t avail = len - 60;
    int32_t actual = (static_cast<int64_t>(chunk_be) < avail)
        ? static_cast<int32_t>(chunk_be)
        : avail;
    *out_len = actual;
    return bytes + 60;
  }
  *out_len = len;
  return bytes;
}

struct PlaitsPreset {
  int engine = 0;  // 0..23
  float harmonics = 0.50f;
  float timbre = 0.52f;
  float morph = 0.45f;
  float fm_amount = 0.0f;
  float timbre_mod_amount = 0.20f;
  float morph_mod_amount = 0.0f;
  float decay = 0.50f;
  float lpg_colour = 0.60f;

  float transpose = 0.0f;
  float base_note = 60.0f;
  float keytrack = 1.0f;
  float pitch_bend_range = 2.0f;

  bool use_adsr = true;
  float attack_sec = 0.008f;
  float decay_sec = 0.35f;
  float sustain_level = 0.78f;
  float release_sec = 0.28f;

  float aux_mix = 0.25f;
  float stereo_width = 0.35f;
  float gain = 0.75f;

  eurorack_wasm::SpaceFxSettings space;
};

bool IsSelfEnvelopedEngine(int engine) {
  return (engine >= 2 && engine <= 4) || (engine >= 19 && engine <= 23);
}

// Minimal deterministic JSON value helpers for preset files.
bool FindJsonValuePos(const std::string& json, const char* key, size_t* val_pos) {
  std::string needle = std::string("\"") + key + "\"";
  size_t pos = 0;
  while (true) {
    pos = json.find(needle, pos);
    if (pos == std::string::npos) {
      return false;
    }
    size_t after = pos + needle.size();
    while (after < json.size() && std::isspace(static_cast<unsigned char>(json[after]))) {
      ++after;
    }
    if (after < json.size() && json[after] == ':') {
      ++after;
      while (after < json.size() && std::isspace(static_cast<unsigned char>(json[after]))) {
        ++after;
      }
      *val_pos = after;
      return after < json.size();
    }
    pos += needle.size();
  }
}

bool ExtractJsonFloat(const std::string& json, const char* key, float* out_val) {
  size_t pos = 0;
  if (!FindJsonValuePos(json, key, &pos)) {
    return false;
  }
  const char* start = json.c_str() + pos;
  char* end = nullptr;
  float val = std::strtof(start, &end);
  if (end == start || !std::isfinite(val)) {
    return false;
  }
  *out_val = val;
  return true;
}

bool ExtractJsonInt(const std::string& json, const char* key, int* out_val) {
  size_t pos = 0;
  if (!FindJsonValuePos(json, key, &pos)) {
    return false;
  }
  const char* start = json.c_str() + pos;
  char* end = nullptr;
  long val = std::strtol(start, &end, 10);
  if (end == start) {
    return false;
  }
  *out_val = static_cast<int>(val);
  return true;
}

bool ExtractJsonBool(const std::string& json, const char* key, bool* out_val) {
  size_t pos = 0;
  if (!FindJsonValuePos(json, key, &pos)) {
    return false;
  }
  if (json.compare(pos, 4, "true") == 0) {
    *out_val = true;
    return true;
  }
  if (json.compare(pos, 5, "false") == 0) {
    *out_val = false;
    return true;
  }
  return false;
}

bool ParsePresetBytes(const uint8_t* raw_bytes, int32_t raw_len, PlaitsPreset* out) {
  int32_t len = 0;
  const uint8_t* bytes = UnwrapFxpChunk(raw_bytes, raw_len, &len);
  if (!bytes || len <= 0) {
    g_last_error = "empty preset buffer";
    return false;
  }

  // Skip leading ASCII whitespace.
  int32_t offset = 0;
  while (offset < len && std::isspace(static_cast<unsigned char>(bytes[offset]))) {
    ++offset;
  }
  if (offset >= len || bytes[offset] != '{') {
    g_last_error = "unsupported preset format (expected JSON preset object)";
    return false;
  }

  std::string json(reinterpret_cast<const char*>(bytes + offset),
                   static_cast<size_t>(len - offset));
  if (json.find('}') == std::string::npos) {
    g_last_error = "malformed JSON preset";
    return false;
  }

  PlaitsPreset p;
  if (!ExtractJsonInt(json, "engine", &p.engine)) {
    g_last_error = "preset JSON missing required 'engine' field";
    return false;
  }
  p.engine = std::max(0, std::min(plaits::kMaxEngines - 1, p.engine));

  ExtractJsonFloat(json, "harmonics", &p.harmonics);
  ExtractJsonFloat(json, "timbre", &p.timbre);
  ExtractJsonFloat(json, "morph", &p.morph);
  ExtractJsonFloat(json, "fmAmount", &p.fm_amount);
  ExtractJsonFloat(json, "timbreModAmount", &p.timbre_mod_amount);
  ExtractJsonFloat(json, "morphModAmount", &p.morph_mod_amount);
  ExtractJsonFloat(json, "decay", &p.decay);
  ExtractJsonFloat(json, "lpgColour", &p.lpg_colour);

  ExtractJsonFloat(json, "transpose", &p.transpose);
  ExtractJsonFloat(json, "baseNote", &p.base_note);
  ExtractJsonFloat(json, "keytrack", &p.keytrack);
  ExtractJsonFloat(json, "pitchBendRange", &p.pitch_bend_range);

  p.use_adsr = !IsSelfEnvelopedEngine(p.engine);
  ExtractJsonBool(json, "useAdsr", &p.use_adsr);
  ExtractJsonFloat(json, "attack", &p.attack_sec);
  ExtractJsonFloat(json, "envDecay", &p.decay_sec);
  ExtractJsonFloat(json, "sustain", &p.sustain_level);
  ExtractJsonFloat(json, "release", &p.release_sec);

  ExtractJsonFloat(json, "auxMix", &p.aux_mix);
  ExtractJsonFloat(json, "stereoWidth", &p.stereo_width);
  ExtractJsonFloat(json, "gain", &p.gain);

  // Space / Resonator send fields
  ExtractJsonFloat(json, "ringsMix", &p.space.rings_mix);
  ExtractJsonInt(json, "ringsModel", &p.space.rings_model);
  ExtractJsonInt(json, "ringsPolyphony", &p.space.rings_polyphony);
  ExtractJsonFloat(json, "ringsStructure", &p.space.rings_structure);
  ExtractJsonFloat(json, "ringsBrightness", &p.space.rings_brightness);
  ExtractJsonFloat(json, "ringsDamping", &p.space.rings_damping);
  ExtractJsonFloat(json, "ringsPosition", &p.space.rings_position);

  ExtractJsonFloat(json, "cloudsMix", &p.space.clouds_mix);
  ExtractJsonFloat(json, "cloudsTime", &p.space.clouds_time);
  ExtractJsonFloat(json, "cloudsDiffusion", &p.space.clouds_diffusion);
  ExtractJsonFloat(json, "cloudsLp", &p.space.clouds_lp);

  // Clamp ranges
  p.harmonics = Clamp(p.harmonics, 0.0f, 1.0f);
  p.timbre = Clamp(p.timbre, 0.0f, 1.0f);
  p.morph = Clamp(p.morph, 0.0f, 1.0f);
  p.fm_amount = Clamp(p.fm_amount, -1.0f, 1.0f);
  p.timbre_mod_amount = Clamp(p.timbre_mod_amount, -1.0f, 1.0f);
  p.morph_mod_amount = Clamp(p.morph_mod_amount, -1.0f, 1.0f);
  p.decay = Clamp(p.decay, 0.0f, 1.0f);
  p.lpg_colour = Clamp(p.lpg_colour, 0.0f, 1.0f);

  p.transpose = Clamp(p.transpose, -36.0f, 36.0f);
  p.base_note = Clamp(p.base_note, 12.0f, 108.0f);
  p.keytrack = Clamp(p.keytrack, 0.0f, 1.5f);
  p.pitch_bend_range = Clamp(p.pitch_bend_range, 0.0f, 24.0f);

  p.attack_sec = Clamp(p.attack_sec, 0.001f, 5.0f);
  p.decay_sec = Clamp(p.decay_sec, 0.005f, 8.0f);
  p.sustain_level = Clamp(p.sustain_level, 0.0f, 1.0f);
  p.release_sec = Clamp(p.release_sec, 0.005f, 10.0f);

  p.aux_mix = Clamp(p.aux_mix, 0.0f, 1.0f);
  p.stereo_width = Clamp(p.stereo_width, 0.0f, 1.0f);
  p.gain = Clamp(p.gain, 0.05f, 2.0f);

  *out = p;
  return true;
}

enum class EnvStage : uint8_t {
  kIdle = 0,
  kAttack,
  kDecay,
  kSustain,
  kRelease,
};

struct VoiceSlot {
  alignas(4) char buffer[kVoiceBufferBytes];
  stmlib::BufferAllocator allocator;
  plaits::Voice voice;

  bool active = false;
  bool gate = false;
  bool sustained = false;
  int midi_note = 60;
  float velocity = 0.8f;
  uint64_t age = 0;

  int retrig_low_blocks = 0;
  int min_active_blocks = 0;
  int silent_blocks = 0;

  EnvStage env_stage = EnvStage::kIdle;
  float env_level = 0.0f;

  void InitVoice() {
    std::memset(buffer, 0, sizeof(buffer));
    allocator.Init(buffer, sizeof(buffer));
    voice.Init(&allocator);
    active = false;
    gate = false;
    sustained = false;
    retrig_low_blocks = 0;
    min_active_blocks = 0;
    silent_blocks = 0;
    env_stage = EnvStage::kIdle;
    env_level = 0.0f;
  }
};

struct PlaitsWasmSynth {
  float sample_rate = 48000.0f;
  float sr_pitch_offset = 0.0f;
  int32_t polyphony_limit = kDefaultPolyphony;
  uint64_t voice_counter = 0;

  PlaitsPreset preset;
  VoiceSlot voices[kMaxPolyphony];
  eurorack_wasm::EurorackSpaceFx space_fx;

  // Performance controllers
  bool sustain_pedal = false;
  float pitch_bend_norm = 0.0f;   // -1.0 .. +1.0
  float mod_wheel = 0.0f;         // 0.0 .. 1.0
  float cc_harmonics_offset = 0.0f;
  float cc_timbre_offset = 0.0f;
  float cc_morph_offset = 0.0f;
  float cc_decay_offset = 0.0f;
  float channel_volume = 1.0f;
  float lfo_phase = 0.0f;

  explicit PlaitsWasmSynth(float sr) {
    sample_rate = (sr > 0.0f) ? sr : 48000.0f;
    sr_pitch_offset = 12.0f * std::log2(plaits::kCorrectedSampleRate / sample_rate);
    for (int i = 0; i < kMaxPolyphony; ++i) {
      voices[i].InitVoice();
    }
    space_fx.Init(sample_rate);
    space_fx.ApplySettings(preset.space);
  }

  void ResetControllers() {
    sustain_pedal = false;
    pitch_bend_norm = 0.0f;
    mod_wheel = 0.0f;
    cc_harmonics_offset = 0.0f;
    cc_timbre_offset = 0.0f;
    cc_morph_offset = 0.0f;
    cc_decay_offset = 0.0f;
    channel_volume = 1.0f;
    space_fx.SetRingsMixOverride(-1.0f);
    space_fx.SetCloudsMixOverride(-1.0f);
  }

  void AllNotesOff() {
    sustain_pedal = false;
    for (int i = 0; i < kMaxPolyphony; ++i) {
      if (voices[i].active) {
        voices[i].gate = false;
        voices[i].sustained = false;
        if (voices[i].env_stage != EnvStage::kIdle) {
          voices[i].env_stage = EnvStage::kRelease;
        }
      }
    }
  }

  void AllSoundOff() {
    sustain_pedal = false;
    for (int i = 0; i < kMaxPolyphony; ++i) {
      voices[i].InitVoice();
    }
    space_fx.Reset();
  }

  int AllocateVoice(int note) {
    const int limit = std::max(1, std::min(kMaxPolyphony, polyphony_limit));

    // 1. Retrigger same MIDI note if already sounding.
    for (int i = 0; i < limit; ++i) {
      if (voices[i].active && voices[i].midi_note == note) {
        return i;
      }
    }
    // 2. Any inactive voice slot.
    for (int i = 0; i < limit; ++i) {
      if (!voices[i].active) {
        return i;
      }
    }
    // 3. Oldest released voice.
    int best_released = -1;
    uint64_t oldest_released_age = UINT64_MAX;
    for (int i = 0; i < limit; ++i) {
      if (!voices[i].gate && voices[i].age < oldest_released_age) {
        oldest_released_age = voices[i].age;
        best_released = i;
      }
    }
    if (best_released >= 0) {
      return best_released;
    }
    // 4. Oldest active voice.
    int best_any = 0;
    uint64_t oldest_any_age = voices[0].age;
    for (int i = 1; i < limit; ++i) {
      if (voices[i].age < oldest_any_age) {
        oldest_any_age = voices[i].age;
        best_any = i;
      }
    }
    return best_any;
  }

  void NoteOn(int note, int velocity) {
    int idx = AllocateVoice(note);
    VoiceSlot& slot = voices[idx];
    const bool was_active = slot.active;

    slot.active = true;
    slot.gate = true;
    slot.sustained = false;
    slot.midi_note = note;
    slot.velocity = Clamp(static_cast<float>(velocity) / 127.0f, 0.05f, 1.0f);
    slot.age = ++voice_counter;

    // Ensure trigger_delay_ (5 blocks) sees a clean 0 -> 1 edge if voice was stolen mid-gate.
    slot.retrig_low_blocks = was_active ? (plaits::kTriggerDelay + 2) : 0;
    slot.min_active_blocks = 240;  // ~80 ms minimum active window
    slot.silent_blocks = 0;
    slot.env_stage = EnvStage::kAttack;
    if (!was_active) {
      slot.env_level = 0.0f;
    }

    float effective_note = preset.base_note +
        (static_cast<float>(note) - preset.base_note) * preset.keytrack +
        preset.transpose;
    space_fx.TriggerNote(effective_note);
  }

  void NoteOff(int note) {
    for (int i = 0; i < kMaxPolyphony; ++i) {
      VoiceSlot& slot = voices[i];
      if (slot.active && slot.gate && slot.midi_note == note) {
        if (sustain_pedal) {
          slot.sustained = true;
        } else {
          slot.gate = false;
          slot.env_stage = EnvStage::kRelease;
        }
      }
    }
  }

  float StepEnvelope(VoiceSlot& slot, float block_dt) {
    switch (slot.env_stage) {
      case EnvStage::kIdle:
        slot.env_level = 0.0f;
        break;
      case EnvStage::kAttack: {
        float rate = block_dt / std::max(0.001f, preset.attack_sec);
        slot.env_level += rate;
        if (slot.env_level >= 1.0f) {
          slot.env_level = 1.0f;
          slot.env_stage = EnvStage::kDecay;
        }
        break;
      }
      case EnvStage::kDecay: {
        float coeff = std::exp(-block_dt / std::max(0.004f, preset.decay_sec * 0.35f));
        slot.env_level = preset.sustain_level +
                         (slot.env_level - preset.sustain_level) * coeff;
        if (std::fabs(slot.env_level - preset.sustain_level) < 0.0005f) {
          slot.env_level = preset.sustain_level;
          slot.env_stage = EnvStage::kSustain;
        }
        break;
      }
      case EnvStage::kSustain:
        slot.env_level = preset.sustain_level;
        if (!slot.gate) {
          slot.env_stage = EnvStage::kRelease;
        }
        break;
      case EnvStage::kRelease: {
        float coeff = std::exp(-block_dt / std::max(0.004f, preset.release_sec * 0.35f));
        slot.env_level *= coeff;
        if (slot.env_level < 0.0003f) {
          slot.env_level = 0.0f;
          slot.env_stage = EnvStage::kIdle;
        }
        break;
      }
    }
    return slot.env_level;
  }

  void RenderSubBlock(float* sub_l, float* sub_r) {
    std::fill(sub_l, sub_l + kSubBlockSize, 0.0f);
    std::fill(sub_r, sub_r + kSubBlockSize, 0.0f);

    const float block_dt = static_cast<float>(kSubBlockSize) / sample_rate;
    lfo_phase += 5.2f * block_dt;
    if (lfo_phase >= 1.0f) {
      lfo_phase -= 1.0f;
    }
    const float vibrato_semitones =
        (mod_wheel * 0.35f) * std::sin(lfo_phase * 6.28318530718f);

    plaits::Patch patch;
    patch.engine = preset.engine;
    patch.harmonics = Clamp(preset.harmonics + cc_harmonics_offset, 0.0f, 1.0f);
    patch.timbre = Clamp(preset.timbre + cc_timbre_offset + mod_wheel * 0.15f, 0.0f, 1.0f);
    patch.morph = Clamp(preset.morph + cc_morph_offset + mod_wheel * 0.20f, 0.0f, 1.0f);
    patch.frequency_modulation_amount = preset.fm_amount;
    patch.timbre_modulation_amount = preset.timbre_mod_amount;
    patch.morph_modulation_amount = preset.morph_mod_amount;
    patch.decay = Clamp(preset.decay + cc_decay_offset, 0.0f, 1.0f);
    patch.lpg_colour = Clamp(preset.lpg_colour + cc_timbre_offset * 0.35f, 0.0f, 1.0f);

    const bool self_enveloped = IsSelfEnvelopedEngine(preset.engine);
    const bool adsr_mode = preset.use_adsr && !self_enveloped;
    const int limit = std::max(1, std::min(kMaxPolyphony, polyphony_limit));

    // Gentle polyphonic headroom scaling so chords never clip harshly.
    const float voice_headroom = preset.gain * channel_volume * 0.48f;

    for (int i = 0; i < kMaxPolyphony; ++i) {
      VoiceSlot& slot = voices[i];
      if (!slot.active) {
        continue;
      }
      if (i >= limit && slot.gate) {
        slot.gate = false;
        slot.env_stage = EnvStage::kRelease;
      }

      float effective_note = preset.base_note +
          (static_cast<float>(slot.midi_note) - preset.base_note) * preset.keytrack +
          preset.transpose +
          pitch_bend_norm * preset.pitch_bend_range +
          vibrato_semitones +
          sr_pitch_offset;
      patch.note = Clamp(effective_note, 0.0f, 127.0f);

      float env = StepEnvelope(slot, block_dt);

      plaits::Modulations mod{};
      mod.engine = 0.0f;
      mod.note = 0.0f;
      mod.frequency = 0.0f;
      mod.harmonics = 0.0f;
      mod.timbre = 0.0f;
      mod.morph = 0.0f;
      mod.frequency_patched = false;
      mod.timbre_patched = false;
      mod.morph_patched = false;
      mod.trigger_patched = true;

      if (slot.retrig_low_blocks > 0) {
        mod.trigger = 0.0f;
        --slot.retrig_low_blocks;
      } else {
        mod.trigger = slot.gate ? 1.0f : 0.0f;
      }

      if (adsr_mode) {
        mod.level_patched = true;
        mod.level = env * (0.35f + 0.65f * slot.velocity);
      } else if (self_enveloped) {
        mod.level_patched = true;
        mod.level = slot.velocity;
      } else {
        // Authentic Buchla LPG ping mode
        mod.level_patched = false;
        mod.level = slot.velocity;
      }

      plaits::Voice::Frame frames[kSubBlockSize];
      slot.voice.Render(patch, mod, frames, kSubBlockSize);

      // Stereo voice panning + out/aux blending
      const float voice_bias = ((i & 1) == 0 ? -1.0f : 1.0f) *
                               (0.25f + 0.15f * static_cast<float>(i % 4)) *
                               preset.stereo_width;
      const float pan = Clamp(0.5f + 0.5f * voice_bias, 0.05f, 0.95f);
      const float gain_l = std::sqrt(1.0f - pan);
      const float gain_r = std::sqrt(pan);

      const float vel_scale = (!adsr_mode && !self_enveloped)
          ? (0.35f + 0.65f * slot.velocity)
          : 1.0f;
      // For self-enveloped non-DX7 percussive voices or ADSR release safety
      const float post_gain = voice_headroom * vel_scale * (1.0f / 32768.0f);
      const float main_mix = 1.0f - 0.45f * preset.aux_mix;
      const float aux_mix = preset.aux_mix;
      const float width = preset.stereo_width;

      float block_peak = 0.0f;
      for (size_t s = 0; s < kSubBlockSize; ++s) {
        const float out_s = static_cast<float>(frames[s].out) * post_gain;
        const float aux_s = static_cast<float>(frames[s].aux) * post_gain;

        // Stereo spread: when stereo_width > 0, out leans toward one side and aux toward the other.
        const float sig_l = out_s * main_mix + aux_s * aux_mix * (1.0f - 0.35f * width);
        const float sig_r = out_s * main_mix * (1.0f - 0.25f * width * aux_mix) +
                            aux_s * aux_mix * (1.0f + 0.35f * width);

        const float vl = sig_l * gain_l * 1.41421356f;
        const float vr = sig_r * gain_r * 1.41421356f;
        sub_l[s] += vl;
        sub_r[s] += vr;

        float mag = std::max(std::fabs(vl), std::fabs(vr));
        if (mag > block_peak) {
          block_peak = mag;
        }
      }

      if (slot.min_active_blocks > 0) {
        --slot.min_active_blocks;
      } else if (!slot.gate) {
        if (adsr_mode) {
          if (slot.env_stage == EnvStage::kIdle && block_peak < 1e-5f) {
            ++slot.silent_blocks;
          } else {
            slot.silent_blocks = 0;
          }
        } else {
          if (block_peak < 1e-5f) {
            ++slot.silent_blocks;
          } else {
            slot.silent_blocks = 0;
          }
        }
        if (slot.silent_blocks >= 48) {
          slot.active = false;
          slot.env_stage = EnvStage::kIdle;
        }
      }
    }

    // Optional Rings sympathetic resonator + Clouds modulated stereo space
    space_fx.ProcessSubBlock(sub_l, sub_r, kSubBlockSize);

    // Gentle soft-clipping output guard against multi-voice resonance peaks
    for (size_t s = 0; s < kSubBlockSize; ++s) {
      float l = sub_l[s];
      float r = sub_r[s];
      if (!std::isfinite(l)) l = 0.0f;
      if (!std::isfinite(r)) r = 0.0f;
      sub_l[s] = stmlib::SoftClip(l);
      sub_r[s] = stmlib::SoftClip(r);
    }
  }
};

}  // namespace

extern "C" {

WASM_EXPORT int32_t wasm_synth_get_block_size() {
  return kAbiBlockSize;
}

WASM_EXPORT void* wasm_synth_create(float sample_rate) {
  return Guarded(static_cast<void*>(nullptr), [sample_rate]() -> void* {
    auto inst = std::make_unique<PlaitsWasmSynth>(sample_rate);
    return static_cast<void*>(inst.release());
  });
}

WASM_EXPORT void wasm_synth_destroy(void* handle) {
  if (!handle) {
    return;
  }
  auto* inst = static_cast<PlaitsWasmSynth*>(handle);
  delete inst;
}

WASM_EXPORT int32_t wasm_synth_stage_asset(const char* rel_path,
                                           const uint8_t* bytes,
                                           int32_t len) {
  if (!IsSafeAssetPath(rel_path) || (!bytes && len > 0) || len < 0) {
    g_last_error = "invalid asset path or buffer";
    return 0;
  }
  return Guarded(static_cast<int32_t>(0), [&]() -> int32_t {
    if (len == 0) {
      g_staged_assets[rel_path] = {};
    } else {
      g_staged_assets[rel_path].assign(bytes, bytes + len);
    }
    return 1;
  });
}

WASM_EXPORT void wasm_synth_refresh_assets(void* handle) {
  if (!handle) {
    return;
  }
  auto* inst = static_cast<PlaitsWasmSynth*>(handle);
  Guarded(false, [inst]() {
    for (int i = 0; i < kMaxPolyphony; ++i) {
      inst->voices[i].voice.ReloadUserData();
    }
    return true;
  });
}

WASM_EXPORT void wasm_synth_set_polyphony(void* handle, int32_t voices) {
  if (!handle || voices < 1) {
    return;
  }
  auto* inst = static_cast<PlaitsWasmSynth*>(handle);
  inst->polyphony_limit = std::max<int32_t>(1, std::min<int32_t>(kMaxPolyphony, voices));
}

WASM_EXPORT int32_t wasm_synth_load_preset(void* handle,
                                           const uint8_t* bytes,
                                           int32_t len) {
  if (!handle || !bytes || len <= 0) {
    g_last_error = "invalid handle or preset buffer";
    return 0;
  }
  auto* inst = static_cast<PlaitsWasmSynth*>(handle);
  return Guarded(static_cast<int32_t>(0), [=]() -> int32_t {
    PlaitsPreset parsed;
    if (!ParsePresetBytes(bytes, len, &parsed)) {
      return 0;
    }
    inst->AllSoundOff();
    inst->ResetControllers();
    inst->preset = parsed;
    inst->space_fx.ApplySettings(parsed.space);
    return 1;
  });
}

WASM_EXPORT void wasm_synth_midi_event(void* handle,
                                       int32_t status,
                                       int32_t data1,
                                       int32_t data2) {
  if (!handle) {
    return;
  }
  auto* inst = static_cast<PlaitsWasmSynth*>(handle);

  const int msg = status & 0xF0;
  const int d1 = data1 & 0x7F;
  const int d2 = data2 & 0x7F;

  switch (msg) {
    case 0x80:  // Note Off
      inst->NoteOff(d1);
      break;
    case 0x90:  // Note On (vel=0 -> Note Off)
      if (d2 == 0) {
        inst->NoteOff(d1);
      } else {
        inst->NoteOn(d1, d2);
      }
      break;
    case 0xB0:  // Control Change
      switch (d1) {
        case 1:  // Mod Wheel
          inst->mod_wheel = static_cast<float>(d2) / 127.0f;
          break;
        case 7:  // Channel Volume
          inst->channel_volume = static_cast<float>(d2) / 127.0f;
          break;
        case 16:
        case 75:  // Morph
          inst->cc_morph_offset = (static_cast<float>(d2) - 64.0f) / 64.0f;
          break;
        case 64:  // Sustain Pedal
          inst->sustain_pedal = (d2 >= 64);
          if (!inst->sustain_pedal) {
            for (int i = 0; i < kMaxPolyphony; ++i) {
              if (inst->voices[i].active && inst->voices[i].sustained) {
                inst->voices[i].sustained = false;
                inst->voices[i].gate = false;
                inst->voices[i].env_stage = EnvStage::kRelease;
              }
            }
          }
          break;
        case 71:  // Harmonics / Resonance
          inst->cc_harmonics_offset = (static_cast<float>(d2) - 64.0f) / 64.0f;
          break;
        case 72:  // Decay / Release
          inst->cc_decay_offset = (static_cast<float>(d2) - 64.0f) / 64.0f;
          break;
        case 74:  // Brightness / Cutoff / Timbre
          inst->cc_timbre_offset = (static_cast<float>(d2) - 64.0f) / 64.0f;
          break;
        case 91:  // Reverb Send (Clouds)
          inst->space_fx.SetCloudsMixOverride(static_cast<float>(d2) / 127.0f);
          break;
        case 93:  // Resonator Send (Rings)
          inst->space_fx.SetRingsMixOverride(static_cast<float>(d2) / 127.0f);
          break;
        case 120:  // All Sound Off
          inst->AllSoundOff();
          break;
        case 121:  // Reset All Controllers
          inst->ResetControllers();
          break;
        case 123:  // All Notes Off
          inst->AllNotesOff();
          break;
        default:
          break;
      }
      break;
    case 0xE0: {  // Pitch Bend
      const int value14 = ((d2 << 7) | d1) - 8192;
      inst->pitch_bend_norm = static_cast<float>(value14) / 8192.0f;
      break;
    }
    default:
      break;
  }
}

WASM_EXPORT void wasm_synth_process_32(void* handle, float* out_l, float* out_r) {
  if (!handle || !out_l || !out_r) {
    return;
  }
  auto* inst = static_cast<PlaitsWasmSynth*>(handle);
  inst->RenderSubBlock(out_l, out_r);
  inst->RenderSubBlock(out_l + kSubBlockSize, out_r + kSubBlockSize);
}

WASM_EXPORT const char* wasm_synth_last_error() {
  return g_last_error.c_str();
}

WASM_EXPORT const char* wasm_synth_source_info() {
#ifndef PLAITS_WASM_SOURCE_COMMIT
#define PLAITS_WASM_SOURCE_COMMIT "unknown"
#endif
#ifndef PLAITS_WASM_SOURCE_URL
#define PLAITS_WASM_SOURCE_URL "https://github.com/signalsandsorcery/eurorack-wasm-headless"
#endif
  return "MIT " PLAITS_WASM_SOURCE_URL " " PLAITS_WASM_SOURCE_COMMIT;
}

}  // extern "C"
