"""Generate warm Braun-inspired ClapSlide icon assets (.ico and .png)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def draw_clapslide_icon(size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Matte espresso hardware squircle with subtle warm border
    pad = int(size * 0.05)
    radius = int(size * 0.20)
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(24, 23, 21, 255),
        outline=(213, 205, 190, 255),
        width=max(2, int(size * 0.024)),
    )

    cx, cy = size / 2.0, size / 2.0

    # Minimal vermilion acoustic dial ring
    r_outer = size * 0.31
    stroke_w = max(2, int(size * 0.042))
    draw.ellipse(
        [cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer],
        outline=(209, 67, 37, 255),
        width=stroke_w,
    )

    # Crisp warm ivory play/advance triangle
    tri_r = size * 0.145
    p1 = (cx - tri_r * 0.45, cy - tri_r * 0.85)
    p2 = (cx - tri_r * 0.45, cy + tri_r * 0.85)
    p3 = (cx + tri_r * 1.02, cy)
    draw.polygon([p1, p2, p3], fill=(245, 241, 232, 255))

    return img


def generate_assets(assets_dir: Path) -> tuple[Path, Path]:
    assets_dir.mkdir(parents=True, exist_ok=True)
    png_path = assets_dir / "clapslide.png"
    ico_path = assets_dir / "clapslide.ico"

    master = draw_clapslide_icon(512)
    master.save(png_path, format="PNG")
    master.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return png_path, ico_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "assets"
    p, i = generate_assets(out)
    print(f"Generated {p} and {i}")
