/*
 * Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
 * (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.
 *
 * Stereo Rings Resonator + Clouds Space Reverb send bus for polyphonic Plaits voices.
 * Released under the MIT License (see LICENSE.MIT).
 */

#include "wasm/eurorack_space_fx.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#include "rings/dsp/part.h"
#include "clouds/dsp/frame.h"
#include "clouds/dsp/fx/reverb.h"

namespace eurorack_wasm {

namespace {

inline float Clamp01(float v) {
  return v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
}

}  // namespace

struct EurorackSpaceFx::Impl {
  uint16_t rings_reverb_buffer[32768];
  uint16_t clouds_reverb_buffer[16384];

  rings::Part rings_part;
  clouds::Reverb clouds_reverb;

  SpaceFxSettings settings;
  float rings_mix_override = -1.0f;
  float clouds_mix_override = -1.0f;

  float sr_pitch_offset = 0.0f;
  float current_note = 60.0f;
  bool pending_strum = false;
};

EurorackSpaceFx::EurorackSpaceFx() : impl_(new Impl()) {}

EurorackSpaceFx::~EurorackSpaceFx() {
  delete impl_;
}

void EurorackSpaceFx::Init(float sample_rate) {
  if (sample_rate <= 0.0f) {
    sample_rate = 48000.0f;
  }
  impl_->sr_pitch_offset = 12.0f * std::log2(48000.0f / sample_rate);
  std::memset(impl_->rings_reverb_buffer, 0, sizeof(impl_->rings_reverb_buffer));
  std::memset(impl_->clouds_reverb_buffer, 0, sizeof(impl_->clouds_reverb_buffer));

  impl_->rings_part.Init(impl_->rings_reverb_buffer);
  impl_->rings_part.set_polyphony(2);
  impl_->rings_part.set_model(rings::RESONATOR_MODEL_SYMPATHETIC_STRING);

  impl_->clouds_reverb.Init(impl_->clouds_reverb_buffer);
  impl_->clouds_reverb.set_input_gain(0.22f);
  impl_->clouds_reverb.set_amount(0.0f);
  impl_->clouds_reverb.set_time(0.72f);
  impl_->clouds_reverb.set_diffusion(0.625f);
  impl_->clouds_reverb.set_lp(0.70f);

  impl_->current_note = 60.0f;
  impl_->pending_strum = false;
  ApplySettings(SpaceFxSettings{});
}

void EurorackSpaceFx::Reset() {
  std::memset(impl_->rings_reverb_buffer, 0, sizeof(impl_->rings_reverb_buffer));
  std::memset(impl_->clouds_reverb_buffer, 0, sizeof(impl_->clouds_reverb_buffer));
  impl_->rings_part.Init(impl_->rings_reverb_buffer);
  impl_->clouds_reverb.Init(impl_->clouds_reverb_buffer);
  impl_->clouds_reverb.set_input_gain(0.22f);
  ApplySettings(impl_->settings);
  impl_->pending_strum = false;
}

void EurorackSpaceFx::ApplySettings(const SpaceFxSettings& s) {
  impl_->settings = s;
  impl_->settings.rings_mix = Clamp01(s.rings_mix);
  impl_->settings.rings_structure = Clamp01(s.rings_structure);
  impl_->settings.rings_brightness = Clamp01(s.rings_brightness);
  impl_->settings.rings_damping = Clamp01(s.rings_damping);
  impl_->settings.rings_position = Clamp01(s.rings_position);

  int model = std::max(0, std::min(5, s.rings_model));
  int poly = std::max(1, std::min(4, s.rings_polyphony));
  impl_->settings.rings_model = model;
  impl_->settings.rings_polyphony = poly;

  impl_->rings_part.set_polyphony(poly);
  impl_->rings_part.set_model(static_cast<rings::ResonatorModel>(model));

  impl_->settings.clouds_mix = Clamp01(s.clouds_mix);
  impl_->settings.clouds_time = Clamp01(s.clouds_time);
  impl_->settings.clouds_diffusion = Clamp01(s.clouds_diffusion);
  impl_->settings.clouds_lp = Clamp01(s.clouds_lp);

  impl_->clouds_reverb.set_time(impl_->settings.clouds_time);
  impl_->clouds_reverb.set_diffusion(impl_->settings.clouds_diffusion);
  impl_->clouds_reverb.set_lp(impl_->settings.clouds_lp);
}

void EurorackSpaceFx::SetRingsMixOverride(float mix) {
  impl_->rings_mix_override = mix < 0.0f ? -1.0f : Clamp01(mix);
}

void EurorackSpaceFx::SetCloudsMixOverride(float mix) {
  impl_->clouds_mix_override = mix < 0.0f ? -1.0f : Clamp01(mix);
}

void EurorackSpaceFx::TriggerNote(float midi_note) {
  float corrected = midi_note + impl_->sr_pitch_offset;
  if (corrected < 12.0f) corrected = 12.0f;
  if (corrected > 108.0f) corrected = 108.0f;
  impl_->current_note = corrected;
  impl_->pending_strum = true;
}

void EurorackSpaceFx::ProcessSubBlock(float* io_l, float* io_r, size_t size) {
  if (size == 0 || size > rings::kMaxBlockSize) {
    return;
  }

  const float rings_mix = impl_->rings_mix_override >= 0.0f
      ? impl_->rings_mix_override
      : impl_->settings.rings_mix;

  if (rings_mix > 0.0001f) {
    float exciter[rings::kMaxBlockSize];
    float rings_out[rings::kMaxBlockSize];
    float rings_aux[rings::kMaxBlockSize];

    for (size_t i = 0; i < size; ++i) {
      exciter[i] = 0.28f * (io_l[i] + io_r[i]);
    }

    rings::Patch patch;
    patch.structure = impl_->settings.rings_structure;
    patch.brightness = impl_->settings.rings_brightness;
    patch.damping = impl_->settings.rings_damping;
    patch.position = impl_->settings.rings_position;

    rings::PerformanceState perf;
    perf.strum = impl_->pending_strum;
    impl_->pending_strum = false;
    perf.internal_exciter = false;
    perf.internal_strum = false;
    perf.internal_note = true;
    perf.tonic = 36.0f;
    perf.note = impl_->current_note - 36.0f;
    perf.fm = 0.0f;
    int32_t chord_idx = static_cast<int32_t>(patch.structure * 10.0f);
    if (chord_idx < 0) chord_idx = 0;
    if (chord_idx > 10) chord_idx = 10;
    perf.chord = chord_idx;

    impl_->rings_part.Process(perf, patch, exciter, rings_out, rings_aux, size);

    const float dry = 1.0f - 0.35f * rings_mix;
    for (size_t i = 0; i < size; ++i) {
      io_l[i] = io_l[i] * dry + rings_out[i] * rings_mix * 0.65f;
      io_r[i] = io_r[i] * dry + rings_aux[i] * rings_mix * 0.65f;
    }
  } else {
    impl_->pending_strum = false;
  }

  const float clouds_mix = impl_->clouds_mix_override >= 0.0f
      ? impl_->clouds_mix_override
      : impl_->settings.clouds_mix;

  if (clouds_mix > 0.0001f) {
    clouds::FloatFrame frames[clouds::kMaxBlockSize];
    for (size_t i = 0; i < size; ++i) {
      frames[i].l = io_l[i];
      frames[i].r = io_r[i];
    }
    impl_->clouds_reverb.set_amount(clouds_mix);
    impl_->clouds_reverb.Process(frames, size);
    for (size_t i = 0; i < size; ++i) {
      io_l[i] = frames[i].l;
      io_r[i] = frames[i].r;
    }
  }
}

}  // namespace eurorack_wasm
