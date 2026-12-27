# Plaits + Rings/Clouds Headless WebAssembly Engine (`plaits-wasm`)

Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.

## License & Attribution

- Upstream DSP modules (`plaits/dsp/`, `plaits/resources.cc`, `rings/dsp/`, `rings/resources.cc`, `clouds/dsp/fx/`, `stmlib/dsp/`, `stmlib/utils/`): **MIT License**, Copyright (c) 2012–2022 Émilie Gillet.
- Headless `WEB_INSTRUMENT_ABI_V1` wrapper & preset pipeline (`wasm/`, `scripts/`, `presets/`): **MIT License**, Copyright (c) 2026 Signals & Sorcery contributors.
- See [`LICENSE.MIT`](../LICENSE.MIT) in the repository root. None of the AVR or GPL hardware test/UI files in the upstream monorepo are compiled or linked.

## Architecture

- **16-voice polyphonic Plaits engine (`DEFAULT_POLYPHONY = 16`)** across all **24 Plaits 1.2 synthesis models** (`0..23`):
  - `0` Virtual Analog VCF, `1` Phase Distortion, `2..4` 6-Operator DX7 FM (Banks 1–3), `5` Wave Terrain, `6` String Machine Ensemble, `7` Chiptune
  - `8` Dual Virtual Analog, `9` Waveshaper / Wavefolder, `10` 2-Operator FM, `11` Granular Formant, `12` Harmonic Additive, `13` Wavetable, `14` Chords, `15` Vowel & Speech
  - `16` Granular Swarm, `17` Filtered Clocked Noise, `18` Particle Noise, `19` Inharmonic String, `20` Modal Resonator, `21` Analog Bass Drum, `22` Analog Snare Drum, `23` Analog Hi-Hat
- **Built-in stereo Rings + Clouds Space FX bus**:
  - Optional `rings::Part` sympathetic string / modal / dispersion resonator send (`ringsMix`, `ringsModel`, `ringsStructure`, `ringsBrightness`, `ringsDamping`, `ringsPosition`)
  - Optional `clouds::Reverb` Dattorro/Griesinger modulated stereo space (`cloudsMix`, `cloudsTime`, `cloudsDiffusion`, `cloudsLp`)
- **Fixed 16 MB WebAssembly memory** (`ALLOW_MEMORY_GROWTH=0`, `FILESYSTEM=0`) so typed-array views stay valid inside `AudioWorkletGlobalScope`.
- **AudioWorklet registration**: `plaits_headless.worklet.mjs` registers `globalThis.webInstruments["plaits-wasm"]` with `abi: 0x46574901` (`WEB_INSTRUMENT_ABI_V1`).

## Build & Smoke Test

```bash
source /path/to/emsdk/emsdk_env.sh
python3 scripts/build_preset_manifest.py
./scripts/build-wasm.sh
node scripts/smoke-test-wasm.mjs
```

Build outputs in `build-wasm/`:
- `plaits_headless.wasm`
- `plaits_headless.mjs` (ES6 module factory `createPlaitsHeadless`)
- `plaits_headless.worklet.mjs` (`globalThis.webInstruments["plaits-wasm"]`)

## C ABI (`WEB_INSTRUMENT_ABI_V1` = `0x46574901`)

| Export | Signature | Description |
|---|---|---|
| `wasm_synth_get_block_size` | `() -> i32` | Returns `32` frames (4 blocks per 128-frame Web Audio quantum). |
| `wasm_synth_create` | `(sample_rate: f32) -> i32` | Creates a 16-voice instance tuned accurately to `sample_rate`. |
| `wasm_synth_destroy` | `(handle: i32)` | Frees the instance. |
| `wasm_synth_stage_asset` | `(rel_path, bytes, len) -> i32` | Validates relative path safety and stages bytes in memory. |
| `wasm_synth_refresh_assets` | `(handle: i32)` | Signals voices to reload staged user data. |
| `wasm_synth_set_polyphony` | `(handle: i32, voices: i32)` | Clamps active voice limit (`1..16`). |
| `wasm_synth_load_preset` | `(handle: i32, bytes, len) -> i32` | Unwraps optional 60-byte `.fxp` header and loads JSON preset. |
| `wasm_synth_midi_event` | `(handle, status, d1, d2)` | Note On (`vel=0` as Off), Note Off, Pitch Bend, Sustain (CC64), All Sound/Notes Off (CC120/123), Mod Wheel (CC1), Harmonics (CC71), Decay (CC72), Cutoff/Timbre (CC74), Morph (CC16/75), Clouds Reverb (CC91), Rings Send (CC93). |
| `wasm_synth_process_32` | `(handle, out_l, out_r)` | Renders 32 stereo `f32` frames into `out_l` and `out_r`. |
| `wasm_synth_source_info` | `() -> const char*` | `"MIT https://github.com/signalsandsorcery/eurorack-wasm-headless <commit>"` |
| `wasm_synth_last_error` | `() -> const char*` | Last error message or `""`. |
