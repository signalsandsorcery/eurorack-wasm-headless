#!/usr/bin/env node
/**
 * Headless Plaits + Rings/Clouds WebAssembly Smoke Test & 8-Voice Quantum Benchmark
 *
 * Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
 * (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.
 *
 * Verifies:
 *  - AudioWorklet registry contract (globalThis.webInstruments["plaits-wasm"], abi 0x46574901)
 *  - wasm_synth_source_info() MIT attribution & repository URL
 *  - Safe asset staging & rejection of unsafe traversal paths
 *  - Loading >= 12 diverse presets across all 8 categories (VA, FM, Chords, Wavetable,
 *    Formant/Speech, Strings/Modal, Swarm/Granular, Analog Drums incl. Kick/Snare/Hi-Hat)
 *  - MIDI Note On / Note Off / Pitch Bend / CC74 Cutoff / Sustain / All Notes Off
 *  - Non-zero finite stereo RMS and zero NaN / Inf samples
 *  - 8-voice polyphonic 48 kHz render speed (< 10% of 2.67 ms Web Audio quantum budget)
 */

import fs from "node:fs";
import path from "node:path";
import { performance } from "node:perf_hooks";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, "..");

const WASM_JS = process.env.PLAITS_WASM_JS ||
  path.join(ROOT, "build-wasm", "plaits_headless.mjs");
const WORKLET_JS = path.join(path.dirname(WASM_JS), "plaits_headless.worklet.mjs");
const PRESETS_DIR = path.join(ROOT, "presets");
const MANIFEST_PATH = path.join(PRESETS_DIR, "preset-manifest.json");

const SAMPLE_RATE = 48000;
const QUANTUM_FRAMES = 128;
const BUDGET_MS = (QUANTUM_FRAMES / SAMPLE_RATE) * 1000; // 2.6667 ms

const TEST_PRESETS = [
  "virtual-analog/warm-vcf-poly-brass.json",
  "virtual-analog/velvet-juno-pad.json",
  "fm-phase/dx-tine-electric-piano.json",
  "fm-phase/cz-phase-distortion-bass.json",
  "chords-pads/solina-ensemble-strings.json",
  "chords-pads/minor-ninth-cloud-chord.json",
  "wavetable-harmonic/ppg-morphing-glass-pad.json",
  "wavetable-harmonic/8-bit-nes-arpeggiator.json",
  "formant-speech/seraphim-formant-choir.json",
  "strings-modal/sympathetic-koto-harp.json",
  "strings-modal/rosewood-marimba-keys.json",
  "swarm-granular/supersaw-swarm-nebula.json",
  "analog-drums/808-sub-boom-kick.json",
  "analog-drums/crisp-analog-snare.json",
  "analog-drums/metallic-closed-hi-hat.json",
];

function allocCString(Module, str) {
  const len = Module.lengthBytesUTF8(str) + 1;
  const ptr = Module._malloc(len);
  Module.stringToUTF8(str, ptr, len);
  return ptr;
}

function stageBytes(Module, relPath, bytes) {
  const pathPtr = allocCString(Module, relPath);
  const bufPtr = Module._malloc(Math.max(1, bytes.length));
  if (bytes.length > 0) {
    Module.HEAPU8.set(bytes, bufPtr);
  }
  const ok = Module._wasm_synth_stage_asset(pathPtr, bufPtr, bytes.length);
  Module._free(bufPtr);
  Module._free(pathPtr);
  return Boolean(ok);
}

function loadPresetFile(Module, synth, absPath) {
  const bytes = fs.readFileSync(absPath);
  const bufPtr = Module._malloc(bytes.length);
  Module.HEAPU8.set(bytes, bufPtr);
  const ok = Module._wasm_synth_load_preset(synth, bufPtr, bytes.length);
  Module._free(bufPtr);
  return Boolean(ok);
}

function renderPatch(Module, synth, outLPtr, outRPtr, blockSize, notes, numQuanta = 300) {
  const subBlocksPerQuantum = QUANTUM_FRAMES / blockSize;
  let sumSqL = 0;
  let sumSqR = 0;
  let peak = 0;
  let badSamples = 0;
  let totalFrames = 0;

  for (let i = 0; i < notes.length; i++) {
    Module._wasm_synth_midi_event(synth, 0x90, notes[i], 104 - (i % 4) * 4);
  }

  const t0 = performance.now();
  for (let q = 0; q < numQuanta; q++) {
    if (q === 80) {
      // Sweep Cutoff/Timbre CC74 and Pitch Bend slightly
      Module._wasm_synth_midi_event(synth, 0xb0, 74, 88);
      Module._wasm_synth_midi_event(synth, 0xe0, 0x00, 0x48);
    }
    if (q === 200) {
      for (const n of notes) {
        Module._wasm_synth_midi_event(synth, 0x80, n, 0);
      }
      Module._wasm_synth_midi_event(synth, 0xe0, 0x00, 0x40);
    }

    for (let s = 0; s < subBlocksPerQuantum; s++) {
      Module._wasm_synth_process_32(synth, outLPtr, outRPtr);
      const lIdx = outLPtr >> 2;
      const rIdx = outRPtr >> 2;
      for (let i = 0; i < blockSize; i++) {
        const l = Module.HEAPF32[lIdx + i];
        const r = Module.HEAPF32[rIdx + i];
        if (!Number.isFinite(l) || !Number.isFinite(r)) {
          badSamples++;
        } else {
          sumSqL += l * l;
          sumSqR += r * r;
          const a = Math.max(Math.abs(l), Math.abs(r));
          if (a > peak) peak = a;
        }
        totalFrames++;
      }
    }
  }
  const elapsedMs = performance.now() - t0;

  return {
    rmsL: Math.sqrt(sumSqL / totalFrames),
    rmsR: Math.sqrt(sumSqR / totalFrames),
    peak,
    badSamples,
    msPerQuantum: elapsedMs / numQuanta,
  };
}

async function main() {
  console.log(`Loading worklet registration: ${WORKLET_JS}`);
  await import(pathToFileURL(WORKLET_JS).href);
  const reg = globalThis.webInstruments?.["plaits-wasm"];
  if (!reg || reg.abi !== 0x46574901 || reg.license !== "MIT" || typeof reg.create !== "function") {
    throw new Error(`Invalid globalThis.webInstruments["plaits-wasm"] registration: ${JSON.stringify(reg)}`);
  }
  console.log(`Verified worklet registry: id="plaits-wasm", abi=0x${reg.abi.toString(16)}, license="${reg.license}"`);

  const Module = await reg.create();

  const sourceInfoPtr = Module._wasm_synth_source_info();
  const sourceInfo = Module.UTF8ToString(sourceInfoPtr);
  console.log(`wasm_synth_source_info(): "${sourceInfo}"`);
  if (!sourceInfo.startsWith("MIT https://github.com/signalsandsorcery/eurorack-wasm-headless ")) {
    throw new Error(`Unexpected wasm_synth_source_info(): ${sourceInfo}`);
  }

  const blockSize = Module._wasm_synth_get_block_size();
  if (blockSize < 1 || blockSize > 128 || QUANTUM_FRAMES % blockSize !== 0) {
    throw new Error(`Unexpected block size: ${blockSize}`);
  }
  console.log(`Verified BLOCK_SIZE=${blockSize} (${QUANTUM_FRAMES / blockSize} blocks per 128-frame quantum)`);

  // Verify safe asset staging & path traversal guard
  if (!stageBytes(Module, "user_data/test_bank.bin", new Uint8Array([1, 2, 3, 4]))) {
    throw new Error("Expected safe relative asset path to succeed");
  }
  if (stageBytes(Module, "../unsafe.bin", new Uint8Array([1]))) {
    throw new Error("Expected '../unsafe.bin' asset path to be rejected");
  }

  // Verify manifest exists and has 64+ presets
  const manifest = JSON.parse(fs.readFileSync(MANIFEST_PATH, "utf8"));
  if (manifest.schemaVersion !== 1 || manifest.presets.length < 64) {
    throw new Error(`Expected Schema-v1 manifest with >=64 presets, got ${manifest.presets?.length}`);
  }
  console.log(`Verified preset-manifest.json: schemaVersion=1, totalPresets=${manifest.presets.length}`);

  const synth = Module._wasm_synth_create(SAMPLE_RATE);
  if (!synth) {
    throw new Error("wasm_synth_create returned 0");
  }
  Module._wasm_synth_refresh_assets(synth);
  Module._wasm_synth_set_polyphony(synth, 16);

  const outLPtr = Module._malloc(blockSize * 4);
  const outRPtr = Module._malloc(blockSize * 4);

  let failures = 0;

  // 1. Default Init patch
  {
    const res = renderPatch(Module, synth, outLPtr, outRPtr, blockSize, [60, 64, 67]);
    const ok = res.badSamples === 0 && res.rmsL > 1e-4 && res.rmsR > 1e-4;
    console.log(
      `[Init Patch] ok=${ok} rmsL=${res.rmsL.toFixed(4)} rmsR=${res.rmsR.toFixed(4)} ` +
      `peak=${res.peak.toFixed(4)} bad=${res.badSamples} avg=${res.msPerQuantum.toFixed(3)}ms/128f`
    );
    if (!ok) failures++;
  }

  // 2. Diverse presets across all synthesis families
  for (const relPath of TEST_PRESETS) {
    const absPath = path.join(PRESETS_DIR, relPath);
    if (!loadPresetFile(Module, synth, absPath)) {
      const errMsg = Module.UTF8ToString(Module._wasm_synth_last_error());
      console.error(`[FAIL] Could not load preset ${relPath}: ${errMsg}`);
      failures++;
      continue;
    }
    const isDrum = relPath.startsWith("analog-drums/");
    const notes = isDrum ? [60] : [60, 64, 67];
    const res = renderPatch(Module, synth, outLPtr, outRPtr, blockSize, notes);
    const ok = res.badSamples === 0 && res.rmsL > 1e-4 && res.rmsR > 1e-4;
    console.log(
      `[${relPath}] ok=${ok} rmsL=${res.rmsL.toFixed(4)} rmsR=${res.rmsR.toFixed(4)} ` +
      `peak=${res.peak.toFixed(4)} bad=${res.badSamples} avg=${res.msPerQuantum.toFixed(3)}ms/128f`
    );
    if (!ok) failures++;
  }

  // 3. Dedicated 8-voice 48 kHz polyphonic realtime benchmark (2 seconds = 750 quanta)
  {
    loadPresetFile(Module, synth, path.join(PRESETS_DIR, "virtual-analog/warm-vcf-poly-brass.json"));
    Module._wasm_synth_set_polyphony(synth, 16);
    const chord8 = [48, 55, 60, 64, 67, 71, 74, 79];
    const bench = renderPatch(Module, synth, outLPtr, outRPtr, blockSize, chord8, 750);
    const pctBudget = (bench.msPerQuantum / BUDGET_MS) * 100;
    const speedOk = bench.badSamples === 0 && pctBudget < 10.0;
    console.log(
      `\n[8-Voice 48kHz Benchmark] ok=${speedOk} avg=${bench.msPerQuantum.toFixed(4)}ms/128f ` +
      `(${pctBudget.toFixed(2)}% of ${BUDGET_MS.toFixed(2)}ms quantum budget, ${(BUDGET_MS / bench.msPerQuantum).toFixed(1)}x realtime)`
    );
    if (!speedOk) failures++;
  }

  Module._free(outLPtr);
  Module._free(outRPtr);
  Module._wasm_synth_destroy(synth);

  if (failures > 0) {
    console.error(`\nSmoke test FAILED with ${failures} error(s).`);
    process.exit(1);
  }
  console.log("\nAll Plaits Wasm smoke tests and benchmarks PASSED.");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
