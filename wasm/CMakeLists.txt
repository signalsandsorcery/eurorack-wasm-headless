# Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
# (MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(EURORACK_ROOT "${CMAKE_SOURCE_DIR}")

set(STMLIB_SOURCES
  ${EURORACK_ROOT}/stmlib/dsp/atan.cc
  ${EURORACK_ROOT}/stmlib/dsp/units.cc
  ${EURORACK_ROOT}/stmlib/utils/random.cc
)

set(PLAITS_DSP_SOURCES
  ${EURORACK_ROOT}/plaits/resources.cc
  ${EURORACK_ROOT}/plaits/dsp/voice.cc
  ${EURORACK_ROOT}/plaits/dsp/chords/chord_bank.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/additive_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/bass_drum_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/chord_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/fm_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/grain_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/hi_hat_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/modal_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/noise_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/particle_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/snare_drum_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/speech_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/string_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/swarm_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/virtual_analog_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/waveshaping_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine/wavetable_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine2/chiptune_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine2/phase_distortion_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine2/six_op_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine2/string_machine_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine2/virtual_analog_vcf_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/engine2/wave_terrain_engine.cc
  ${EURORACK_ROOT}/plaits/dsp/fm/algorithms.cc
  ${EURORACK_ROOT}/plaits/dsp/fm/dx_units.cc
  ${EURORACK_ROOT}/plaits/dsp/physical_modelling/modal_voice.cc
  ${EURORACK_ROOT}/plaits/dsp/physical_modelling/resonator.cc
  ${EURORACK_ROOT}/plaits/dsp/physical_modelling/string.cc
  ${EURORACK_ROOT}/plaits/dsp/physical_modelling/string_voice.cc
  ${EURORACK_ROOT}/plaits/dsp/speech/lpc_speech_synth.cc
  ${EURORACK_ROOT}/plaits/dsp/speech/lpc_speech_synth_controller.cc
  ${EURORACK_ROOT}/plaits/dsp/speech/lpc_speech_synth_phonemes.cc
  ${EURORACK_ROOT}/plaits/dsp/speech/lpc_speech_synth_words.cc
  ${EURORACK_ROOT}/plaits/dsp/speech/naive_speech_synth.cc
  ${EURORACK_ROOT}/plaits/dsp/speech/sam_speech_synth.cc
)

set(RINGS_DSP_SOURCES
  ${EURORACK_ROOT}/rings/resources.cc
  ${EURORACK_ROOT}/rings/dsp/fm_voice.cc
  ${EURORACK_ROOT}/rings/dsp/part.cc
  ${EURORACK_ROOT}/rings/dsp/resonator.cc
  ${EURORACK_ROOT}/rings/dsp/string.cc
)

add_executable(plaits_headless
  ${CMAKE_CURRENT_SOURCE_DIR}/plaits_wasm_abi.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/eurorack_space_fx.cpp
  ${STMLIB_SOURCES}
  ${PLAITS_DSP_SOURCES}
  ${RINGS_DSP_SOURCES}
)

target_include_directories(plaits_headless PRIVATE
  ${EURORACK_ROOT}
)

set(PLAITS_WASM_SOURCE_COMMIT "unknown" CACHE STRING "Source git commit for wasm_synth_source_info()")
set(PLAITS_WASM_SOURCE_URL "https://github.com/signalsandsorcery/eurorack-wasm-headless" CACHE STRING
  "Source repository URL for wasm_synth_source_info()")

target_compile_definitions(plaits_headless PRIVATE
  TEST=1
  PLAITS_WASM_SOURCE_COMMIT="${PLAITS_WASM_SOURCE_COMMIT}"
  PLAITS_WASM_SOURCE_URL="${PLAITS_WASM_SOURCE_URL}"
)

target_compile_options(plaits_headless PRIVATE
  -O3
  -include cstdio
  -Wno-macro-redefined
  -Wno-unused-local-typedef
  -Wno-c++11-narrowing
)

if(EMSCRIPTEN)
  target_compile_options(plaits_headless PRIVATE -msimd128)

  set_target_properties(plaits_headless PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}"
    OUTPUT_NAME "plaits_headless"
    SUFFIX ".mjs"
  )

  target_link_options(plaits_headless PRIVATE
    -O3
    -msimd128
    -sINITIAL_MEMORY=16777216
    -sALLOW_MEMORY_GROWTH=0
    -sSTACK_SIZE=1048576
    -sMODULARIZE=1
    -sEXPORT_ES6=1
    -sEXPORT_NAME=createPlaitsHeadless
    -sENVIRONMENT=web,webview,worker,worklet,node
    -sNO_EXIT_RUNTIME=1
    -sFILESYSTEM=0
    -sEXPORTED_FUNCTIONS=['_malloc','_free','_wasm_synth_get_block_size','_wasm_synth_create','_wasm_synth_destroy','_wasm_synth_stage_asset','_wasm_synth_refresh_assets','_wasm_synth_set_polyphony','_wasm_synth_load_preset','_wasm_synth_midi_event','_wasm_synth_process_32','_wasm_synth_source_info','_wasm_synth_last_error']
    -sEXPORTED_RUNTIME_METHODS=['HEAPF32','HEAPU8','stringToUTF8','lengthBytesUTF8','UTF8ToString']
  )

  configure_file(
    ${CMAKE_CURRENT_SOURCE_DIR}/plaits_headless.worklet.mjs
    ${CMAKE_BINARY_DIR}/plaits_headless.worklet.mjs
    COPYONLY
  )
endif()
