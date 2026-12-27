#!/usr/bin/env python3
"""
Plaits + Rings/Clouds Headless WebAssembly Preset Library & Schema-v1 Manifest Builder.

Independent headless WebAssembly port of Mutable Instruments STM32F DSP modules
(MIT, Copyright Émilie Gillet). Not affiliated with or endorsed by Mutable Instruments.

Generates 72 musical presets across all 24 Plaits 1.2 synthesis engines (with optional
Rings sympathetic/modal resonator and Clouds stereo reverb space sends) and writes
individual preset JSON files plus a Schema-v1 preset-manifest.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ENGINE_NAMES: dict[int, str] = {
    0: "Virtual Analog VCF",
    1: "Phase Distortion",
    2: "6-Op FM Bank 1",
    3: "6-Op FM Bank 2",
    4: "6-Op FM Bank 3",
    5: "Wave Terrain",
    6: "String Machine",
    7: "Chiptune",
    8: "Dual Virtual Analog",
    9: "Waveshaping",
    10: "2-Op FM",
    11: "Granular Formant",
    12: "Harmonic Additive",
    13: "Wavetable",
    14: "Chords",
    15: "Vowel & Speech",
    16: "Granular Swarm",
    17: "Clocked Noise",
    18: "Particle Noise",
    19: "Inharmonic String",
    20: "Modal Resonator",
    21: "Analog Bass Drum",
    22: "Analog Snare Drum",
    23: "Analog Hi-Hat",
}

CANONICAL_ROLES = {"lead", "pad", "bass", "chord", "keys", "arp", "pluck", "drum", "fx"}


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "unnamed"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_patch(
    name: str,
    category: str,
    role: str,
    engine: int,
    *,
    harmonics: float = 0.50,
    timbre: float = 0.50,
    morph: float = 0.50,
    fm_amount: float = 0.0,
    timbre_mod: float = 0.18,
    morph_mod: float = 0.0,
    decay: float = 0.50,
    lpg_colour: float = 0.60,
    transpose: float = 0.0,
    base_note: float = 60.0,
    keytrack: float = 1.0,
    use_adsr: bool = True,
    attack: float = 0.008,
    env_decay: float = 0.35,
    sustain: float = 0.78,
    release: float = 0.30,
    aux_mix: float = 0.25,
    stereo_width: float = 0.35,
    gain: float = 0.78,
    rings_mix: float = 0.0,
    rings_model: int = 1,
    rings_polyphony: int = 2,
    rings_structure: float = 0.36,
    rings_brightness: float = 0.65,
    rings_damping: float = 0.70,
    rings_position: float = 0.35,
    clouds_mix: float = 0.0,
    clouds_time: float = 0.72,
    clouds_diffusion: float = 0.625,
    clouds_lp: float = 0.70,
    comment: str = "",
) -> dict[str, Any]:
    assert role in CANONICAL_ROLES, f"Invalid role: {role}"
    assert 0 <= engine <= 23, f"Invalid engine: {engine}"
    return {
        "format": "plaits-wasm-v1",
        "name": name,
        "category": category,
        "role": role,
        "comment": comment,
        "engine": engine,
        "engineName": ENGINE_NAMES[engine],
        "harmonics": round(harmonics, 4),
        "timbre": round(timbre, 4),
        "morph": round(morph, 4),
        "fmAmount": round(fm_amount, 4),
        "timbreModAmount": round(timbre_mod, 4),
        "morphModAmount": round(morph_mod, 4),
        "decay": round(decay, 4),
        "lpgColour": round(lpg_colour, 4),
        "transpose": round(transpose, 4),
        "baseNote": round(base_note, 4),
        "keytrack": round(keytrack, 4),
        "pitchBendRange": 2.0,
        "useAdsr": bool(use_adsr),
        "attack": round(attack, 4),
        "envDecay": round(env_decay, 4),
        "sustain": round(sustain, 4),
        "release": round(release, 4),
        "auxMix": round(aux_mix, 4),
        "stereoWidth": round(stereo_width, 4),
        "gain": round(gain, 4),
        "ringsMix": round(rings_mix, 4),
        "ringsModel": int(rings_model),
        "ringsPolyphony": int(rings_polyphony),
        "ringsStructure": round(rings_structure, 4),
        "ringsBrightness": round(rings_brightness, 4),
        "ringsDamping": round(rings_damping, 4),
        "ringsPosition": round(rings_position, 4),
        "cloudsMix": round(clouds_mix, 4),
        "cloudsTime": round(clouds_time, 4),
        "cloudsDiffusion": round(clouds_diffusion, 4),
        "cloudsLp": round(clouds_lp, 4),
    }


PRESET_DEFINITIONS: list[dict[str, Any]] = [
    # =========================================================================
    # 1. Virtual Analog (9 presets)
    # =========================================================================
    make_patch(
        "Warm VCF Poly Brass", "Virtual Analog", "chord", 0,
        harmonics=0.32, timbre=0.58, morph=0.62, timbre_mod=0.28, decay=0.55, lpg_colour=0.72,
        attack=0.028, env_decay=0.45, sustain=0.76, release=0.38, aux_mix=0.32, stereo_width=0.45,
        clouds_mix=0.18, clouds_time=0.62, clouds_lp=0.72,
        comment="4-pole VA VCF polyphonic analog brass",
    ),
    make_patch(
        "Velvet Juno Pad", "Virtual Analog", "pad", 0,
        harmonics=0.24, timbre=0.46, morph=0.48, timbre_mod=0.15, decay=0.72, lpg_colour=0.65,
        attack=0.22, env_decay=0.90, sustain=0.84, release=1.10, aux_mix=0.45, stereo_width=0.65,
        clouds_mix=0.36, clouds_time=0.80, clouds_lp=0.66,
        comment="Lush 4-pole lowpass saw/pulse pad in Clouds space",
    ),
    make_patch(
        "Detuned Dual Saw Lead", "Virtual Analog", "lead", 8,
        harmonics=0.62, timbre=0.68, morph=0.25, timbre_mod=0.20, decay=0.52, lpg_colour=0.80,
        attack=0.006, env_decay=0.30, sustain=0.85, release=0.24, aux_mix=0.40, stereo_width=0.50,
        clouds_mix=0.16, clouds_time=0.55,
        comment="Thick detuned dual-sawtooth mono/poly lead",
    ),
    make_patch(
        "Hard Sync Screamer", "Virtual Analog", "lead", 8,
        harmonics=0.45, timbre=0.74, morph=0.78, timbre_mod=0.38, morph_mod=0.28, decay=0.46,
        lpg_colour=0.85, attack=0.004, env_decay=0.28, sustain=0.74, release=0.20, aux_mix=0.55,
        clouds_mix=0.14,
        comment="Oscillator hard-sync sweep lead",
    ),
    make_patch(
        "Subazawa Analog Bass", "Virtual Analog", "bass", 0,
        harmonics=0.48, timbre=0.38, morph=0.30, timbre_mod=0.42, decay=0.36, lpg_colour=0.58,
        transpose=-12.0, attack=0.003, env_decay=0.22, sustain=0.62, release=0.14, aux_mix=0.38,
        stereo_width=0.10, gain=0.86,
        comment="Punchy resonant VCF sub-octave synth bass",
    ),
    make_patch(
        "West Coast Wavefold Bass", "Virtual Analog", "bass", 9,
        harmonics=0.58, timbre=0.48, morph=0.42, timbre_mod=0.46, decay=0.38, lpg_colour=0.45,
        transpose=-12.0, use_adsr=False, aux_mix=0.30, stereo_width=0.15, gain=0.84,
        comment="Buchla-style wavefolder + low-pass gate pinged bass",
    ),
    make_patch(
        "Pulse Width Arp", "Virtual Analog", "arp", 8,
        harmonics=0.28, timbre=0.56, morph=0.64, timbre_mod=0.32, decay=0.32, lpg_colour=0.68,
        use_adsr=False, aux_mix=0.35, stereo_width=0.45, clouds_mix=0.20, clouds_time=0.58,
        comment="Crisp variable-pulse LPG arpeggio voice",
    ),
    make_patch(
        "Folded Triangle Pluck", "Virtual Analog", "pluck", 9,
        harmonics=0.40, timbre=0.52, morph=0.60, timbre_mod=0.40, decay=0.42, lpg_colour=0.52,
        use_adsr=False, aux_mix=0.35, stereo_width=0.40, rings_mix=0.18, rings_model=1,
        clouds_mix=0.22,
        comment="Wavefolded triangle pluck feeding sympathetic Rings strings",
    ),
    make_patch(
        "Analog Polysynth Keys", "Virtual Analog", "keys", 0,
        harmonics=0.18, timbre=0.52, morph=0.40, timbre_mod=0.26, decay=0.48, lpg_colour=0.66,
        attack=0.005, env_decay=0.42, sustain=0.52, release=0.32, aux_mix=0.28, stereo_width=0.42,
        clouds_mix=0.18, clouds_time=0.60,
        comment="Warm polyphonic VCF keyboard patch",
    ),

    # =========================================================================
    # 2. FM & Phase (9 presets)
    # =========================================================================
    make_patch(
        "DX Tine Electric Piano", "FM & Phase", "keys", 2,
        harmonics=0.33, timbre=0.58, morph=0.52, decay=0.55, lpg_colour=0.75,
        use_adsr=False, aux_mix=0.20, stereo_width=0.40, clouds_mix=0.18, clouds_time=0.56,
        comment="Classic 6-operator FM electric piano tines",
    ),
    make_patch(
        "Crystal 6-Op Bells", "FM & Phase", "pluck", 3,
        harmonics=0.72, timbre=0.66, morph=0.62, decay=0.68, lpg_colour=0.82,
        use_adsr=False, aux_mix=0.25, stereo_width=0.55, clouds_mix=0.32, clouds_time=0.78,
        comment="Sparkling 6-operator DX bell chimes in Clouds reverb",
    ),
    make_patch(
        "CZ Phase Distortion Bass", "FM & Phase", "bass", 1,
        harmonics=0.25, timbre=0.46, morph=0.35, timbre_mod=0.48, decay=0.36, lpg_colour=0.64,
        transpose=-12.0, attack=0.003, env_decay=0.20, sustain=0.48, release=0.14,
        aux_mix=0.30, stereo_width=0.14, gain=0.85,
        comment="Casio CZ-inspired resonant phase-distortion bass",
    ),
    make_patch(
        "Phase Resonant Lead", "FM & Phase", "lead", 1,
        harmonics=0.56, timbre=0.68, morph=0.54, timbre_mod=0.30, decay=0.50, lpg_colour=0.78,
        attack=0.006, env_decay=0.32, sustain=0.80, release=0.25, aux_mix=0.36, stereo_width=0.40,
        clouds_mix=0.16,
        comment="Expressive phase-distortion window sync lead",
    ),
    make_patch(
        "DX Polysynth Brass", "FM & Phase", "chord", 2,
        harmonics=0.12, timbre=0.64, morph=0.56, decay=0.58, lpg_colour=0.78,
        use_adsr=False, aux_mix=0.22, stereo_width=0.48, clouds_mix=0.20, clouds_time=0.64,
        comment="Punchy 80s 6-operator FM poly brass",
    ),
    make_patch(
        "2-Op Ratio Pluck", "FM & Phase", "pluck", 10,
        harmonics=0.50, timbre=0.44, morph=0.32, timbre_mod=0.42, decay=0.40, lpg_colour=0.55,
        use_adsr=False, aux_mix=0.32, stereo_width=0.42, clouds_mix=0.20,
        comment="Woody 2-operator FM Buchla LPG pluck",
    ),
    make_patch(
        "Feedback FM Aggressor", "FM & Phase", "lead", 10,
        harmonics=0.66, timbre=0.72, morph=0.76, timbre_mod=0.25, decay=0.48, lpg_colour=0.84,
        attack=0.005, env_decay=0.28, sustain=0.78, release=0.22, aux_mix=0.42, stereo_width=0.38,
        comment="Gritty cross-feedback 2-op FM lead",
    ),
    make_patch(
        "Glassy 6-Op Halo Pad", "FM & Phase", "pad", 4,
        harmonics=0.48, timbre=0.52, morph=0.74, decay=0.76, lpg_colour=0.70,
        use_adsr=False, aux_mix=0.30, stereo_width=0.65,
        rings_mix=0.16, rings_model=4, clouds_mix=0.40, clouds_time=0.84,
        comment="Crystalline 6-op FM pad with quantized Rings shimmer",
    ),
    make_patch(
        "Algorithmic FM Arp", "FM & Phase", "arp", 3,
        harmonics=0.22, timbre=0.60, morph=0.42, decay=0.38, lpg_colour=0.72,
        use_adsr=False, aux_mix=0.25, stereo_width=0.48, clouds_mix=0.22, clouds_time=0.62,
        comment="Articulate 6-op FM sequence arpeggiator tone",
    ),

    # =========================================================================
    # 3. Chords & Pads (9 presets)
    # =========================================================================
    make_patch(
        "Solina Ensemble Strings", "Chords & Pads", "pad", 6,
        harmonics=0.52, timbre=0.58, morph=0.68, decay=0.74, lpg_colour=0.72,
        attack=0.28, env_decay=0.90, sustain=0.88, release=1.25, aux_mix=0.50, stereo_width=0.75,
        clouds_mix=0.34, clouds_time=0.78, clouds_lp=0.68,
        comment="Vintage divide-down string machine with stereo BBD chorus",
    ),
    make_patch(
        "Minor Ninth Cloud Chord", "Chords & Pads", "chord", 14,
        harmonics=0.38, timbre=0.52, morph=0.60, timbre_mod=0.16, decay=0.68, lpg_colour=0.66,
        attack=0.09, env_decay=0.75, sustain=0.82, release=0.95, aux_mix=0.30, stereo_width=0.65,
        clouds_mix=0.38, clouds_time=0.82, clouds_lp=0.65,
        comment="Deep house minor-ninth chord engine bathed in Clouds reverb",
    ),
    make_patch(
        "Cathedral Drawbar Chord", "Chords & Pads", "chord", 14,
        harmonics=0.64, timbre=0.46, morph=0.22, decay=0.72, lpg_colour=0.70,
        attack=0.06, env_decay=0.60, sustain=0.90, release=0.80, aux_mix=0.35, stereo_width=0.60,
        clouds_mix=0.42, clouds_time=0.86, clouds_lp=0.64,
        comment="Warm organ chord voicings in a long modulated hall",
    ),
    make_patch(
        "BBD Tape String Pad", "Chords & Pads", "pad", 6,
        harmonics=0.30, timbre=0.44, morph=0.82, decay=0.78, lpg_colour=0.62,
        attack=0.35, env_decay=1.10, sustain=0.86, release=1.40, aux_mix=0.52, stereo_width=0.80,
        clouds_mix=0.36, clouds_time=0.80, clouds_lp=0.58,
        comment="Nostalgic dark chorus string ensemble pad",
    ),
    make_patch(
        "Dub Techno Chord Stab", "Chords & Pads", "chord", 14,
        harmonics=0.36, timbre=0.38, morph=0.54, timbre_mod=0.44, decay=0.44, lpg_colour=0.50,
        use_adsr=False, aux_mix=0.28, stereo_width=0.58,
        rings_mix=0.14, rings_model=5, clouds_mix=0.44, clouds_time=0.84, clouds_lp=0.56,
        comment="Pinged minor dub chord stab into deep Clouds space",
    ),
    make_patch(
        "Shimmering Fifths Horizon", "Chords & Pads", "pad", 14,
        harmonics=0.14, timbre=0.62, morph=0.74, timbre_mod=0.12, decay=0.80, lpg_colour=0.74,
        attack=0.32, env_decay=1.00, sustain=0.85, release=1.35, aux_mix=0.40, stereo_width=0.72,
        rings_mix=0.22, rings_model=1, rings_damping=0.78, clouds_mix=0.42, clouds_time=0.86,
        comment="Open fifths chord pad with sympathetic Rings strings and Clouds tail",
    ),
    make_patch(
        "Divide-Down Combo Organ", "Chords & Pads", "keys", 6,
        harmonics=0.74, timbre=0.66, morph=0.44, decay=0.50, lpg_colour=0.78,
        attack=0.008, env_decay=0.30, sustain=0.90, release=0.22, aux_mix=0.48, stereo_width=0.55,
        clouds_mix=0.18, clouds_time=0.55,
        comment="Combo transistor organ & ensemble keyboard",
    ),
    make_patch(
        "Wavetable Triad Wash", "Chords & Pads", "pad", 14,
        harmonics=0.52, timbre=0.56, morph=0.88, timbre_mod=0.20, decay=0.75, lpg_colour=0.68,
        attack=0.24, env_decay=0.85, sustain=0.80, release=1.15, aux_mix=0.36, stereo_width=0.68,
        clouds_mix=0.38, clouds_time=0.82,
        comment="Sweeping wavetable chord pad",
    ),
    make_patch(
        "Warm Ensemble Pluck", "Chords & Pads", "pluck", 6,
        harmonics=0.45, timbre=0.58, morph=0.56, timbre_mod=0.34, decay=0.42, lpg_colour=0.58,
        use_adsr=False, aux_mix=0.50, stereo_width=0.65, clouds_mix=0.24, clouds_time=0.66,
        comment="Short LPG-pinged ensemble chorus pluck",
    ),

    # =========================================================================
    # 4. Wavetable & Harmonic (9 presets)
    # =========================================================================
    make_patch(
        "PPG Morphing Glass Pad", "Wavetable & Harmonic", "pad", 13,
        harmonics=0.28, timbre=0.54, morph=0.46, timbre_mod=0.22, morph_mod=0.24, decay=0.72,
        lpg_colour=0.70, attack=0.20, env_decay=0.85, sustain=0.82, release=1.05,
        aux_mix=0.35, stereo_width=0.65, clouds_mix=0.36, clouds_time=0.80,
        comment="Classic 8x8 wavetable scan pad with stereo Clouds diffusion",
    ),
    make_patch(
        "Additive Spectral Organ", "Wavetable & Harmonic", "keys", 12,
        harmonics=0.46, timbre=0.58, morph=0.52, timbre_mod=0.14, decay=0.55, lpg_colour=0.72,
        attack=0.012, env_decay=0.40, sustain=0.88, release=0.30, aux_mix=0.40, stereo_width=0.48,
        clouds_mix=0.22, clouds_time=0.64,
        comment="24-harmonic additive spectral organ keys",
    ),
    make_patch(
        "Wave Terrain Orbit Lead", "Wavetable & Harmonic", "lead", 5,
        harmonics=0.54, timbre=0.62, morph=0.48, timbre_mod=0.28, morph_mod=0.20, decay=0.50,
        lpg_colour=0.76, attack=0.006, env_decay=0.32, sustain=0.80, release=0.25,
        aux_mix=0.38, stereo_width=0.45, clouds_mix=0.16,
        comment="2D surface trajectory wave-terrain lead",
    ),
    make_patch(
        "8-Bit NES Arpeggiator", "Wavetable & Harmonic", "arp", 7,
        harmonics=0.42, timbre=0.56, morph=0.50, timbre_mod=0.35, decay=0.44, lpg_colour=0.82,
        use_adsr=False, aux_mix=0.42, stereo_width=0.40, clouds_mix=0.14, clouds_time=0.48,
        comment="Authentic chiptune pulse chord arpeggiator + triangle sub",
    ),
    make_patch(
        "Chiptune Hero Lead", "Wavetable & Harmonic", "lead", 7,
        harmonics=0.05, timbre=0.64, morph=0.36, decay=0.50, lpg_colour=0.85,
        attack=0.003, env_decay=0.25, sustain=0.85, release=0.16, aux_mix=0.45, stereo_width=0.30,
        comment="Crisp variable-duty square + NES triangle lead",
    ),
    make_patch(
        "Scanning Wavetable Bass", "Wavetable & Harmonic", "bass", 13,
        harmonics=0.62, timbre=0.44, morph=0.35, timbre_mod=0.45, morph_mod=0.30, decay=0.36,
        lpg_colour=0.60, transpose=-12.0, attack=0.003, env_decay=0.22, sustain=0.58, release=0.14,
        aux_mix=0.32, stereo_width=0.16, gain=0.84,
        comment="Growling modulated wavetable bass",
    ),
    make_patch(
        "Harmonic Prism Bell", "Wavetable & Harmonic", "pluck", 12,
        harmonics=0.72, timbre=0.68, morph=0.66, timbre_mod=0.36, decay=0.48, lpg_colour=0.64,
        use_adsr=False, aux_mix=0.38, stereo_width=0.55,
        rings_mix=0.20, rings_model=0, clouds_mix=0.28, clouds_time=0.74,
        comment="High-harmonic additive pluck resonating through modal Rings",
    ),
    make_patch(
        "Terrain Pluck Sequence", "Wavetable & Harmonic", "arp", 5,
        harmonics=0.34, timbre=0.50, morph=0.58, timbre_mod=0.42, decay=0.38, lpg_colour=0.62,
        use_adsr=False, aux_mix=0.36, stereo_width=0.48, clouds_mix=0.20, clouds_time=0.60,
        comment="Percussive 2D wave-terrain arpeggio pluck",
    ),
    make_patch(
        "Spectral Shimmer Choir", "Wavetable & Harmonic", "pad", 12,
        harmonics=0.58, timbre=0.48, morph=0.74, timbre_mod=0.18, decay=0.78, lpg_colour=0.68,
        attack=0.26, env_decay=0.95, sustain=0.84, release=1.20, aux_mix=0.44, stereo_width=0.70,
        clouds_mix=0.40, clouds_time=0.85, clouds_lp=0.68,
        comment="Slow-breathing harmonic bump pad in lush Clouds space",
    ),

    # =========================================================================
    # 5. Formant & Speech (9 presets)
    # =========================================================================
    make_patch(
        "Seraphim Formant Choir", "Formant & Speech", "pad", 11,
        harmonics=0.34, timbre=0.52, morph=0.58, timbre_mod=0.16, decay=0.74, lpg_colour=0.66,
        attack=0.24, env_decay=0.90, sustain=0.84, release=1.15, aux_mix=0.40, stereo_width=0.70,
        clouds_mix=0.40, clouds_time=0.84, clouds_lp=0.66,
        comment="VOSIM/formant vocal choir pad with Clouds hall reverb",
    ),
    make_patch(
        "VOSIM Vocal Lead", "Formant & Speech", "lead", 11,
        harmonics=0.52, timbre=0.64, morph=0.44, timbre_mod=0.28, decay=0.50, lpg_colour=0.78,
        attack=0.008, env_decay=0.32, sustain=0.82, release=0.24, aux_mix=0.35, stereo_width=0.40,
        clouds_mix=0.18,
        comment="Singing granular formant lead",
    ),
    make_patch(
        "Vowel Filter Ensemble", "Formant & Speech", "pad", 15,
        harmonics=0.08, timbre=0.50, morph=0.42, timbre_mod=0.18, morph_mod=0.22, decay=0.72,
        lpg_colour=0.68, attack=0.18, env_decay=0.80, sustain=0.82, release=1.00,
        aux_mix=0.38, stereo_width=0.64, clouds_mix=0.36, clouds_time=0.78,
        comment="Polyphonic formant vowel synthesizer pad",
    ),
    make_patch(
        "SAM Cybernetic Singer", "Formant & Speech", "lead", 15,
        harmonics=0.24, timbre=0.58, morph=0.36, timbre_mod=0.22, decay=0.52, lpg_colour=0.76,
        attack=0.010, env_decay=0.35, sustain=0.80, release=0.26, aux_mix=0.35, stereo_width=0.42,
        clouds_mix=0.18,
        comment="80s SAM phoneme vocal lead",
    ),
    make_patch(
        "LPC Robot Wordsmith", "Formant & Speech", "fx", 15,
        harmonics=0.72, timbre=0.54, morph=0.48, fm_amount=0.25, morph_mod=0.35, decay=0.56,
        lpg_colour=0.80, use_adsr=False, aux_mix=0.30, stereo_width=0.48, clouds_mix=0.22,
        comment="Speak-and-Spell LPC word bank synthesizer FX",
    ),
    make_patch(
        "Throat Singing Drone Bass", "Formant & Speech", "bass", 11,
        harmonics=0.22, timbre=0.42, morph=0.32, timbre_mod=0.34, decay=0.46, lpg_colour=0.60,
        transpose=-12.0, attack=0.010, env_decay=0.35, sustain=0.76, release=0.24,
        aux_mix=0.36, stereo_width=0.20, gain=0.84,
        comment="Overtone throat-formant sub bass",
    ),
    make_patch(
        "Formant Pulse Arp", "Formant & Speech", "arp", 11,
        harmonics=0.64, timbre=0.58, morph=0.52, timbre_mod=0.38, decay=0.38, lpg_colour=0.65,
        use_adsr=False, aux_mix=0.35, stereo_width=0.46, clouds_mix=0.22, clouds_time=0.60,
        comment="Talking grainlet arpeggio pulse",
    ),
    make_patch(
        "Resonant Vowel Keys", "Formant & Speech", "keys", 15,
        harmonics=0.12, timbre=0.56, morph=0.55, timbre_mod=0.26, decay=0.48, lpg_colour=0.70,
        attack=0.008, env_decay=0.40, sustain=0.65, release=0.32, aux_mix=0.36, stereo_width=0.48,
        clouds_mix=0.24,
        comment="Expressive vowel-morphed keyboard",
    ),
    make_patch(
        "choir-of-the-ancients", "Formant & Speech", "chord", 11,
        harmonics=0.42, timbre=0.48, morph=0.68, timbre_mod=0.14, decay=0.70, lpg_colour=0.66,
        attack=0.14, env_decay=0.75, sustain=0.80, release=0.95, aux_mix=0.42, stereo_width=0.68,
        rings_mix=0.20, rings_model=1, clouds_mix=0.38, clouds_time=0.82,
        comment="Formant chord voices resonating through sympathetic strings",
    ),

    # =========================================================================
    # 6. Strings & Modal (9 presets)
    # =========================================================================
    make_patch(
        "Sympathetic Koto Harp", "Strings & Modal", "pluck", 19,
        harmonics=0.50, timbre=0.62, morph=0.56, decay=0.58, lpg_colour=0.75,
        use_adsr=False, aux_mix=0.30, stereo_width=0.55,
        rings_mix=0.32, rings_model=1, rings_structure=0.50, rings_damping=0.74,
        clouds_mix=0.26, clouds_time=0.74,
        comment="Physical-modeling plucked string with Rings sympathetic resonance",
    ),
    make_patch(
        "Rosewood Marimba Keys", "Strings & Modal", "keys", 20,
        harmonics=0.26, timbre=0.46, morph=0.48, decay=0.48, lpg_colour=0.70,
        use_adsr=False, aux_mix=0.28, stereo_width=0.48, clouds_mix=0.20, clouds_time=0.58,
        comment="Warm modal resonator mallet marimba",
    ),
    make_patch(
        "Tibetan Singing Bowl Pad", "Strings & Modal", "pad", 20,
        harmonics=0.62, timbre=0.54, morph=0.84, decay=0.82, lpg_colour=0.72,
        use_adsr=False, aux_mix=0.38, stereo_width=0.72,
        rings_mix=0.34, rings_model=0, rings_damping=0.84,
        clouds_mix=0.44, clouds_time=0.88, clouds_lp=0.68,
        comment="Long shimmering modal bell/bowl resonance in Clouds hall",
    ),
    make_patch(
        "Bowed Inharmonic Cello", "Strings & Modal", "lead", 19,
        harmonics=0.48, timbre=0.42, morph=0.78, decay=0.70, lpg_colour=0.68,
        use_adsr=False, aux_mix=0.34, stereo_width=0.45,
        rings_mix=0.24, rings_model=2, clouds_mix=0.28, clouds_time=0.72,
        comment="Sustained physical-modeling string voice",
    ),
    make_patch(
        "Damped Acoustic Bass String", "Strings & Modal", "bass", 19,
        harmonics=0.50, timbre=0.44, morph=0.34, decay=0.42, lpg_colour=0.62,
        transpose=-12.0, use_adsr=False, aux_mix=0.22, stereo_width=0.16, gain=0.86,
        comment="Upright plucked physical-modeling bass string",
    ),
    make_patch(
        "Glass Vibraphone Chimes", "Strings & Modal", "keys", 20,
        harmonics=0.52, timbre=0.64, morph=0.72, decay=0.68, lpg_colour=0.78,
        use_adsr=False, aux_mix=0.32, stereo_width=0.58,
        rings_mix=0.20, rings_model=0, clouds_mix=0.30, clouds_time=0.76,
        comment="Crystalline struck glass vibraphone bars",
    ),
    make_patch(
        "Thumb Kalimba Arp", "Strings & Modal", "arp", 20,
        harmonics=0.38, timbre=0.58, morph=0.52, decay=0.46, lpg_colour=0.74,
        use_adsr=False, aux_mix=0.30, stereo_width=0.50, clouds_mix=0.24, clouds_time=0.64,
        comment="Percussive modal thumb-piano arpeggio",
    ),
    make_patch(
        "Gamelan Bronze Ensemble", "Strings & Modal", "pluck", 20,
        harmonics=0.76, timbre=0.68, morph=0.66, decay=0.64, lpg_colour=0.80,
        use_adsr=False, aux_mix=0.36, stereo_width=0.62,
        rings_mix=0.28, rings_model=0, rings_structure=0.68, clouds_mix=0.30,
        comment="Inharmonic bronze plate & bell percussion",
    ),
    make_patch(
        "Twelve-String Dulcimer", "Strings & Modal", "pluck", 19,
        harmonics=0.54, timbre=0.72, morph=0.62, decay=0.62, lpg_colour=0.78,
        use_adsr=False, aux_mix=0.34, stereo_width=0.64,
        rings_mix=0.35, rings_model=4, rings_polyphony=4, clouds_mix=0.28,
        comment="Bright hammered dulcimer with 4-voice quantized sympathetic strings",
    ),

    # =========================================================================
    # 7. Swarm & Granular (9 presets)
    # =========================================================================
    make_patch(
        "Supersaw Swarm Nebula", "Swarm & Granular", "pad", 16,
        harmonics=0.44, timbre=0.58, morph=0.64, timbre_mod=0.18, decay=0.76, lpg_colour=0.72,
        attack=0.26, env_decay=0.95, sustain=0.86, release=1.25, aux_mix=0.48, stereo_width=0.78,
        clouds_mix=0.42, clouds_time=0.86, clouds_lp=0.70,
        comment="8-oscillator granular swarm cloud in deep stereo space",
    ),
    make_patch(
        "Cosmic Particle Halo", "Swarm & Granular", "fx", 18,
        harmonics=0.56, timbre=0.62, morph=0.72, decay=0.74, lpg_colour=0.76,
        attack=0.18, env_decay=0.85, sustain=0.80, release=1.10, aux_mix=0.46, stereo_width=0.76,
        rings_mix=0.30, rings_model=1, rings_damping=0.80,
        clouds_mix=0.44, clouds_time=0.88,
        comment="Dust particle resonator cloud feeding sympathetic strings",
    ),
    make_patch(
        "Swarm Trance Anthem Lead", "Swarm & Granular", "lead", 16,
        harmonics=0.32, timbre=0.74, morph=0.42, timbre_mod=0.24, decay=0.54, lpg_colour=0.84,
        attack=0.010, env_decay=0.35, sustain=0.88, release=0.28, aux_mix=0.48, stereo_width=0.68,
        clouds_mix=0.24, clouds_time=0.68,
        comment="Wide pitch-clustered 8-sawtooth trance lead",
    ),
    make_patch(
        "Clocked Lo-Fi Texture", "Swarm & Granular", "fx", 17,
        harmonics=0.62, timbre=0.48, morph=0.66, timbre_mod=0.30, decay=0.60, lpg_colour=0.70,
        attack=0.08, env_decay=0.60, sustain=0.74, release=0.75, aux_mix=0.44, stereo_width=0.65,
        clouds_mix=0.34, clouds_time=0.76,
        comment="Sample-rate-clocked dual bandpass noise texture",
    ),
    make_patch(
        "Aurora Borealis Shimmer", "Swarm & Granular", "pad", 18,
        harmonics=0.38, timbre=0.54, morph=0.82, decay=0.80, lpg_colour=0.72,
        attack=0.32, env_decay=1.10, sustain=0.85, release=1.40, aux_mix=0.50, stereo_width=0.80,
        rings_mix=0.36, rings_model=5, rings_damping=0.82,
        clouds_mix=0.46, clouds_time=0.90, clouds_lp=0.68,
        comment="Allpass particle network + Rings String&Reverb + Clouds shimmer",
    ),
    make_patch(
        "Granular Raindrops Arp", "Swarm & Granular", "arp", 18,
        harmonics=0.48, timbre=0.66, morph=0.54, decay=0.44, lpg_colour=0.74,
        use_adsr=False, aux_mix=0.45, stereo_width=0.66,
        rings_mix=0.26, rings_model=0, clouds_mix=0.30, clouds_time=0.72,
        comment="Pitched particle droplets exciting modal resonators",
    ),
    make_patch(
        "Resonant Wind Sweep", "Swarm & Granular", "fx", 17,
        harmonics=0.78, timbre=0.56, morph=0.84, timbre_mod=0.26, decay=0.72, lpg_colour=0.68,
        attack=0.24, env_decay=0.90, sustain=0.78, release=1.10, aux_mix=0.42, stereo_width=0.70,
        clouds_mix=0.40, clouds_time=0.84,
        comment="High-Q bandpass noise wind Choir",
    ),
    make_patch(
        "Swarm Drone Cathedral", "Swarm & Granular", "chord", 16,
        harmonics=0.68, timbre=0.50, morph=0.76, decay=0.78, lpg_colour=0.68,
        attack=0.22, env_decay=0.90, sustain=0.86, release=1.20, aux_mix=0.50, stereo_width=0.75,
        rings_mix=0.25, rings_model=4, clouds_mix=0.44, clouds_time=0.88,
        comment="Harmonic sine/saw swarm cluster chord",
    ),
    make_patch(
        "Dust & Sympathy Pluck", "Swarm & Granular", "pluck", 16,
        harmonics=0.24, timbre=0.64, morph=0.32, timbre_mod=0.40, decay=0.42, lpg_colour=0.60,
        use_adsr=False, aux_mix=0.45, stereo_width=0.60,
        rings_mix=0.24, rings_model=1, clouds_mix=0.24,
        comment="Short burst granular swarm pluck",
    ),

    # =========================================================================
    # 8. Analog Drums (9 presets)
    # =========================================================================
    make_patch(
        "808 Sub Boom Kick", "Analog Drums", "drum", 21,
        harmonics=0.18, timbre=0.36, morph=0.74, decay=0.68, lpg_colour=0.60,
        base_note=36.0, keytrack=0.20, use_adsr=False, aux_mix=0.15, stereo_width=0.05, gain=0.92,
        comment="Deep booming 808 analog sub kick drum",
    ),
    make_patch(
        "909 Warehouse Techno Kick", "Analog Drums", "drum", 21,
        harmonics=0.56, timbre=0.62, morph=0.44, decay=0.48, lpg_colour=0.78,
        base_note=38.0, keytrack=0.18, use_adsr=False, aux_mix=0.30, stereo_width=0.08, gain=0.92,
        clouds_mix=0.08, clouds_time=0.45,
        comment="Punchy overdriven 909 attack kick drum",
    ),
    make_patch(
        "Crisp Analog Snare", "Analog Drums", "drum", 22,
        harmonics=0.46, timbre=0.54, morph=0.50, decay=0.48, lpg_colour=0.78,
        base_note=50.0, keytrack=0.15, use_adsr=False, aux_mix=0.28, stereo_width=0.20, gain=0.88,
        clouds_mix=0.12, clouds_time=0.42,
        comment="Classic dual-bridged-T analog snare drum",
    ),
    make_patch(
        "Electro Snap Snare", "Analog Drums", "drum", 22,
        harmonics=0.68, timbre=0.72, morph=0.34, decay=0.38, lpg_colour=0.85,
        base_note=54.0, keytrack=0.20, use_adsr=False, aux_mix=0.40, stereo_width=0.25, gain=0.88,
        clouds_mix=0.14, clouds_time=0.46,
        comment="Tight snappy electro snare / clap hybrid",
    ),
    make_patch(
        "Metallic Closed Hi-Hat", "Analog Drums", "drum", 23,
        harmonics=0.48, timbre=0.66, morph=0.22, decay=0.26, lpg_colour=0.88,
        base_note=66.0, keytrack=0.15, use_adsr=False, aux_mix=0.35, stereo_width=0.30, gain=0.82,
        comment="6-oscillator square-network closed analog hi-hat",
    ),
    make_patch(
        "Sizzling Open Cymbal", "Analog Drums", "drum", 23,
        harmonics=0.62, timbre=0.74, morph=0.78, decay=0.68, lpg_colour=0.90,
        base_note=68.0, keytrack=0.20, use_adsr=False, aux_mix=0.42, stereo_width=0.42, gain=0.82,
        clouds_mix=0.18, clouds_time=0.58,
        comment="Shimmering open analog hi-hat / ride cymbal",
    ),
    make_patch(
        "Modular FM Tom", "Analog Drums", "drum", 21,
        harmonics=0.38, timbre=0.52, morph=0.52, fm_amount=0.35, decay=0.50, lpg_colour=0.72,
        base_note=48.0, keytrack=0.50, use_adsr=False, aux_mix=0.32, stereo_width=0.22, gain=0.88,
        clouds_mix=0.14, clouds_time=0.50,
        comment="Pitched analog synth tom across the keyboard",
    ),
    make_patch(
        "Industrial Metallic Hit", "Analog Drums", "drum", 20,
        harmonics=0.84, timbre=0.78, morph=0.40, decay=0.45, lpg_colour=0.82,
        base_note=52.0, keytrack=0.40, use_adsr=False, aux_mix=0.40, stereo_width=0.48, gain=0.86,
        rings_mix=0.25, rings_model=0, clouds_mix=0.24, clouds_time=0.64,
        comment="Struck modal anvil / industrial percussion hit",
    ),
    make_patch(
        "Crunch Noise Rimshot", "Analog Drums", "drum", 22,
        harmonics=0.22, timbre=0.80, morph=0.18, decay=0.24, lpg_colour=0.85,
        base_note=58.0, keytrack=0.25, use_adsr=False, aux_mix=0.36, stereo_width=0.22, gain=0.86,
        clouds_mix=0.10, clouds_time=0.38,
        comment=" Woody tight rimshot / transient percussion",
    ),
]

# Normalize human display name for "choir-of-the-ancients" if lowercase slug crept in
for _p in PRESET_DEFINITIONS:
    if _p["name"] == "choir-of-the-ancients":
        _p["name"] = "Choir of the Ancients"
    _p["comment"] = _p["comment"].strip()


def main() -> int:
    root_dir = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Generate Plaits + Rings/Clouds presets and Schema-v1 preset-manifest.json."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=root_dir / "presets",
        help="Directory where individual preset JSON files are written",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root_dir / "presets" / "preset-manifest.json",
        help="Output path for Schema-v1 preset-manifest.json",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Write minified JSON manifest without indentation",
    )
    args = parser.parse_args()

    data_dir = args.data_dir.resolve()
    data_dir.mkdir(parents=True, exist_ok=True)

    manifest_presets: list[dict[str, Any]] = []
    role_counts: dict[str, int] = {}
    category_counts: dict[str, int] = {}
    seen_ids: set[str] = set()

    for patch in PRESET_DEFINITIONS:
        cat_slug = slugify(patch["category"])
        name_slug = slugify(patch["name"])
        preset_id = f"factory/{cat_slug}/{name_slug}"
        if preset_id in seen_ids:
            raise ValueError(f"Duplicate preset ID: {preset_id}")
        seen_ids.add(preset_id)

        rel_path = f"{cat_slug}/{name_slug}.json"
        out_file = data_dir / rel_path
        out_file.parent.mkdir(parents=True, exist_ok=True)

        patch_bytes = (json.dumps(patch, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        out_file.write_bytes(patch_bytes)

        role = patch["role"]
        cat = patch["category"]
        role_counts[role] = role_counts.get(role, 0) + 1
        category_counts[cat] = category_counts.get(cat, 0) + 1

        manifest_presets.append(
            {
                "id": preset_id,
                "name": patch["name"],
                "category": cat,
                "role": role,
                "fxpPath": rel_path,
                "sha256": sha256_bytes(patch_bytes),
                "sizeBytes": len(patch_bytes),
                "requiredAssets": [],
                "shuffleEligible": True,
                "engineIndex": patch["engine"],
                "engineName": patch["engineName"],
                "hasRingsSend": patch["ringsMix"] > 0.0,
                "hasCloudsReverb": patch["cloudsMix"] > 0.0,
            }
        )

    manifest = {
        "schemaVersion": 1,
        "engine": "plaits-wasm",
        "stats": {
            "totalPresets": len(manifest_presets),
            "shuffleEligible": sum(1 for p in manifest_presets if p["shuffleEligible"]),
            "externalAssetCount": 0,
            "categories": dict(sorted(category_counts.items())),
            "roles": dict(sorted(role_counts.items())),
        },
        "assets": {},
        "presets": manifest_presets,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as fh:
        if args.compact:
            json.dump(manifest, fh, separators=(",", ":"), ensure_ascii=False)
        else:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
            fh.write("\n")

    print(
        f"Wrote {len(manifest_presets)} presets into {data_dir} and manifest {args.output} "
        f"({args.output.stat().st_size / 1024:.1f} KB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
