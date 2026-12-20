"""Cut out overhead dish photo from uniform solid background into a crisp 512x512 transparent PNG."""

import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def cutout_dish(src: Path, dst: Path, size: int = 512, tol_hard: float = 28.0, tol_soft: float = 52.0) -> None:
    img = Image.open(src).convert("RGB")
    arr = np.asarray(img, dtype=np.float32)
    h, w, _ = arr.shape

    # Estimate uniform background color from the 4 corner 12x12 patches
    corners = np.concatenate([
        arr[:12, :12].reshape(-1, 3),
        arr[:12, -12:].reshape(-1, 3),
        arr[-12:, :12].reshape(-1, 3),
        arr[-12:, -12:].reshape(-1, 3),
    ], axis=0)
    bg = np.median(corners, axis=0)

    # Euclidean RGB distance from background color
    dist = np.linalg.norm(arr - bg[None, None, :], axis=2)

    # Flood-fill from all 4 image edges through pixels within tol_soft
    bg_candidate = dist <= tol_soft
    visited = np.zeros((h, w), dtype=bool)
    q = deque()

    for x in range(w):
        if bg_candidate[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if bg_candidate[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg_candidate[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if bg_candidate[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        y, x = q.popleft()
        if y > 0 and not visited[y - 1, x] and bg_candidate[y - 1, x]:
            visited[y - 1, x] = True
            q.append((y - 1, x))
        if y + 1 < h and not visited[y + 1, x] and bg_candidate[y + 1, x]:
            visited[y + 1, x] = True
            q.append((y + 1, x))
        if x > 0 and not visited[y, x - 1] and bg_candidate[y, x - 1]:
            visited[y, x - 1] = True
            q.append((y, x - 1))
        if x + 1 < w and not visited[y, x + 1] and bg_candidate[y, x + 1]:
            visited[y, x + 1] = True
            q.append((y, x + 1))

    # Build alpha channel: interior is 255, outer flood-filled region ramps smoothly from 0 (<=tol_hard) to 255 (tol_soft)
    alpha = np.full((h, w), 255.0, dtype=np.float32)
    outer_dist = dist[visited]
    outer_alpha = np.clip((outer_dist - tol_hard) / max(tol_soft - tol_hard, 1.0), 0.0, 1.0) * 255.0
    alpha[visited] = outer_alpha

    # Slight feathering to eliminate any 1px stair-stepping
    alpha_img = Image.fromarray(alpha.astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.6))
    alpha_arr = np.asarray(alpha_img, dtype=np.float32)
    alpha_arr[alpha < 8] = 0.0

    # Decontaminate semi-transparent edge pixels slightly away from bg color
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(arr, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(alpha_arr, 0, 255).astype(np.uint8)

    out = Image.fromarray(rgba, mode="RGBA")

    # Tight crop to visible food content, preserving natural aspect ratio with 3% padding
    bbox = out.getbbox()
    if bbox:
        cropped = out.crop(bbox)
        cw, ch = cropped.size
        pad = int(max(cw, ch) * 0.03)
        canvas = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
        canvas.paste(cropped, (pad, pad), cropped)
        out = canvas

    out.thumbnail((size, size), Image.Resampling.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst, format="PNG", optimize=True)
    print(f"Saved {dst.name} ({dst.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python cutout_dish.py <src> <dst> [tol_hard] [tol_soft]")
        sys.exit(1)
    th = float(sys.argv[3]) if len(sys.argv) > 3 else 28.0
    ts = float(sys.argv[4]) if len(sys.argv) > 4 else 52.0
    cutout_dish(Path(sys.argv[1]), Path(sys.argv[2]), tol_hard=th, tol_soft=ts)
