# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Aryalleh (https://github.com/Aryalleh)
# Required Notice: keep this header in all copies. Noncommercial use only; see LICENSE and NOTICE. [id: 5b9b284c-3659-4689-9f8c-2cfd5542ca9c]
from PIL import Image, ImageCms
import numpy as np

# ---------- sRGB <-> Linear ----------
def srgb_to_linear(arr: np.ndarray) -> np.ndarray:
    a = 0.055
    return np.where(arr <= 0.04045, arr/12.92, ((arr + a)/(1 + a))**2.4)

def linear_to_srgb(arr: np.ndarray) -> np.ndarray:
    a = 0.055
    return np.where(arr <= 0.0031308, arr*12.92, (1 + a)*np.power(arr, 1/2.4) - a)

# ---------- Convert to sRGB (preserve alpha) ----------
def to_srgb_im(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    try:
        if "icc_profile" in im.info:
            srgb_p = ImageCms.createProfile("sRGB")
            im = ImageCms.profileToProfile(im, im.info["icc_profile"], srgb_p, outputMode="RGBA")
    except Exception:
        pass
    return im

def overlay_linear_composite(
    bg_path: str,
    fg_path: str,
    out_path: str,
    match_sizes_to_bg: bool = True,
    blend_strength: float = 1.0,
    add_anti_banding_noise: bool = True,
    noise_strength: float = 1/255.0,
    resize_filter = Image.LANCZOS,
) -> str:
    """Composite fg over bg in linear light, save to out_path, return out_path."""
    bg = to_srgb_im(Image.open(bg_path))
    fg = to_srgb_im(Image.open(fg_path))

    if match_sizes_to_bg:
        fg = fg.resize(bg.size, resize_filter)
    else:
        bg = bg.resize(fg.size, resize_filter)

    W, H = bg.size
    mask = np.full((H, W, 1), float(blend_strength), dtype=np.float32).clip(0.0, 1.0)

    bg_np = np.asarray(bg, dtype=np.float32) / 255.0
    fg_np = np.asarray(fg, dtype=np.float32) / 255.0

    bg_rgb, bg_a = bg_np[..., :3], bg_np[..., 3:4]
    fg_rgb, fg_a = fg_np[..., :3], fg_np[..., 3:4]
    eff_a = (fg_a * mask).clip(0.0, 1.0)

    bg_lin = srgb_to_linear(bg_rgb)
    fg_lin = srgb_to_linear(fg_rgb)
    out_lin = fg_lin * eff_a + bg_lin * (1.0 - eff_a)
    out_rgb = linear_to_srgb(out_lin).clip(0.0, 1.0)

    out_a = (bg_a + eff_a - bg_a*eff_a).clip(0.0, 1.0)

    if add_anti_banding_noise:
        noise = (np.random.rand(H, W, 3).astype(np.float32) - 0.5) * (2 * noise_strength)
        out_rgb = np.clip(out_rgb + noise, 0.0, 1.0)

    out = (np.concatenate([out_rgb, out_a], axis=-1) * 255.0 + 0.5).astype(np.uint8)
    Image.fromarray(out, mode="RGBA").save(out_path, optimize=True)
    return out_path

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Linear overlay of two images (fg over bg)")
    p.add_argument("--bg", required=True, help="Background image path (img1)")
    p.add_argument("--fg", required=True, help="Foreground/overlay image path (img2)")
    p.add_argument("--out", required=True, help="Output path")
    p.add_argument("--blend", type=float, default=1.0, help="Blend strength 0..1 (default 1)")
    p.add_argument("--no-resize", action="store_true", help="Do not resize fg to bg size")
    args = p.parse_args()
    overlay_linear_composite(
        args.bg, args.fg, args.out,
        match_sizes_to_bg=(not args.no_resize),
        blend_strength=args.blend
    )
    print("Saved:", args.out)
