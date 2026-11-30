"""Restyle the satellite layers after the user's dark template: near-black sea, warm grey land, orange city lights.
Lights come from Natural Earth populated places (real positions). Usage: python restyle.py <film dir> <out dir>"""
import json, math, sys
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
film, out = sys.argv[1], sys.argv[2]
KX, KY = 40 * math.cos(math.pi / 4), 40
P = lambda lon, lat: ((lon + 130) * KX, (75 - lat) * KY)
places = [(f["properties"]["longitude"], f["properties"]["latitude"], max(f["properties"]["pop_max"] or 0, 2000))
          for f in json.load(open(f"{film}/_dl/geo/places.geojson", encoding="utf-8"))["features"]]
rng = np.random.default_rng(7)
# urban sprawl: scatter small lights around big cities (seeded, so the map is stable)
extra = []
for lon, lat, pop in places:
    if pop > 400_000:
        n = int(min(60, pop / 120_000)); spread = 0.08 + 0.05 * math.log10(pop / 4e5 + 1) * 3
        for _ in range(n):
            extra.append((lon + rng.normal(0, spread) / math.cos(math.radians(lat)), lat + rng.normal(0, spread), pop / 400))
lights = places + extra

def style(src, dst, wx0, wy0, ww, wh, width=None):
    im = Image.open(src).convert("RGB")
    if width and im.width > width: im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255
    H, W = a.shape[:2]; s = W / ww  # layer px per world px
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    water = np.clip((b - r) * 5 + 0.15, 0, 1)
    land_l = np.power(lum, 1.4) * 0.80
    land = np.stack([land_l * 1.0, land_l * 0.93, land_l * 0.88], -1)
    sea = np.stack([0.045 + lum * 0.10, 0.052 + lum * 0.11, 0.064 + lum * 0.13], -1)
    o = land * (1 - water[..., None]) + sea * water[..., None]
    # lights: additive gaussian stamps
    L = np.zeros((H, W), np.float32)
    for lon, lat, pop in lights:
        x, y = P(lon, lat); x = (x - wx0) * s; y = (y - wy0) * s
        if not (-40 < x < W + 40 and -40 < y < H + 40): continue
        k = max(0.0, math.log10(pop / 1e4))
        for sig_w, amp in ((0.5 + 0.35 * k, 0.55 + 0.3 * k), (1.8 + 1.2 * k, 0.10 + 0.06 * k)):
            sg = max(0.7, sig_w * s); R = int(3 * sg) + 1
            x0, x1, y0, y1 = max(0, int(x) - R), min(W, int(x) + R + 1), max(0, int(y) - R), min(H, int(y) + R + 1)
            if x0 >= x1 or y0 >= y1: continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            L[y0:y1, x0:x1] += amp * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sg * sg))
    L = 1 - np.exp(-L)  # soft clip
    glow = np.stack([L * 1.0, L * 0.50, L * 0.16], -1) + np.stack([L, L, L], -1) ** 3 * np.array([0.0, 0.32, 0.4])
    o = np.clip(o + glow, 0, 1)
    Image.fromarray((o * 255).astype(np.uint8)).save(f"{out}/{dst}", quality=82, optimize=True, progressive=True)
    print(dst, W, H, "scale", round(s, 2))

style(f"{film}/assets/img/sat_base.jpg", "dark_base.jpg", -848.5, -280, 9475, 3880)
style(f"{film}/assets/img/sat_kaz.jpg", "dark_kaz.jpg", 4921.5, 720, 1357.6, 760)
style(f"{film}/assets/img/sat_site.jpg", "dark_site.jpg", 5832.2, 944, 147, 104)
