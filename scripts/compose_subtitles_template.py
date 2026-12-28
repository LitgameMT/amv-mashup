"""Composite Chromium-rendered transparent kinetic typography & bilingual lyrics
onto a base AMV MP4, adding optional scene-matched dialogue atmosphere FX.
Keeps the base video's audio stream untouched (-c:a copy).

Usage:
    python compose_subtitles_template.py --base-video input.mp4 --work-dir subs_work --out output_SUB.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Composite transparent kinetic subtitles & bilingual lyrics onto AMV.")
    parser.add_argument("--base-video", type=Path, required=True, help="Input AMV video (with audio)")
    parser.add_argument("--work-dir", type=Path, required=True, help="Directory containing lyrics.json, seq_manifest.json, lyrics_png/")
    parser.add_argument("--out", type=Path, required=True, help="Output MP4 path")
    args = parser.parse_args()

    BASE_VIDEO = args.base_video
    WORK = args.work_dir
    OUT_VIDEO = args.out
    lyrics = json.loads((WORK / "lyrics.json").read_text(encoding="utf-8"))
    manifest = json.loads((WORK / "seq_manifest.json").read_text(encoding="utf-8"))

    inputs = ["-i", str(BASE_VIDEO)]
    fc = []

    # Step 1: Scene-matched subtle full-frame atmosphere FX while characters speak
    # - Archer "知れたこと" (34.32 - 36.48s): cool cinematic desaturation + crisp contrast
    # - Illya screaming (1.60 - 4.48s): subtle heightened contrast + crimson warmth
    fc.append(
        "[0:v]"
        "eq=saturation=0.52:contrast=1.18:brightness=-0.03:enable='between(t,34.32,36.48)',"
        "colorbalance=rs=-0.06:gs=-0.02:bs=0.09:enable='between(t,34.32,36.48)',"
        "eq=contrast=1.14:saturation=1.18:enable='between(t,1.50,4.48)',"
        "colorbalance=rs=0.08:gs=-0.02:bs=-0.02:enable='between(t,1.50,4.48)'"
        "[v0]"
    )

    last_v = "v0"
    idx = 1

    # Step 2: Overlay kinetic dynamic sequences (Illya, Archer, Drop, Outro)
    for seq in manifest:
        seq_pattern = str(Path(seq["dir"]) / "f_%04d.png")
        start = float(seq["start"])
        end = float(seq["end"])
        inputs += [
            "-framerate", "30",
            "-start_number", "0",
            "-i", seq_pattern,
        ]
        # Shift sequence PTS so frame 0 lands exactly at `start`
        fc.append(f"[{idx}:v]format=rgba,setpts=PTS-STARTPTS+{start:.4f}/TB[sq{idx}]")
        fc.append(
            f"[{last_v}][sq{idx}]overlay=0:0:eof_action=pass:enable='between(t,{start:.3f},{end:.3f})'[v{idx}]"
        )
        last_v = f"v{idx}"
        idx += 1

    # Step 3: Overlay 16 crisp bilingual lyric PNGs inside bottom 2.39:1 letterbox bar (y=942)
    for item in lyrics:
        png = WORK / "lyrics_png" / f"{item['id']}.png"
        start = float(item["start"])
        end = float(item["end"])
        dur = end - start
        fi = min(0.20, dur * 0.15)
        fo = min(0.18, dur * 0.15)
        inputs += ["-loop", "1", "-t", f"{dur + 0.10:.3f}", "-i", str(png)]
        # Smooth fade in/out + subtle 8px upward float on entry
        fc.append(
            f"[{idx}:v]format=rgba,"
            f"fade=t=in:st=0:d={fi:.3f}:alpha=1,"
            f"fade=t=out:st={max(0.0, dur - fo):.3f}:d={fo:.3f}:alpha=1,"
            f"setpts=PTS-STARTPTS+{start:.4f}/TB[ly{idx}]"
        )
        y_expr = f"942+if(lt(t-{start:.3f},0.20),10*(1-(t-{start:.3f})/0.20),0)"
        fc.append(
            f"[{last_v}][ly{idx}]overlay=x=0:y='{y_expr}':eof_action=pass:"
            f"enable='between(t,{start:.3f},{end:.3f})'[v{idx}]"
        )
        last_v = f"v{idx}"
        idx += 1

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        *inputs,
        "-filter_complex", ";".join(fc),
        "-map", f"[{last_v}]",
        "-map", "0:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(OUT_VIDEO),
    ]
    print(f"RUNNING FFmpeg compose with {len(manifest)} seqs + {len(lyrics)} lyrics...")
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        print("FFMPEG STDERR:", res.stderr[-2500:])
        raise RuntimeError(f"FFmpeg failed: {res.returncode}")
    print(f"COMPOSE_DONE -> {OUT_VIDEO}")


if __name__ == "__main__":
    main()
