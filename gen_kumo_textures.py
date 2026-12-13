"""Procedural painted textures for Kumo-Otoko (PIL + numpy). No external assets.

UV convention (matches build_kumo.py): cylindrical parts have u=0.5 at the
front centre, u=0/1 seam at the back, v=0 at bottom, v=1 at top.
Limb parts: v runs proximal->distal. Spider legs: v runs base->tip.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures_kumo")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(19710403)  # Kamen Rider ep.1 air date, as a seed


def save(img, name, q=84):
    img.convert("RGB").save(os.path.join(OUT, name), quality=q)
    print("wrote", name, img.size)


def noise(w, h, cells, lo=0.0, hi=1.0, seed=None):
    r = np.random.default_rng(seed) if seed is not None else rng
    small = r.random((cells, max(2, cells * w // h))).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return lo + (hi - lo) * (np.asarray(im, np.float32) / 255.0)


def mottle(w, h, base, dark, light, seed=1, blotch=14):
    """Mottled organic base: layered blotches + fine grain."""
    n1 = noise(w, h, blotch, seed=seed)
    n2 = noise(w, h, blotch * 4, seed=seed + 100)
    n3 = noise(w, h, 160, seed=seed + 200)
    t = np.clip(0.55 * n1 + 0.30 * n2 + 0.15 * n3, 0, 1)[..., None]
    base, dark, light = [np.array(c, np.float32) for c in (base, dark, light)]
    img = np.where(t < 0.5, dark + (base - dark) * (t * 2),
                   base + (light - base) * ((t - 0.5) * 2))
    return img


def fur_streaks(img, count, dark=(18, 10, 6), light=(120, 86, 52),
                length=(30, 130), alpha=0.5, seed=5, downward=True):
    """Paint many short near-vertical hair strokes over an RGB array."""
    h, w = img.shape[:2]
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    r = np.random.default_rng(seed)
    for _ in range(count):
        x = r.uniform(-10, w + 10)
        y = r.uniform(-20, h)
        ln = r.uniform(*length) * h / 512.0
        drift = r.uniform(-0.18, 0.18) * ln
        col = dark if r.random() < 0.62 else light
        a = int(255 * alpha * r.uniform(0.35, 1.0))
        y2 = y + ln if downward else y - ln
        d.line([(x, y), (x + drift, y2)], fill=(*col, a),
               width=max(1, int(r.uniform(1, 3) * w / 512)))
    overlay = overlay.filter(ImageFilter.GaussianBlur(0.6))
    base = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    base.alpha_composite(overlay)
    return np.asarray(base.convert("RGB"), np.float32)


def height_to_normal(height, strength=2.2):
    h = height.astype(np.float32) / 255.0
    gy, gx = np.gradient(h)
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8))


def fur_height(w, h, seed=7, streaks=2600):
    base = noise(w, h, 24, 90, 165, seed=seed)
    img = np.dstack([base] * 3)
    img = fur_streaks(img, streaks, dark=(40, 40, 40), light=(215, 215, 215),
                      length=(24, 90), alpha=0.8, seed=seed + 1)
    return img[..., 0]


def rough_map(w, h, value, variation=28, seed=3):
    r = value + (noise(w, h, 32, -variation, variation, seed=seed))
    return Image.fromarray(np.clip(r, 0, 255).astype(np.uint8)).convert("RGB")


def ellipse_mask(w, h, cx, cy, rx, ry, soft=40):
    yy, xx = np.mgrid[0:h, 0:w]
    d = ((xx - cx * w) / (rx * w)) ** 2 + ((yy - cy * h) / (ry * h)) ** 2
    m = np.clip(1.15 - d, 0, 1)
    im = Image.fromarray((m * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(soft * w / 1024))
    return np.asarray(im, np.float32)[..., None] / 255.0


# ---------------------------------------------------------------- torso fur
W = H = 1024
img = mottle(W, H, base=(56, 37, 23), dark=(22, 14, 9), light=(102, 72, 44),
             seed=11)
# paler, sparser chest/belly patch at front centre (u=0.5 -> x=W/2; v up)
patch = ellipse_mask(W, H, 0.5, 0.42, 0.16, 0.34)
img = img * (1 - patch * 0.75) + np.array([122, 90, 58], np.float32) * patch * 0.75
# darker back (u near 0/1)
yy, xx = np.mgrid[0:H, 0:W]
back = np.clip(1 - np.minimum(xx, W - xx) / (0.22 * W), 0, 1)[..., None]
img *= (1 - 0.38 * back)
# rusty-red shoulder/back markings (classic kaijin colour pop)
for cx in (0.16, 0.84):
    m = ellipse_mask(W, H, cx, 0.30, 0.10, 0.16)
    img = img * (1 - m * 0.55) + np.array([122, 44, 26], np.float32) * m * 0.55
img = fur_streaks(img, 9000, seed=21)
save(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), "fur_torso_base.jpg")
save(height_to_normal(fur_height(512, 512, seed=31)), "fur_torso_normal.jpg")
save(rough_map(256, 256, 228, seed=41), "fur_torso_rough.jpg")

# ---------------------------------------------------------------- limb fur
W = H = 512
img = mottle(W, H, base=(50, 33, 21), dark=(19, 12, 8), light=(94, 66, 40),
             seed=12)
# banding toward distal end (v=1 top of image? v=1 is image top row 0)
bands = (0.5 + 0.5 * np.sin(np.linspace(0, 9 * np.pi, H)))[:, None, None]
img *= (0.82 + 0.18 * bands)
img = fur_streaks(img, 5200, seed=22, length=(26, 100))
save(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), "fur_limb_base.jpg")
save(height_to_normal(fur_height(256, 256, seed=32, streaks=1600)),
     "fur_limb_normal.jpg")
save(rough_map(128, 128, 232, seed=42), "fur_limb_rough.jpg")

# ---------------------------------------------------------------- head
W = H = 1024
img = mottle(W, H, base=(44, 30, 20), dark=(16, 11, 7), light=(84, 60, 38),
             seed=13)
# pale face plate around front centre (eyes/mandibles are geometry on top)
face = ellipse_mask(W, H, 0.5, 0.46, 0.17, 0.30)
img = img * (1 - face * 0.7) + np.array([104, 78, 50], np.float32) * face * 0.7
# dark crown cap
crown = np.clip((0.30 * H - yy) / (0.22 * H), 0, 1)[..., None]
img *= (1 - 0.45 * crown)
# rust brow band
brow = ellipse_mask(W, H, 0.5, 0.30, 0.20, 0.07)
img = img * (1 - brow * 0.5) + np.array([116, 42, 24], np.float32) * brow * 0.5
img = fur_streaks(img, 7000, seed=23, length=(20, 80))
save(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), "head_base.jpg")
save(height_to_normal(fur_height(512, 512, seed=33)), "head_normal.jpg")
save(rough_map(256, 256, 205, seed=43), "head_rough.jpg")

# ---------------------------------------------------------------- spider legs
W, H = 256, 512
img = mottle(W, H, base=(38, 26, 17), dark=(14, 9, 6), light=(72, 50, 32),
             seed=14)
# strong tan/dark banding along length (v: base at bottom of image)
bands = (0.5 + 0.5 * np.sin(np.linspace(0, 7 * np.pi, H) + 0.6))[:, None, None]
tan = np.array([104, 76, 46], np.float32)
img = img * (1 - bands * 0.38) + tan * bands * 0.38
img = fur_streaks(img, 1800, seed=24, length=(18, 60), alpha=0.4)
save(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), "spider_base.jpg")
save(height_to_normal(fur_height(128, 256, seed=34, streaks=700), 1.8),
     "spider_normal.jpg")
save(rough_map(128, 128, 190, seed=44), "spider_rough.jpg")

# ---------------------------------------------------------------- torn cloth vest
W = H = 512
img = mottle(W, H, base=(50, 48, 34), dark=(24, 23, 16), light=(84, 80, 56),
             seed=15, blotch=10)
im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(im, "RGBA")
r = np.random.default_rng(55)
for _ in range(46):  # stains / scorch
    x, y, rad = r.uniform(0, W), r.uniform(0, H), r.uniform(8, 52)
    d.ellipse([x - rad, y - rad * 0.6, x + rad, y + rad * 0.6],
              fill=(24, 20, 14, int(r.uniform(40, 120))))
for i in range(0, W, 7):  # weave
    d.line([(i, 0), (i, H)], fill=(0, 0, 0, 26), width=1)
for i in range(0, H, 7):
    d.line([(0, i), (W, i)], fill=(255, 255, 255, 14), width=1)
# dark jagged tear streaks
for _ in range(26):
    x, y = r.uniform(0, W), r.uniform(0, H * 0.8)
    pts = [(x + r.uniform(-6, 6), y + k * r.uniform(10, 26)) for k in range(4)]
    d.line(pts, fill=(16, 13, 9, 200), width=int(r.uniform(2, 5)))
save(im, "cloth_base.jpg")
save(height_to_normal(noise(256, 256, 90, 70, 185, seed=35), 1.6),
     "cloth_normal.jpg")
save(rough_map(128, 128, 242, seed=45), "cloth_rough.jpg")

# ---------------------------------------------------------------- belt
W, H = 1024, 256
img = mottle(W, H, base=(38, 30, 24), dark=(14, 11, 9), light=(70, 56, 42),
             seed=16, blotch=8)
im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(im, "RGBA")
# stitched edges
for y in (18, H - 18):
    for x in range(8, W, 26):
        d.line([(x, y), (x + 14, y)], fill=(196, 164, 104, 220), width=3)
# gold buckle plate at front centre (u=0.5) with abstract winged emblem
cx, cy = W // 2, H // 2
d.rounded_rectangle([cx - 118, cy - 88, cx + 118, cy + 88], 18,
                    fill=(146, 108, 44), outline=(72, 50, 18), width=6)
d.rounded_rectangle([cx - 100, cy - 70, cx + 100, cy + 70], 12,
                    fill=(176, 134, 58), outline=(96, 68, 26), width=3)
# stylised wings (suggested eagle, not a copied logo): layered feather arcs
for s in (-1, 1):
    for i in range(4):
        y0 = cy - 46 + i * 24
        x_tip = cx + s * (92 - i * 10)
        d.polygon([(cx + s * 14, y0), (x_tip, y0 - 16), (x_tip - s * 8, y0 + 8),
                   (cx + s * 14, y0 + 14)], fill=(84, 58, 22))
d.ellipse([cx - 30, cy - 52, cx + 30, cy + 52], fill=(196, 152, 72),
          outline=(84, 58, 22), width=4)
d.polygon([(cx, cy - 66), (cx - 13, cy - 38), (cx + 13, cy - 38)],
          fill=(84, 58, 22))  # crest diamond
d.ellipse([cx - 9, cy - 22, cx + 9, cy - 4], fill=(140, 32, 24))  # red gem eye
for dx in (-86, 86):  # rivets
    for dy in (-58, 58):
        d.ellipse([cx + dx - 7, cy + dy - 7, cx + dx + 7, cy + dy + 7],
                  fill=(92, 64, 28), outline=(52, 36, 14), width=2)
save(im, "belt_base.jpg")
save(height_to_normal(noise(512, 128, 60, 100, 160, seed=36), 1.4),
     "belt_normal.jpg")
save(rough_map(256, 64, 150, seed=46), "belt_rough.jpg")

# ---------------------------------------------------------------- claw / fang
W = H = 256
grad = np.linspace(1.0, 0.45, H)[:, None, None]  # darker toward tip (v=1 top)
img = np.ones((H, W, 3), np.float32) * np.array([168, 148, 112], np.float32)
img *= grad
img *= (0.85 + 0.3 * noise(W, H, 40, seed=17))[..., None]
im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(im, "RGBA")
for _ in range(60):  # lengthwise scratches
    x = rng.uniform(0, W)
    d.line([(x, rng.uniform(0, H)), (x + rng.uniform(-4, 4), rng.uniform(0, H))],
           fill=(70, 56, 38, 90), width=1)
save(im, "claw_base.jpg")
save(height_to_normal(noise(128, 128, 50, 90, 170, seed=37), 1.5),
     "claw_normal.jpg")
save(rough_map(128, 128, 96, seed=47), "claw_rough.jpg")

# ---------------------------------------------------------------- eyes
W = H = 256
yy, xx = np.mgrid[0:H, 0:W]
dist = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
img = np.zeros((H, W, 3), np.float32)
amber = np.array([255, 150, 30], np.float32)
deep = np.array([90, 18, 6], np.float32)
t = np.clip(dist, 0, 1)[..., None]
img = amber * (1 - t) + deep * t
img *= (0.8 + 0.35 * noise(W, H, 60, seed=18))[..., None]  # facet sparkle
im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(im, "RGBA")
d.ellipse([W * 0.36, H * 0.20, W * 0.52, H * 0.36], fill=(255, 240, 210, 210))
save(im, "eye_base.jpg")
save(height_to_normal(noise(128, 128, 80, 80, 180, seed=38), 1.2),
     "eye_normal.jpg")
save(rough_map(128, 128, 26, variation=10, seed=48), "eye_rough.jpg")

# ---------------------------------------------------------------- dark trim
W = H = 256
img = mottle(W, H, base=(30, 22, 16), dark=(12, 9, 7), light=(56, 42, 30),
             seed=19)
img = fur_streaks(img, 900, seed=25, length=(16, 56), alpha=0.45)
save(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), "dark_base.jpg")
save(height_to_normal(fur_height(128, 128, seed=39, streaks=500), 1.6),
     "dark_normal.jpg")
save(rough_map(128, 128, 215, seed=49), "dark_rough.jpg")

print("DONE textures")
