"""Scan video clips in a root folder, probe metadata via ffprobe, and optionally
build labeled contact-sheet grids so an AI agent can visually inspect and tag
pre-split action clips.

Usage:
    python scan_clips.py "<root_dir>" --out-json "<clips.json>" --sheets-dir "<sheets_dir>" --categories "合刀,打响指s,握刀,拔刀,拔刀斩"
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v"}


def probe_video(path: Path) -> dict | None:
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0 or not res.stdout.strip():
        return None
    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        return None
    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v_stream:
        return None
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))
    dur_str = data.get("format", {}).get("duration") or v_stream.get("duration") or "0"
    try:
        duration = float(dur_str)
    except ValueError:
        duration = 0.0
    fps_str = v_stream.get("r_frame_rate", "30/1")
    try:
        num, den = fps_str.split("/")
        fps = float(num) / float(den) if float(den) else 30.0
    except Exception:
        fps = 30.0
    return {
        "path": str(path),
        "name": path.name,
        "width": int(v_stream.get("width", 0)),
        "height": int(v_stream.get("height", 0)),
        "fps": round(fps, 2),
        "duration": round(duration, 3),
        "has_audio": has_audio,
    }


def extract_frame(video_path: Path, t: float, dst: Path, width: int = 320, height: int = 180) -> bool:
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-ss",
        f"{max(0.0, t):.3f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-vf",
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}",
        str(dst),
    ]
    res = subprocess.run(cmd, capture_output=True)
    return res.returncode == 0 and dst.exists()


def load_font(size: int = 16) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ):
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_contact_sheet(
    items: list[dict],
    sheet_path: Path,
    tmp_dir: Path,
    cols: int = 4,
    thumb_w: int = 320,
    thumb_h: int = 180,
) -> None:
    if not items:
        return
    rows = math.ceil(len(items) / cols)
    pad = 8
    label_h = 26
    canvas_w = cols * (thumb_w + pad) + pad
    canvas_h = rows * (thumb_h + label_h + pad) + pad
    canvas = Image.new("RGB", (canvas_w, canvas_h), (20, 20, 24))
    draw = ImageDraw.Draw(canvas)
    font = load_font(15)

    for idx, item in enumerate(items):
        r = idx // cols
        c = idx % cols
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + label_h + pad)
        mid_t = item["duration"] * item.get("sample_ratio", 0.5)
        frame_file = tmp_dir / f"{sheet_path.stem}_{idx}.jpg"
        ok = extract_frame(Path(item["path"]), mid_t, frame_file, thumb_w, thumb_h)
        if ok:
            try:
                with Image.open(frame_file) as im:
                    canvas.paste(im.convert("RGB"), (x, y))
            except Exception:
                pass
            frame_file.unlink(missing_ok=True)
        draw.rectangle([x, y + thumb_h, x + thumb_w, y + thumb_h + label_h], fill=(32, 32, 40))
        label = f"{item['id']} | {item['duration']:.1f}s | {item['width']}x{item['height']}"
        draw.text((x + 6, y + thumb_h + 4), label, fill=(240, 240, 245), font=font)

    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(sheet_path, quality=88)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--sheets-dir", type=Path, default=None)
    parser.add_argument("--categories", type=str, default="", help="Comma-separated subfolder names for sheets")
    parser.add_argument("--sample-ratio", type=float, default=0.5)
    parser.add_argument("--max-per-sheet", type=int, default=20)
    args = parser.parse_args()

    cats_filter = {c.strip() for c in args.categories.split(",") if c.strip()} if args.categories else None
    all_records: list[dict] = []

    for p in sorted(args.root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in VIDEO_EXTS:
            continue
        rel = p.relative_to(args.root)
        category = rel.parts[0] if len(rel.parts) > 1 else "root"
        if cats_filter is not None and category not in cats_filter:
            continue
        meta = probe_video(p)
        if not meta or meta["duration"] <= 0.1:
            continue
        meta["category"] = category
        meta["rel_path"] = str(rel)
        meta["id"] = p.stem
        meta["sample_ratio"] = args.sample_ratio
        all_records.append(meta)

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SCANNED {len(all_records)} clips -> {args.out_json}")

    if args.sheets_dir:
        tmp_dir = args.sheets_dir / "_tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        by_cat: dict[str, list[dict]] = {}
        for rec in all_records:
            by_cat.setdefault(rec["category"], []).append(rec)
        for cat, items in by_cat.items():
            for chunk_idx in range(0, len(items), args.max_per_sheet):
                chunk = items[chunk_idx : chunk_idx + args.max_per_sheet]
                part_no = chunk_idx // args.max_per_sheet + 1
                safe_cat = cat.replace(" ", "_").replace("\\", "_").replace("/", "_")
                sheet_name = f"{safe_cat}_p{part_no}.jpg"
                build_contact_sheet(chunk, args.sheets_dir / sheet_name, tmp_dir)
                print(f"SHEET {sheet_name} ({len(chunk)} clips)")
        try:
            tmp_dir.rmdir()
        except OSError:
            pass


if __name__ == "__main__":
    main()
