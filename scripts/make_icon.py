"""Vẽ icon app (Pillow): lưới zone 2x2 kiểu bảng xanh/đỏ của app + dấu ✓ (đủ picker) và ghim picker.
Chạy: python scripts/make_icon.py  ->  assets/icon.ico (16..256) + assets/icon.png"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "assets"
N = 1024
NAVY, SKY = (28, 44, 91), (108, 171, 221)
GREEN, GREEN_D = (61, 190, 98), (27, 142, 62)
RED, RED_D = (239, 83, 80), (198, 40, 40)
PALE = (232, 241, 250)


def gradient(size, c1, c2):
    g = Image.new("RGB", (size, size))
    px = g.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * size - 2)
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return g


def build():
    S = 2                      # siêu lấy mẫu cho mép mịn
    W = N * S
    base = gradient(W // 4, NAVY, SKY).resize((W, W), Image.BICUBIC)
    mask = Image.new("L", (W, W), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, W - 1], radius=int(W * 0.22), fill=255)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    img.paste(base, (0, 0), mask)
    d = ImageDraw.Draw(img)

    pad, gap = int(W * 0.16), int(W * 0.045)
    cell = (W - 2 * pad - gap) // 2
    r = int(cell * 0.2)
    pos = [(pad, pad), (pad + cell + gap, pad), (pad, pad + cell + gap), (pad + cell + gap, pad + cell + gap)]
    cols = [GREEN, PALE, PALE, RED]
    for (x, y), c in zip(pos, cols):
        d.rounded_rectangle([x, y, x + cell, y + cell], radius=r, fill=c)

    w = int(cell * 0.11)       # ✓ trắng trên ô xanh
    x, y = pos[0]
    pts = [(x + cell * .24, y + cell * .53), (x + cell * .43, y + cell * .72), (x + cell * .77, y + cell * .31)]
    d.line(pts, fill="white", width=w, joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill="white")

    x, y = pos[1]              # ô sáng: ghim vị trí (zone) màu navy
    cx, cy, rr = x + cell * .5, y + cell * .42, cell * .2
    d.polygon([(cx - rr * .93, cy + rr * .36), (cx + rr * .93, cy + rr * .36), (cx, cy + rr * 2.0)], fill=NAVY)
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=NAVY)
    d.ellipse([cx - rr * .4, cy - rr * .4, cx + rr * .4, cy + rr * .4], fill=PALE)

    x, y = pos[2]              # ô sáng: người (picker) màu navy
    cx, cy = x + cell * .5, y + cell * .36
    d.ellipse([cx - cell * .15, cy - cell * .15, cx + cell * .15, cy + cell * .15], fill=NAVY)
    d.pieslice([cx - cell * .27, y + cell * .52, cx + cell * .27, y + cell * 1.1], 180, 360, fill=NAVY)

    x, y = pos[3]              # ô đỏ: vạch "dư người" trắng
    d.rounded_rectangle([x + cell * .24, y + cell * .43, x + cell * .76, y + cell * .57], radius=int(cell * .07), fill="white")
    return img.resize((N, N), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    big = build()
    big.save(OUT / "icon.png")
    big.save(OUT / "icon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    print("ok ->", OUT)
