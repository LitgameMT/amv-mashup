"""Analyze a BGM track (optionally sliced) with librosa to extract BPM, beats,
downbeats, strong onsets, RMS energy curve, and high-level section suggestions.

Usage:
    python analyze_bgm.py "<bgm_path>" --start 0 --end 70 --out "<beats.json>"
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np


def slice_to_wav(src: Path, start: float, end: float | None, dst: Path) -> None:
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.4f}"]
    if end is not None:
        cmd += ["-t", f"{end - start:.4f}"]
    cmd += ["-i", str(src), "-ac", "1", "-ar", "22050", "-f", "wav", str(dst)]
    subprocess.run(cmd, check=True)


def analyze(bgm_path: Path, start: float, end: float | None, out_path: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="amv_bgm_") as td:
        wav_path = Path(td) / "slice.wav"
        slice_to_wav(bgm_path, start, end, wav_path)
        y, sr = librosa.load(str(wav_path), sr=22050, mono=True)

    duration = float(librosa.get_duration(y=y, sr=sr))
    hop_length = 512

    # Beat tracking
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)
    tempo, beat_frames = librosa.beat.beat_track(
        onset_envelope=onset_env, sr=sr, hop_length=hop_length
    )
    bpm = float(np.atleast_1d(tempo)[0])
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop_length)
    beat_strengths = onset_env[np.clip(beat_frames, 0, len(onset_env) - 1)]

    # Percussive / strong onsets (for rapid-fire impact cuts)
    _, y_perc = librosa.effects.hpss(y)
    perc_env = librosa.onset.onset_strength(y=y_perc, sr=sr, hop_length=hop_length)
    onset_frames = librosa.onset.onset_detect(
        onset_envelope=perc_env,
        sr=sr,
        hop_length=hop_length,
        wait=max(1, int(0.14 * sr / hop_length)),
        delta=0.12,
    )
    onset_times = librosa.frames_to_time(onset_frames, sr=sr, hop_length=hop_length)
    onset_vals = perc_env[np.clip(onset_frames, 0, len(perc_env) - 1)]
    norm_perc = onset_vals / (float(np.max(onset_vals)) + 1e-8)

    # RMS energy per second (0.5s resolution)
    rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
    rms_times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop_length)
    rms_norm = rms / (float(np.max(rms)) + 1e-8)

    energy_bins = []
    step = 0.5
    t = 0.0
    while t < duration:
        mask = (rms_times >= t) & (rms_times < t + step)
        val = float(np.mean(rms_norm[mask])) if np.any(mask) else 0.0
        energy_bins.append({"t": round(t, 2), "e": round(val, 3)})
        t += step

    # Find notable drops (large jump in RMS over ~1s) and pauses (local dips)
    drops = []
    for i in range(2, len(energy_bins) - 1):
        prev_e = float(np.mean([energy_bins[j]["e"] for j in range(max(0, i - 3), i)]))
        cur_e = energy_bins[i]["e"]
        nxt_e = energy_bins[i + 1]["e"]
        jump = max(cur_e, nxt_e) - prev_e
        if jump > 0.24 and max(cur_e, nxt_e) > 0.48:
            if not drops or energy_bins[i]["t"] - drops[-1]["t"] > 2.5:
                drops.append(
                    {
                        "t": energy_bins[i]["t"],
                        "jump": round(jump, 3),
                        "prev_e": round(prev_e, 3),
                        "cur_e": round(max(cur_e, nxt_e), 3),
                    }
                )

    # Infer downbeats (4/4 phase maximizing average beat strength)
    phase_scores = []
    for p in range(4):
        vals = beat_strengths[p::4]
        phase_scores.append(float(np.mean(vals)) if len(vals) else 0.0)
    downbeat_phase = int(np.argmax(phase_scores))
    downbeats = [round(float(bt), 3) for bt in beat_times[downbeat_phase::4]]

    norm_beat_s = beat_strengths / (float(np.max(beat_strengths)) + 1e-8)

    # Low-energy dips (great for snap/sheathe/pause cuts)
    dips = []
    for i in range(2, len(energy_bins) - 2):
        e = energy_bins[i]["e"]
        if (
            e < energy_bins[i - 1]["e"]
            and e <= energy_bins[i + 1]["e"]
            and e < 0.42
        ):
            if not dips or energy_bins[i]["t"] - dips[-1]["t"] > 2.0:
                dips.append({"t": energy_bins[i]["t"], "e": round(e, 3)})

    result = {
        "source": str(bgm_path),
        "slice_start": start,
        "slice_end": end if end is not None else round(start + duration, 3),
        "duration": round(duration, 3),
        "bpm": round(bpm, 2),
        "beat_interval": round(60.0 / bpm, 4) if bpm > 0 else 0.5,
        "beats": [
            {"i": idx, "t": round(float(bt), 3), "s": round(float(bs), 3)}
            for idx, (bt, bs) in enumerate(zip(beat_times, norm_beat_s))
        ],
        "downbeats": downbeats,
        "strong_onsets": [
            {"t": round(float(ot), 3), "s": round(float(os_), 3)}
            for ot, os_ in zip(onset_times, norm_perc)
            if os_ >= 0.42
        ],
        "drops": drops,
        "dips": dips,
        "energy_half_sec": energy_bins,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK bpm={bpm:.2f} duration={duration:.2f}s beats={len(beat_times)} downbeats={len(downbeats)} drops={len(drops)}")
    print("Drops:", drops)
    print("Dips:", dips)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bgm", type=Path)
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--end", type=float, default=None)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    analyze(args.bgm, args.start, args.end, args.out)


if __name__ == "__main__":
    main()
