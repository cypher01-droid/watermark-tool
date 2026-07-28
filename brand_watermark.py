#!/usr/bin/env python3
"""
Interactive Watermark Tool – Larger visible watermarks by default.
Creates a clear watermark (dark background + white text) and applies it diagonally.
"""

import shutil
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


# ---------- Create watermark – always visible ----------
def create_watermark(title: str, url: str, profile_dir: Path, opacity: float = 0.9):
    """Generates a watermark with dark background and white text."""
    W, H = 1200, 300
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Font handling with fallback
    title_font = None
    url_font = None
    font_paths = [
        "arialbd.ttf", "DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "C:\\Windows\\Fonts\\calibrib.ttf",
        "arial.ttf",
    ]
    for fp in font_paths:
        try:
            title_font = ImageFont.truetype(fp, 70)
            url_font = ImageFont.truetype(fp, 40)
            break
        except:
            continue
    if title_font is None:
        print("⚠ Using default small font (will still be visible).")
        title_font = ImageFont.load_default()
        url_font = ImageFont.load_default()

    # Text sizes
    try:
        title_bbox = draw.textbbox((0, 0), title, font=title_font)
        title_w = title_bbox[2] - title_bbox[0]
        title_h = title_bbox[3] - title_bbox[1]
        url_bbox = draw.textbbox((0, 0), url, font=url_font)
        url_w = url_bbox[2] - url_bbox[0]
        url_h = url_bbox[3] - url_bbox[1]
    except AttributeError:
        title_w, title_h = draw.textsize(title, font=title_font)
        url_w, url_h = draw.textsize(url, font=url_font)

    content_w = max(title_w, url_w)
    content_h = title_h + url_h + 30

    # Black background rectangle
    padding = 40
    rect_x = padding
    rect_y = padding
    rect_w = content_w + 2 * padding
    rect_h = content_h + 2 * padding
    bg_color = (0, 0, 0, int(255 * 0.55))
    draw.rectangle([rect_x, rect_y, rect_x + rect_w, rect_y + rect_h], fill=bg_color)

    # White text
    white = (255, 255, 255, int(255 * opacity))
    title_x = rect_x + (rect_w - title_w) // 2
    title_y = rect_y + 30
    draw.text((title_x, title_y), title, fill=white, font=title_font)

    url_x = rect_x + (rect_w - url_w) // 2
    url_y = title_y + title_h + 15
    draw.text((url_x, url_y), url, fill=white, font=url_font)

    # Crop to content
    crop_box = (max(rect_x - 5, 0), max(rect_y - 5, 0), rect_x + rect_w + 5, rect_y + rect_h + 5)
    img = img.crop(crop_box)

    watermark_path = profile_dir / "watermark.png"
    img.save(watermark_path, "PNG")
    print(f"✅ Watermark generated: size={img.size}, '{title} / {url}'")


# ---------- Apply watermark (larger defaults) ----------
def apply_watermark(image_path: Path, profile_dir: Path, output_dir: Path,
                    position: str = "diagonal", scale: float = 0.3,   # <-- LARGER
                    opacity: float = 0.7, angle: float = 30,
                    min_repeats: int = 5):                            # <-- FEWER REPEATS
    """Applies watermark from profile_dir to image."""
    watermark_path = profile_dir / "watermark.png"
    if not watermark_path.exists():
        raise FileNotFoundError(f"Watermark not found in {profile_dir}")

    base = Image.open(image_path).convert("RGBA")
    wm = Image.open(watermark_path).convert("RGBA")

    # Opacity override
    if opacity is not None:
        alpha = wm.split()[-1]
        alpha = alpha.point(lambda p: int(p * opacity))
        wm.putalpha(alpha)

    # Resize watermark relative to image width
    wm_width = int(base.width * scale)
    wm_height = int(wm.height * (wm_width / wm.width))
    wm = wm.resize((wm_width, wm_height), Image.LANCZOS)

    if position == "diagonal":
        wm_rotated = wm.rotate(angle, expand=True, resample=Image.BICUBIC)

        # Guarantee minimum repeats (will shrink only if necessary)
        max_dim = max(base.width, base.height)
        margin = 20
        step = wm_rotated.width + margin
        repeats = int(max_dim / step)
        if repeats < min_repeats:
            # shrink to fit at least min_repeats
            desired_step = max_dim / min_repeats
            new_wm_width = desired_step - margin
            scale_factor = new_wm_width / wm_rotated.width
            wm_rotated = wm_rotated.resize(
                (int(wm_rotated.width * scale_factor), int(wm_rotated.height * scale_factor)),
                Image.LANCZOS)
            step = desired_step

        wm_canvas = Image.new("RGBA", base.size)
        step_x = step
        step_y = step * (wm_rotated.height / wm_rotated.width) if wm_rotated.width != 0 else step

        x_start = -wm_rotated.width
        y_start = -wm_rotated.height
        for x in range(int(x_start), base.width + wm_rotated.width, int(step_x)):
            for y in range(int(y_start), base.height + wm_rotated.height, int(step_y)):
                wm_canvas.paste(wm_rotated, (x, y), wm_rotated)

        base = Image.alpha_composite(base, wm_canvas)

    elif position == "tile":
        wm_layer = Image.new("RGBA", base.size)
        for x in range(0, base.width, wm_width):
            for y in range(0, base.height, wm_height):
                wm_layer.paste(wm, (x, y), wm)
        base = Image.alpha_composite(base, wm_layer)
    else:
        margin = 20
        pos_map = {
            "bottom-right": (base.width - wm_width - margin, base.height - wm_height - margin),
            "bottom-left": (margin, base.height - wm_height - margin),
            "top-right": (base.width - wm_width - margin, margin),
            "top-left": (margin, margin),
            "center": ((base.width - wm_width)//2, (base.height - wm_height)//2),
        }
        pos = pos_map.get(position, (base.width - wm_width - margin, base.height - wm_height - margin))
        base.paste(wm, pos, wm)

    if base.mode == "RGBA":
        base = base.convert("RGB")
    out_path = output_dir / image_path.name
    base.save(out_path)
    print(f"🖼  Watermarked: {out_path}")


# ---------- List existing profiles ----------
def list_profiles(base_dir: Path):
    if not base_dir.exists():
        return []
    return [d.name for d in base_dir.iterdir() if d.is_dir() and (d / "watermark.png").exists()]


# ---------- Main ----------
def main():
    print("=" * 60)
    print("   INTERACTIVE WATERMARK TOOL – LARGE & VISIBLE")
    print("=" * 60)

    profiles_dir = Path("profiles")
    existing = list_profiles(profiles_dir)

    # Choose or create profile
    profile_dir = None
    if existing:
        print("\nExisting profiles:")
        for i, name in enumerate(existing, 1):
            print(f"  {i}. {name}")
        print(f"  {len(existing)+1}. Create new")
        choice = input(f"Choose [1-{len(existing)+1}]: ").strip()
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(existing):
                profile_dir = profiles_dir / existing[idx]
                print(f"✅ Using {profile_dir.name}")
            elif idx == len(existing):
                profile_dir = None
        except:
            profile_dir = None

    if profile_dir is None:
        print("\n--- New profile ---")
        title = input("Site title: ").strip()
        url = input("Site URL: ").strip()
        if not title or not url:
            print("Both title and URL required.")
            return
        domain = re.sub(r'^https?://', '', url).split('/')[0]
        safe_name = re.sub(r'[^\w\-_]', '_', domain)
        profile_dir = profiles_dir / safe_name
        if profile_dir.exists():
            ow = input(f"'{safe_name}' exists. Overwrite? (y/n): ").lower()
            if ow == "y":
                shutil.rmtree(profile_dir)
        profile_dir.mkdir(parents=True, exist_ok=True)
        create_watermark(title, url, profile_dir)

    # Image input
    print("\n--- Apply watermark ---")
    input_path = input("Image or folder path: ").strip()
    output_dir = input("Output folder [watermarked]: ").strip() or "watermarked"
    position = input("Position [diagonal]: ").strip().lower() or "diagonal"

    # Use the larger defaults here
    scale = 0.3
    opacity = 0.7
    angle = 30
    min_repeats = 5

    if position == "diagonal":
        ang = input(f"Angle [{angle}]: ").strip()
        angle = float(ang) if ang else angle
        rep = input(f"Minimum repeats [{min_repeats}]: ").strip()
        min_repeats = int(rep) if rep else min_repeats
        sc = input(f"Scale (0.3 = 30% width) [{scale}]: ").strip()
        scale = float(sc) if sc else scale
        op = input(f"Opacity (0-1) [{opacity}]: ").strip()
        opacity = float(op) if op else opacity
    else:
        sc = input(f"Scale (0.3 = 30% width) [{scale}]: ").strip()
        scale = float(sc) if sc else scale
        op = input(f"Opacity (0-1) [{opacity}]: ").strip()
        opacity = float(op) if op else opacity

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    input_path = Path(input_path)
    if input_path.is_dir():
        for f in input_path.glob("*"):
            if f.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp", ".bmp"]:
                apply_watermark(f, profile_dir, output_dir,
                                position=position, scale=scale, opacity=opacity,
                                angle=angle, min_repeats=min_repeats)
    elif input_path.is_file():
        apply_watermark(input_path, profile_dir, output_dir,
                        position=position, scale=scale, opacity=opacity,
                        angle=angle, min_repeats=min_repeats)
    else:
        print("❌ Input path not found.")
        return

    print("\n✅ Done! Check:", output_dir.resolve())
    print("Tip: If still too small, increase 'scale' (e.g., 0.5 = half the image width).")


if __name__ == "__main__":
    main()