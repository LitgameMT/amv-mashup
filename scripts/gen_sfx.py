"""Synthesize crisp, punchy, copyright-free cinematic AMV sound effects (48kHz stereo WAV).

Generated SFX:
- snap_hit.wav       : crisp double-layered finger snap with subtle low thump
- sword_draw.wav     : bright metallic katana draw ring
- sheathe_click.wav  : cold metallic sword-sheathing click
- slash_whoosh.wav   : fast sweeping blade whoosh
- metal_clash.wav    : sharp steel-on-steel spark clash
- sub_boom.wav       : cinematic sub-bass drop impact
- black_flash.wav    : aggressive distorted impact boom for black-flash cuts
- riser_2s.wav       : 2.0s rising tension sweep before main drop

Usage:
    python gen_sfx.py --out-dir "<sfx_dir>"
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

SR = 48000


def norm(sig: np.ndarray, peak: float = 0.92) -> np.ndarray:
    m = float(np.max(np.abs(sig))) + 1e-8
    return (sig / m * peak).astype(np.float32)


def stereo(mono: np.ndarray, pan_ms: float = 0.0) -> np.ndarray:
    if pan_ms <= 0:
        return np.stack([mono, mono], axis=-1)
    shift = int(SR * pan_ms / 1000.0)
    right = np.concatenate([np.zeros(shift, dtype=np.float32), mono[:-shift]]) if shift < len(mono) else mono
    return np.stack([mono, right], axis=-1)


def bandpass(sig: np.ndarray, low: float, high: float, order: int = 3) -> np.ndarray:
    sos = butter(order, [low / (SR / 2), high / (SR / 2)], btype="band", output="sos")
    return sosfilt(sos, sig)


def highpass(sig: np.ndarray, freq: float, order: int = 3) -> np.ndarray:
    sos = butter(order, freq / (SR / 2), btype="high", output="sos")
    return sosfilt(sos, sig)


def gen_snap_hit(rng: np.random.Generator) -> np.ndarray:
    dur = 0.36
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    noise = rng.standard_normal(len(t))
    # Ultra-crisp snap crack (2 layers: sharp skin slap + airy high click)
    crack_hi = bandpass(noise, 1900, 6800, 4) * np.exp(-t * 95)
    crack_mid = bandpass(noise, 900, 2600, 3) * np.exp(-t * 62)
    # Subtle micro-delay second transient for realistic snap body
    t2 = np.maximum(0.0, t - 0.008)
    mask2 = (t >= 0.008).astype(np.float32)
    body = np.sin(2 * np.pi * (165 * np.exp(-t2 * 18) + 65) * t2) * np.exp(-t2 * 38) * mask2
    # Tiny metallic room tail
    tail = bandpass(rng.standard_normal(len(t)), 1400, 5200, 2) * np.exp(-t * 16) * 0.14
    out = crack_hi * 1.15 + crack_mid * 0.7 + body * 0.38 + tail
    return stereo(norm(out, 0.94), pan_ms=0.25)


def gen_sheathe_click(rng: np.random.Generator) -> np.ndarray:
    dur = 0.42
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    # Fast metal slide then crisp latch click at t=0.05s
    slide_env = np.exp(-((t - 0.025) ** 2) / (2 * 0.018 ** 2))
    slide = bandpass(rng.standard_normal(len(t)), 2800, 8500, 3) * slide_env * 0.45
    dt = np.maximum(0.0, t - 0.055)
    m = (t >= 0.055).astype(np.float32)
    click = (
        np.sin(2 * np.pi * 2150 * dt) * np.exp(-dt * 42) * 0.55
        + np.sin(2 * np.pi * 3480 * dt) * np.exp(-dt * 58) * 0.45
        + np.sin(2 * np.pi * 5120 * dt) * np.exp(-dt * 75) * 0.30
        + np.sin(2 * np.pi * 420 * dt) * np.exp(-dt * 55) * 0.35
    ) * m
    snap = bandpass(rng.standard_normal(len(t)), 2200, 9000, 4) * np.exp(-dt * 120) * m * 0.85
    out = slide + click + snap
    return stereo(norm(out, 0.92), pan_ms=0.35)


def gen_sword_draw(rng: np.random.Generator) -> np.ndarray:
    dur = 0.85
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    # Rising metallic scrape + shimmering harmonic ring
    env_ring = (1.0 - np.exp(-t * 40)) * np.exp(-t * 5.2)
    freqs = [1480, 2320, 3690, 5240, 6810]
    amps = [0.40, 0.45, 0.35, 0.25, 0.16]
    ring = np.zeros_like(t)
    for f, a in zip(freqs, amps):
        wobble = f * (1.0 + 0.015 * np.sin(2 * np.pi * 9 * t) - 0.08 * np.exp(-t * 14))
        ring += a * np.sin(2 * np.pi * np.cumsum(wobble) / SR) * env_ring
    scrape = bandpass(rng.standard_normal(len(t)), 3200, 11000, 3) * np.exp(-t * 9.5) * 0.55
    attack = highpass(rng.standard_normal(len(t)), 2000, 3) * np.exp(-t * 60) * 0.5
    out = ring + scrape + attack
    return stereo(norm(out, 0.90), pan_ms=0.8)


def gen_slash_whoosh(rng: np.random.Generator) -> np.ndarray:
    dur = 0.48
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    noise = rng.standard_normal(len(t))
    # Combine low/mid/high swept bands with bell-like movement
    low_b = bandpass(noise, 280, 900, 3) * np.exp(-((t - 0.10) ** 2) / (2 * 0.06 ** 2))
    mid_b = bandpass(noise, 900, 2800, 3) * np.exp(-((t - 0.14) ** 2) / (2 * 0.055 ** 2))
    hi_b = bandpass(noise, 2800, 7500, 3) * np.exp(-((t - 0.17) ** 2) / (2 * 0.045 ** 2))
    edge = np.sin(2 * np.pi * 2600 * t) * np.exp(-((t - 0.16) ** 2) / (2 * 0.03 ** 2)) * 0.12
    out = low_b * 0.8 + mid_b * 1.1 + hi_b * 0.95 + edge
    return stereo(norm(out, 0.88), pan_ms=1.1)


def gen_metal_clash(rng: np.random.Generator) -> np.ndarray:
    dur = 0.60
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    modes = [(1180, 14, 0.45), (1920, 18, 0.55), (2740, 22, 0.48), (3890, 28, 0.36), (5430, 35, 0.25), (7120, 42, 0.16)]
    ring = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, d, a in modes)
    impact = bandpass(rng.standard_normal(len(t)), 1500, 9500, 3) * np.exp(-t * 48) * 1.1
    punch = np.sin(2 * np.pi * (140 * np.exp(-t * 16) + 52) * t) * np.exp(-t * 22) * 0.45
    out = np.tanh((ring + impact + punch) * 1.35)
    return stereo(norm(out, 0.92), pan_ms=0.5)


def gen_sub_boom(rng: np.random.Generator) -> np.ndarray:
    dur = 1.45
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    # Cinematic pitch-drop sub bass + punchy transient
    f = 34.0 + 96.0 * np.exp(-t * 8.5)
    phase = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(phase) * np.exp(-t * 2.9)
    sub_sat = np.tanh(sub * 1.9) * 0.95
    punch = np.sin(2 * np.pi * (210 * np.exp(-t * 32) + 60) * t) * np.exp(-t * 28) * 0.65
    air = bandpass(rng.standard_normal(len(t)), 90, 900, 2) * np.exp(-t * 7.5) * 0.32
    crack = highpass(rng.standard_normal(len(t)), 1800, 2) * np.exp(-t * 45) * 0.25
    out = sub_sat + punch + air + crack
    return stereo(norm(out, 0.95), pan_ms=0.4)


def gen_black_flash(rng: np.random.Generator) -> np.ndarray:
    dur = 1.25
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 32.0 + 180.0 * np.exp(-t * 14.0)
    phase = 2 * np.pi * np.cumsum(f) / SR
    boom = np.tanh(np.sin(phase) * 2.8) * np.exp(-t * 3.4)
    # Sharp glass/thunder crackle
    spark = highpass(rng.standard_normal(len(t)), 2400, 3) * np.exp(-t * 19) * 0.85
    mid_crunch = np.tanh(bandpass(rng.standard_normal(len(t)), 250, 1800, 2) * 3.0) * np.exp(-t * 11) * 0.55
    # High electric ring
    ring = np.sin(2 * np.pi * 3120 * t) * np.exp(-t * 18) * 0.22
    out = boom * 1.0 + spark + mid_crunch + ring
    return stereo(norm(out, 0.96), pan_ms=0.6)


def gen_riser_2s(rng: np.random.Generator) -> np.ndarray:
    dur = 2.0
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    u = t / dur
    # Rising exponential sine + shimmering filtered noise swell
    f = 160.0 * np.exp(u * 3.1)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * (u ** 2.4) * 0.35
    noise = rng.standard_normal(len(t))
    n_lo = bandpass(noise, 300, 1200, 2) * (1 - u) * (u ** 1.3)
    n_mid = bandpass(noise, 1200, 3800, 2) * np.sin(np.pi * u) * (u ** 1.8)
    n_hi = bandpass(noise, 3500, 10000, 2) * (u ** 2.8) * 1.3
    out = tone + n_lo + n_mid + n_hi
    # Sharp cutoff at end for maximum drop impact
    fade_end = np.clip((dur - t) / 0.03, 0.0, 1.0)
    out *= fade_end
    return stereo(norm(out, 0.86), pan_ms=0.9)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2026)

    pack = {
        "snap_hit.wav": gen_snap_hit(rng),
        "sheathe_click.wav": gen_sheathe_click(rng),
        "sword_draw.wav": gen_sword_draw(rng),
        "slash_whoosh.wav": gen_slash_whoosh(rng),
        "metal_clash.wav": gen_metal_clash(rng),
        "sub_boom.wav": gen_sub_boom(rng),
        "black_flash.wav": gen_black_flash(rng),
        "riser_2s.wav": gen_riser_2s(rng),
    }
    for name, data in pack.items():
        dst = args.out_dir / name
        sf.write(str(dst), data, SR, subtype="PCM_16")
        print(f"SFX {name} ({len(data)/SR:.2f}s)")


if __name__ == "__main__":
    main()
