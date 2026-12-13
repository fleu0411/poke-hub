"""Draws the PokeHub emblem (run once; outputs are committed): pokehub/assets/pokehub.png/.ico and docs/favicon.png."""
import os
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def emblem(size=512):
    s = size; im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.22), fill=(19, 24, 36, 255))
    d.rounded_rectangle((int(s * .02), int(s * .02), s - 1 - int(s * .02), s - 1 - int(s * .02)), radius=int(s * 0.2), outline=(38, 46, 66, 255), width=max(1, s // 64))
    m = int(s * 0.16); box = (m, m, s - m, s - m); w = max(2, int(s * 0.075))
    d.pieslice(box, 180, 360, fill=(230, 57, 70, 255)); d.pieslice(box, 0, 180, fill=(243, 246, 252, 255))
    inner = int(s * 0.16) + w * 2; d.ellipse((inner, inner, s - inner, s - inner), fill=(19, 24, 36, 255))
    d.rectangle((m, s // 2 - w // 2, s - m, s // 2 + w // 2), fill=(19, 24, 36, 255))
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0)); g = ImageDraw.Draw(glow); r = int(s * 0.16)
    g.ellipse((s // 2 - r, s // 2 - r, s // 2 + r, s // 2 + r), fill=(20, 184, 166, 150)); glow = glow.filter(ImageFilter.GaussianBlur(s // 24))
    im = Image.alpha_composite(im, glow); d = ImageDraw.Draw(im); r = int(s * 0.1)
    d.ellipse((s // 2 - r - w // 2, s // 2 - r - w // 2, s // 2 + r + w // 2, s // 2 + r + w // 2), fill=(19, 24, 36, 255))
    d.ellipse((s // 2 - r, s // 2 - r, s // 2 + r, s // 2 + r), fill=(20, 184, 166, 255))
    d.ellipse((s // 2 - r // 2, s // 2 - r // 2, s // 2 - r // 6, s // 2 - r // 6), fill=(180, 255, 245, 200))
    return im


if __name__ == "__main__":
    big = emblem(1024).resize((256, 256), Image.LANCZOS)
    os.makedirs(os.path.join(ROOT, "pokehub", "assets"), exist_ok=True)
    big.save(os.path.join(ROOT, "pokehub", "assets", "pokehub.png"))
    big.save(os.path.join(ROOT, "pokehub", "assets", "pokehub.ico"), sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    big.resize((64, 64), Image.LANCZOS).save(os.path.join(ROOT, "docs", "favicon.png"))
