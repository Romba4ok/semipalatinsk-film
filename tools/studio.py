"""Studio backdrop and desk for the presenter cutouts (Roman's clips): teal wall, warm light, blurred Kazakhstan relief, walnut desk.
Usage: python tools/studio.py  -> _dl/cut/studio_bg.png, _dl/cut/studio_desk_<y>.png"""
import numpy as np, sys
from PIL import Image, ImageFilter
W, H = 1920, 1080
y, x = np.mgrid[0:H, 0:W].astype(np.float32)
rng = np.random.default_rng(5)
def ss(a, b, v): t = np.clip((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# wall: deep teal #173C40, darker to the top and the edges
base = np.array([23, 60, 64], np.float32)
k = 0.55 + 0.55 * ss(0, 700, y) - 0.25 * ss(700, 1080, y)
img = base[None, None, :] * k[..., None]
# blurred relief of Kazakhstan, cool-tinted, very faint (ties the set to the film)
m = Image.open("assets/img/dark_kaz.jpg").convert("L").resize((2300, 1290)).crop((190, 120, 2110, 1200)).filter(ImageFilter.GaussianBlur(10))
mv = np.asarray(m, np.float32) / 255
img += (mv[..., None] * np.array([30, 70, 70])) * 0.55
# warm key light behind the shoulder, soft
g = np.exp(-(((x - 1240) / 560) ** 2 + ((y - 380) / 420) ** 2))
img += g[..., None] * np.array([221, 160, 90]) * 0.32
# vignette + fine grain
v = np.exp(-(((x - 960) / 1250) ** 2 + ((y - 520) / 820) ** 2))
img *= (0.45 + 0.55 * v)[..., None]
img += rng.normal(0, 2.0, img.shape)
Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save("_dl/cut/studio_bg.png")
# desk in front (RGBA): top surface lit by the lamp, front face in shade
for top in map(int, sys.argv[1:] or ["790"]):
    a = np.zeros((H, W, 4), np.float32)
    grain = np.asarray(Image.fromarray((rng.random((60, W)) * 255).astype(np.uint8)).resize((W, H)), np.float32) / 255
    surf = (y >= top) & (y < top + 46); face = y >= top + 46
    wood = np.array([96, 58, 34], np.float32)
    lit = 0.75 + 0.35 * np.exp(-(((x - 1150) / 700) ** 2)) + 0.12 * (grain - 0.5)
    a[surf, :3] = (wood * 1.15)[None] * lit[surf][:, None]
    a[face, :3] = (wood * 0.55)[None] * (0.8 + 0.2 * grain[face])[:, None]
    a[(y >= top) & (y < top + 2), :3] = [236, 196, 150]  # lit front edge of the top
    a[(y >= top + 44) & (y < top + 47), :3] = [34, 20, 12]
    a[y >= top, 3] = 255
    sh = (y >= top - 26) & (y < top)  # soft contact shadow of the desk on the body above it
    a[sh, :3] = 0; a[sh, 3] = 90 * ss(top - 26, top, y[sh])
    Image.fromarray(a.astype(np.uint8), "RGBA").save(f"_dl/cut/studio_desk_{top}.png")
print("ok")
