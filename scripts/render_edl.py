"""Render a narrative, beat-synced AMV / anime montage from an edit_plan.json using FFmpeg.

Features:
- Frame-accurate slicing (trim + setpts), zero keyframe drift
- Unified output resolution, DAR, SAR=1, fps, yuv420p (prevents aspect & chroma bugs)
- Clean impact effects per shot:
    * none
    * flash_white     (3-frame white flash decay via drawbox)
    * bw_impact       (3-frame high-contrast B&W impact flash, FFmpeg 9.1 safe)
    * punch_zoom      (brief 1.12x -> 1.00x scale punch on beat entry)
    * shake           (brief entry camera shake on heavy drop)
    * fade_in / fade_out (black intro/outro fades)
- Constant speed per shot (`speed`: e.g., 0.7 slow-mo, 1.25 fast cut)
- Dual-layer + Enhanced SFX Audio Engine with Dynamic BGM Ducking:
    * Original clip audio (`sfx_vol`, optional `duck`)
    * Custom/replacement punchy SFX per shot (`extra_sfx`: [{path, offset, vol, duck, duck_ms}])
    * Smooth BGM ducking envelope computed from all duck events so snaps, sword draws,
      clashes, and booms cut cleanly through the music instead of getting buried!
    * Final alimiter + loudnorm to -14 LUFS

Usage:
    python render_edl.py "<edit_plan.json>" --work-dir "<work_dir>" --out "<output.mp4>"
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def run(cmd: list[str]) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        print("FFMPEG ERROR:", " ".join(cmd), file=sys.stderr)
        print(res.stderr[-2500:], file=sys.stderr)
        raise RuntimeError(f"Command failed with exit code {res.returncode}")


def has_audio_stream(path: Path) -> bool:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a",
        "-show_entries",
        "stream=index",
        "-of",
        "csv=p=0",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return bool(res.stdout.strip())


def build_video_filter(
    width: int,
    height: int,
    fps: int,
    out_dur: float,
    speed: float,
    fx_list: list[str],
    sat: float,
    contrast: float,
    letterbox_ratio: float | None = None,
) -> str:
    # Inner active picture area when rendering cinema letterbox (e.g. 2.39:1 in 1920x1080 -> 1920x804)
    if letterbox_ratio and letterbox_ratio > (width / height):
        act_h = int(round(width / letterbox_ratio))
        act_h -= act_h % 2  # keep even for yuv420p
        act_w = width
    else:
        act_w, act_h = width, height

    filters = []
    if abs(speed - 1.0) > 1e-3:
        filters.append(f"setpts=(PTS-STARTPTS)/{speed:.4f}")
    else:
        filters.append("setpts=PTS-STARTPTS")

    filters.append(f"fps={fps}")

    if "punch_zoom" in fx_list:
        zoom_w = int(act_w * 1.14)
        zoom_h = int(act_h * 1.14)
        z_frames = max(2, int(fps * 0.22))
        filters.append(
            f"scale={zoom_w}:{zoom_h}:force_original_aspect_ratio=increase,"
            f"crop={zoom_w}:{zoom_h}"
        )
        filters.append(
            f"zoompan=z='if(lt(on,{z_frames}),1.12-0.12*(on/{z_frames}),1.0)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={act_w}x{act_h}:fps={fps}"
        )
    elif "shake" in fx_list:
        ov_w = act_w + 64
        ov_h = act_h + 36
        filters.append(
            f"scale={ov_w}:{ov_h}:force_original_aspect_ratio=increase,"
            f"crop={ov_w}:{ov_h}"
        )
        filters.append(
            f"crop={act_w}:{act_h}:"
            f"x='32+if(lt(t,0.18),22*sin(t*130)*exp(-t*10),0)':"
            f"y='18+if(lt(t,0.18),14*cos(t*150)*exp(-t*10),0)'"
        )
    else:
        filters.append(
            f"scale={act_w}:{act_h}:force_original_aspect_ratio=increase,"
            f"crop={act_w}:{act_h}"
        )

    filters.append("setsar=1")
    filters.append("format=yuv420p")

    if abs(sat - 1.0) > 1e-3 or abs(contrast - 1.0) > 1e-3:
        filters.append(f"eq=saturation={sat:.2f}:contrast={contrast:.2f}")

    # B&W impact flash on first 3 frames (FFmpeg 9.1 safe: enable='lt(n,3)')
    if "bw_impact" in fx_list:
        filters.append("hue=s=0:enable='lt(n,3)'")
        filters.append("eq=contrast=1.65:brightness=0.10:enable='lt(n,3)'")

    if "flash_white" in fx_list:
        filters.append("drawbox=x=0:y=0:w=iw:h=ih:color=white@0.82:t=fill:enable='eq(n,0)'")
        filters.append("drawbox=x=0:y=0:w=iw:h=ih:color=white@0.44:t=fill:enable='eq(n,1)'")
        filters.append("drawbox=x=0:y=0:w=iw:h=ih:color=white@0.18:t=fill:enable='eq(n,2)'")

    if "flash_black_in" in fx_list:
        filters.append("drawbox=x=0:y=0:w=iw:h=ih:color=black@0.85:t=fill:enable='eq(n,0)'")

    # Apply uniform cinema letterbox bars AFTER inner flashes/effects so bars stay pure black
    if act_h < height:
        pad_y = (height - act_h) // 2
        filters.append(f"pad={width}:{height}:0:{pad_y}:black")

    if "fade_in" in fx_list:
        filters.append(f"fade=t=in:st=0:d={min(0.9, out_dur * 0.45):.3f}")
    if "fade_out" in fx_list:
        fd = min(1.3, out_dur * 0.5)
        filters.append(f"fade=t=out:st={max(0.0, out_dur - fd):.3f}:d={fd:.3f}")

    filters.append(f"trim=duration={out_dur:.4f},setpts=PTS-STARTPTS")
    return ",".join(filters)


def decode_to_wav(src: Path, dst: Path, start: float = 0.0, duration: float | None = None, af: str = "") -> None:
    cmd = ["ffmpeg", "-y", "-v", "error"]
    if start > 0:
        cmd += ["-ss", f"{start:.4f}"]
    if duration is not None:
        cmd += ["-t", f"{duration:.4f}"]
    cmd += ["-i", str(src), "-vn"]
    if af:
        cmd += ["-af", af]
    cmd += ["-ac", "2", "-ar", "48000", str(dst)]
    run(cmd)


def mix_audio_with_ducking(
    bgm_src: Path,
    bgm_start: float,
    bgm_dur: float,
    bgm_vol: float,
    fade_in: float,
    fade_out: float,
    sfx_events: list[tuple[Path, float, float, float, float]],  # (wav, t_sec, vol, duck, duck_dur)
    work_dir: Path,
    out_wav: Path,
) -> None:
    sr = 48000
    n_samples = int(round(bgm_dur * sr))
    bgm_tmp = work_dir / "_bgm_slice.wav"
    decode_to_wav(bgm_src, bgm_tmp, start=bgm_start, duration=bgm_dur)
    bgm_data, _ = sf.read(str(bgm_tmp), dtype="float32", always_2d=True)
    if len(bgm_data) < n_samples:
        bgm_data = np.pad(bgm_data, ((0, n_samples - len(bgm_data)), (0, 0)))
    else:
        bgm_data = bgm_data[:n_samples]

    # Global BGM gain envelope with fade in/out + dynamic ducking around punchy SFX
    env = np.full(n_samples, bgm_vol, dtype=np.float32)
    fi_n = min(n_samples, int(round(fade_in * sr)))
    if fi_n > 0:
        env[:fi_n] *= np.linspace(0.0, 1.0, fi_n, dtype=np.float32)
    fo_n = min(n_samples, int(round(fade_out * sr)))
    if fo_n > 0:
        env[-fo_n:] *= np.linspace(1.0, 0.0, fo_n, dtype=np.float32)

    duck_curve = np.ones(n_samples, dtype=np.float32)
    for _, t_sec, _, duck_amt, duck_dur in sfx_events:
        if duck_amt <= 0.01:
            continue
        target_gain = max(0.15, 1.0 - float(duck_amt))
        a_n = int(round(0.015 * sr))  # fast 15ms attack
        h_n = int(round(max(0.04, duck_dur) * sr))
        r_n = int(round(0.18 * sr))  # smooth 180ms release
        start_i = max(0, int(round((t_sec - 0.012) * sr)))
        if start_i >= n_samples:
            continue
        seg = np.concatenate([
            np.linspace(1.0, target_gain, a_n, dtype=np.float32),
            np.full(h_n, target_gain, dtype=np.float32),
            np.linspace(target_gain, 1.0, r_n, dtype=np.float32),
        ])
        end_i = min(n_samples, start_i + len(seg))
        duck_curve[start_i:end_i] = np.minimum(duck_curve[start_i:end_i], seg[: end_i - start_i])

    mixed = bgm_data * (env * duck_curve)[:, None]

    # Sum SFX layers on top
    for wav_path, t_sec, vol, _, _ in sfx_events:
        if vol <= 0.005 or not wav_path.exists():
            continue
        s_data, _ = sf.read(str(wav_path), dtype="float32", always_2d=True)
        start_i = int(round(t_sec * sr))
        if start_i >= n_samples:
            continue
        if start_i < 0:
            s_data = s_data[-start_i:]
            start_i = 0
        end_i = min(n_samples, start_i + len(s_data))
        if end_i > start_i:
            mixed[start_i:end_i] += s_data[: end_i - start_i] * float(vol)

    # Soft limiter before writing raw pre-loudnorm wav
    raw_wav = work_dir / "_raw_mix.wav"
    mixed = np.tanh(mixed * 0.92) / 0.92
    peak = float(np.max(np.abs(mixed)))
    if peak > 0.97:
        mixed *= 0.97 / peak
    sf.write(str(raw_wav), mixed.astype(np.float32), sr, subtype="PCM_16")

    # Normalize loudness cleanly to -14 LUFS via FFmpeg loudnorm
    run([
        "ffmpeg", "-y", "-v", "error", "-i", str(raw_wav),
        "-af", "alimiter=limit=0.95,loudnorm=I=-14:TP=-1.2:LRA=11",
        "-ar", "48000", "-ac", "2", str(out_wav),
    ])
    bgm_tmp.unlink(missing_ok=True)
    raw_wav.unlink(missing_ok=True)


def render_plan(plan_path: Path, work_dir: Path, out_path: Path) -> None:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    width = int(plan.get("width", 1280))
    height = int(plan.get("height", 720))
    fps = int(plan.get("fps", 30))
    sat = float(plan.get("grade_saturation", 1.08))
    contrast = float(plan.get("grade_contrast", 1.06))
    lb_ratio = plan.get("letterbox_ratio", None)
    letterbox_ratio = float(lb_ratio) if lb_ratio is not None else None
    shots = plan["shots"]
    bgm = plan["bgm"]

    work_dir.mkdir(parents=True, exist_ok=True)
    seg_dir = work_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir = work_dir / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)

    concat_lines = []
    sfx_events: list[tuple[Path, float, float, float, float]] = []
    timeline_t = 0.0

    for idx, shot in enumerate(shots):
        src = Path(shot["src"])
        if not src.exists():
            raise FileNotFoundError(f"Missing clip: {src}")
        t_start = float(shot["t_start"])
        t_end = float(shot["t_end"])
        out_dur = max(1.0 / fps, t_end - t_start)
        frames = max(1, round(out_dur * fps))
        out_dur_exact = frames / fps

        in_start = float(shot.get("in", 0.0))
        speed = float(shot.get("speed", 1.0))
        src_dur = out_dur_exact * speed
        fx_raw = shot.get("fx", [])
        fx_list = [fx_raw] if isinstance(fx_raw, str) else list(fx_raw)

        seg_file = seg_dir / f"seg_{idx:03d}.mp4"
        vf = build_video_filter(width, height, fps, out_dur_exact, speed, fx_list, sat, contrast, letterbox_ratio)

        run([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{in_start:.4f}",
            "-t", f"{src_dur + 0.14:.4f}",
            "-i", str(src),
            "-an", "-vf", vf,
            "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", str(seg_file),
        ])
        concat_lines.append(f"file '{seg_file.as_posix()}'")

        # 1) Optional original clip audio/SFX
        sfx_vol = float(shot.get("sfx_vol", 0.0))
        if sfx_vol > 0.01 and has_audio_stream(src):
            sfx_file = sfx_dir / f"orig_{idx:03d}.wav"
            sfx_in = float(shot.get("sfx_in", in_start))
            sfx_dur = float(shot.get("sfx_dur", out_dur_exact))
            atempo = f"atempo={speed:.4f}," if abs(speed - 1.0) > 1e-3 and 0.5 <= speed <= 2.0 and not shot.get("sfx_keep_speed", False) else ""
            hp = int(shot.get("sfx_highpass", 110))
            af = (
                f"{atempo}highpass=f={hp},"
                f"afade=t=in:st=0:d=0.012,"
                f"afade=t=out:st={max(0.0, sfx_dur - 0.04):.3f}:d=0.04"
            )
            decode_to_wav(src, sfx_file, start=sfx_in, duration=sfx_dur * (speed if atempo else 1.0) + 0.05, af=af)
            sfx_events.append((
                sfx_file,
                max(0.0, t_start + float(shot.get("sfx_offset", 0.0))),
                sfx_vol,
                float(shot.get("duck", 0.0)),
                float(shot.get("duck_dur", 0.22)),
            ))

        # 2) Optional enhanced / replacement SFX layers
        for e_idx, ex in enumerate(shot.get("extra_sfx", [])):
            ex_path = Path(ex["path"])
            if not ex_path.exists():
                raise FileNotFoundError(f"Missing extra SFX: {ex_path}")
            ex_t = max(0.0, t_start + float(ex.get("offset", 0.0)))
            ex_vol = float(ex.get("vol", 0.85))
            ex_duck = float(ex.get("duck", 0.0))
            ex_duck_dur = float(ex.get("duck_dur", 0.22))
            if ex_path.suffix.lower() != ".wav":
                conv = sfx_dir / f"ex_{idx:03d}_{e_idx}.wav"
                decode_to_wav(ex_path, conv)
                ex_path = conv
            sfx_events.append((ex_path, ex_t, ex_vol, ex_duck, ex_duck_dur))

        timeline_t = t_end

    # Also support global standalone SFX cues (`global_sfx`)
    for g_idx, gx in enumerate(plan.get("global_sfx", [])):
        g_path = Path(gx["path"])
        if not g_path.exists():
            raise FileNotFoundError(f"Missing global SFX: {g_path}")
        sfx_events.append((
            g_path,
            max(0.0, float(gx["t"])),
            float(gx.get("vol", 0.85)),
            float(gx.get("duck", 0.0)),
            float(gx.get("duck_dur", 0.22)),
        ))

    list_file = work_dir / "concat.txt"
    list_file.write_text("\n".join(concat_lines), encoding="utf-8")
    merged_video = work_dir / "merged_video.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(merged_video)])

    bgm_src = Path(bgm["src"])
    bgm_start = float(bgm.get("start", 0.0))
    bgm_end = float(bgm.get("end", bgm_start + timeline_t))
    bgm_dur = bgm_end - bgm_start
    mixed_audio = work_dir / "mixed_audio.wav"
    mix_audio_with_ducking(
        bgm_src=bgm_src,
        bgm_start=bgm_start,
        bgm_dur=bgm_dur,
        bgm_vol=float(bgm.get("volume", 0.88)),
        fade_in=float(bgm.get("fade_in", 0.2)),
        fade_out=float(bgm.get("fade_out", 1.5)),
        sfx_events=sfx_events,
        work_dir=work_dir,
        out_wav=mixed_audio,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(merged_video), "-i", str(mixed_audio),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
        "-shortest", "-movflags", "+faststart", str(out_path),
    ])
    print(f"RENDERED {len(shots)} shots, {len(sfx_events)} sfx cues -> {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("plan", type=Path)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    render_plan(args.plan, args.work_dir, args.out)


if __name__ == "__main__":
    main()
