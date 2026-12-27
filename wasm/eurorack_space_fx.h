/*
 * Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
 * (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.
 *
 * Stereo Rings Resonator + Clouds Space Reverb send bus for polyphonic Plaits voices.
 * Released under the MIT License (see LICENSE.MIT).
 */

#ifndef EURORACK_WASM_SPACE_FX_H_
#define EURORACK_WASM_SPACE_FX_H_

#include <cstddef>
#include <cstdint>

namespace eurorack_wasm {

struct SpaceFxSettings {
  // Rings resonator stereo send
  float rings_mix = 0.0f;         // 0.0 = bypassed .. 1.0 = wet mix
  int rings_model = 1;            // 0..5 (Modal, Sympathetic, String, FM, SympatheticQ, StringReverb)
  int rings_polyphony = 2;        // 1..4
  float rings_structure = 0.36f;  // 0.0 .. 1.0
  float rings_brightness = 0.65f; // 0.0 .. 1.0
  float rings_damping = 0.70f;    // 0.0 .. 1.0
  float rings_position = 0.35f;   // 0.0 .. 1.0

  // Clouds Dattorro/Griesinger stereo reverb send
  float clouds_mix = 0.0f;        // 0.0 = bypassed .. 1.0 = wet mix
  float clouds_time = 0.72f;      // 0.0 .. 1.0
  float clouds_diffusion = 0.625f;// 0.0 .. 1.0
  float clouds_lp = 0.70f;        // 0.0 .. 1.0
};

class EurorackSpaceFx {
 public:
  EurorackSpaceFx();
  ~EurorackSpaceFx();

  void Init(float sample_rate);
  void Reset();
  void ApplySettings(const SpaceFxSettings& settings);
  void SetRingsMixOverride(float mix);   // < 0 clears override
  void SetCloudsMixOverride(float mix);  // < 0 clears override
  void TriggerNote(float midi_note);

  // Processes up to 16 stereo frames in place.
  void ProcessSubBlock(float* io_l, float* io_r, size_t size);

 private:
  struct Impl;
  Impl* impl_;
};

}  // namespace eurorack_wasm

#endif  // EURORACK_WASM_SPACE_FX_H_
