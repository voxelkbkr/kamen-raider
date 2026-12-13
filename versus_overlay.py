"""Episode-card overlay for teaser_versus.png (PIL, system python3)."""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(OUT, "teaser_versus_raw.png")
DST = os.path.join(OUT, "teaser_versus.png")
SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def font(path, size):
    return ImageFont.truetype(path, size)


im = Image.open(SRC).convert("RGB")
W, H = im.size
# slight vignette + PS1-ish crunch
small = im.resize((W // 2, H // 2), Image.BILINEAR).resize((W, H), Image.NEAREST)
im = Image.blend(im, small, 0.35)
vig = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(vig)
d.ellipse([-W * 0.25, -H * 0.35, W * 1.25, H * 1.35], fill=255)
vig = vig.filter(ImageFilter.GaussianBlur(120))
black = Image.new("RGB", (W, H), (2, 2, 6))
im = Image.composite(im, black, vig.point(lambda v: int(90 + v * 0.65)))

d = ImageDraw.Draw(im, "RGBA")
# top episode banner
d.rectangle([0, 34, W, 158], fill=(8, 6, 10, 205))
d.rectangle([0, 34, W, 42], fill=(178, 30, 24, 255))
d.rectangle([0, 150, W, 158], fill=(178, 30, 24, 255))
title = "第1戦"
f = font(SERIF, 92)
tw = d.textlength(title, font=f)
d.text(((W - tw) / 2 + 4, 46), title, font=f, fill=(0, 0, 0, 255))
d.text(((W - tw) / 2, 42), title, font=f, fill=(245, 238, 220, 255))
sub = "怪人 蜘蛛男あらわる"
f2 = font(SANS, 34)
tw = d.textlength(sub, font=f2)
# (subtitle sits under the main title inside the banner's lower edge)
# bottom versus strip
d.rectangle([0, H - 178, W, H - 30], fill=(8, 6, 10, 215))
d.rectangle([0, H - 178, W, H - 170], fill=(200, 160, 60, 255))
d.rectangle([0, H - 38, W, H - 30], fill=(200, 160, 60, 255))
left, vs, right = "仮面ライダー1号", "vs", "蜘蛛男"
fl = font(SERIF, 84)
fv = font(SERIF, 72)
wl, wv, wr = (d.textlength(t, font=ff) for t, ff in
              ((left, fl), (vs, fv), (right, fl)))
gap = 46
total = wl + wv + wr + 2 * gap
x = (W - total) / 2
y = H - 166
d.text((x + 3, y + 3), left, font=fl, fill=(0, 0, 0, 255))
d.text((x, y), left, font=fl, fill=(120, 230, 215, 255))
x += wl + gap
d.text((x, y + 14), vs, font=fv, fill=(220, 44, 34, 255))
x += wv + gap
d.text((x + 3, y + 3), right, font=fl, fill=(0, 0, 0, 255))
d.text((x, y), right, font=fl, fill=(245, 190, 110, 255))

im.save(DST)
print("wrote", DST, im.size)
