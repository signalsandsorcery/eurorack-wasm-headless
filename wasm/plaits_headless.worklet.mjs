// Headless Plaits + Rings/Clouds WebAssembly engine: AudioWorklet registration (MIT)
// Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
// (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.
//
// Load this with audioWorklet.addModule() before the host's processor module. It registers
// the Emscripten factory in globalThis.webInstruments["plaits-wasm"].
import createPlaitsHeadless from "./plaits_headless.mjs";

if (typeof globalThis.performance === "undefined" || typeof globalThis.performance?.now !== "function") {
  const start = Date.now();
  Object.defineProperty(globalThis, "performance", {
    value: { now: () => Date.now() - start, timeOrigin: start },
    configurable: true,
    writable: true,
  });
}
if (typeof globalThis.crypto?.getRandomValues !== "function") {
  Object.defineProperty(globalThis, "crypto", {
    value: {
      getRandomValues(view) {
        const bytes = new Uint8Array(view.buffer, view.byteOffset, view.byteLength);
        for (let i = 0; i < bytes.length; i++) bytes[i] = (Math.random() * 256) | 0;
        return view;
      },
    },
    configurable: true,
    writable: true,
  });
}

const registry = (globalThis.webInstruments ??= {});
registry["plaits-wasm"] = {
  abi: 0x46574901, // WEB_INSTRUMENT_ABI_V1
  kind: "emscripten",
  license: "MIT",
  create: createPlaitsHeadless,
};
