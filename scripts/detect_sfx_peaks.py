"""Detect exact acoustic transient peaks (snap, sheathe click, blade ring, clash)
in source video clips so replacement/layered SFX align frame-accurately with
the actual visible action.

Usage:
    python detect_sfx_peaks.py "<video1>" "<video2>" ...
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, find_peaks, sosfilt


def extract_mono(src: Path, dst: Path, sr: int = 48000) -> np.ndarray:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", str(sr), str(dst)],
        check=True,
    )
    data, _ = sf.read(str(dst), dtype="float32")
    return data


def analyze_clip(path: Path, top_k: int = 3) -> None:
    sr = 48000
    with tempfile.TemporaryDirectory(prefix="amv_pk_") as td:
        wav = Path(td) / "a.wav"
        try:
            y = extract_mono(path, wav, sr)
        except Exception as e:
            print(f"ERR {path.name}: {e}")
            return
    if len(y) < sr * 0.05:
        print(f"SHORT {path.name}")
        return
    # High-band (1.5kHz - 10kHz) catches snaps, clicks, steel rings, sword clashes best
    sos = butter(3, [1500 / (sr / 2), 10000 / (sr / 2)], btype="band", output="sos")
    yh = sosfilt(sos, y)
    win = int(0.015 * sr)  # 15ms RMS window
    env_full = np.sqrt(np.convolve(y ** 2, np.ones(win) / win, mode="same"))
    env_hi = np.sqrt(np.convolve(yh ** 2, np.ones(win) / win, mode="same"))
    score = env_hi / (float(np.max(env_hi)) + 1e-8) * 0.75 + env_full / (float(np.max(env_full)) + 1e-8) * 0.25
    peaks, props = find_peaks(score, height=0.35, distance=int(0.18 * sr), prominence=0.15)
    order = np.argsort(score[peaks])[::-1][:top_k] if len(peaks) else []
    hits = [(round(float(peaks[i]) / sr, 3), round(float(score[peaks[i]]), 2)) for i in order]
    hits.sort(key=lambda x: x[0])
    dur = len(y) / sr
    print(f"{path.name:28s} dur={dur:.2f}s  peaks={hits}")


def main() -> None:
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.exists():
            analyze_clip(p)


if __name__ == "__main__":
    main()
