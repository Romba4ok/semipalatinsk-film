"""Build satellite basemap layers in the film's projection (plate carree, x squeezed by cos 45 deg).
Source: Esri World Imagery tiles (credit on screen). Run once: python tools/basemap.py
Writes assets/img/sat_<name>.jpg; positions/sizes are printed for world.template.html."""
import io, math, os, sys, time, urllib.request
import numpy as np
from PIL import Image, ImageEnhance

LON0, LAT0, KX, KY = -130, 75, 40 * math.cos(math.pi / 4), 40
URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
CACHE = "_dl/tiles"
os.makedirs(CACHE, exist_ok=True)

def tile(z, x, y):
    f = f"{CACHE}/{z}_{x}_{y}.jpg"
    if not os.path.exists(f):
        for i in range(4):
            try:
                data = urllib.request.urlopen(urllib.request.Request(URL.format(z=z, x=x, y=y), headers={"User-Agent": "student-film-basemap/1.0"}), timeout=30).read()
                open(f, "wb").write(data); time.sleep(0.05); break
            except Exception as e:
                print("retry", z, x, y, e); time.sleep(2 * (i + 1))
        else:
            return Image.new("RGB", (256, 256), (20, 24, 22))
    return Image.open(f).convert("RGB")

def merc_y(lat, z):  # global pixel y in web mercator at zoom z
    s = math.sin(math.radians(lat))
    return (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * 256 * 2 ** z

def layer(name, lon_a, lon_b, lat_a, lat_b, scale, z):
    """lon_a..lon_b, lat_a (south)..lat_b (north); scale = output px per world px."""
    W = int((lon_b - lon_a) * KX * scale); H = int((lat_b - lat_a) * KY * scale)
    n = 2 ** z
    x0 = int((lon_a + 180) / 360 * n); x1 = int((lon_b + 180) / 360 * n)
    y0 = int(merc_y(lat_b, z) // 256); y1 = int(merc_y(lat_a, z) // 256)
    mosaic = Image.new("RGB", ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
    total = (x1 - x0 + 1) * (y1 - y0 + 1); k = 0
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            mosaic.paste(tile(z, tx % n, ty), ((tx - x0) * 256, (ty - y0) * 256)); k += 1
        print(f"  {name}: {k}/{total} tiles", flush=True)
    M = np.asarray(mosaic)
    # reproject: output column -> lon (linear), output row -> lat (linear) -> mercator row
    lons = lon_a + (np.arange(W) + 0.5) / W * (lon_b - lon_a)
    lats = lat_b - (np.arange(H) + 0.5) / H * (lat_b - lat_a)
    sx = ((lons + 180) / 360 * n * 256 - x0 * 256).clip(0, M.shape[1] - 1).astype(np.int32)
    sy = (np.array([merc_y(l, z) for l in lats]) - y0 * 256).clip(0, M.shape[0] - 1).astype(np.int32)
    out = Image.fromarray(M[sy[:, None], sx[None, :]])
    # documentary grade: muted, darker, slightly warm
    out = ImageEnhance.Color(out).enhance(0.55)
    out = ImageEnhance.Brightness(out).enhance(0.72)
    out = ImageEnhance.Contrast(out).enhance(1.08)
    a = np.asarray(out).astype(np.float32); a[..., 0] *= 1.04; a[..., 2] *= 0.92
    out = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    out.save(f"assets/img/sat_{name}.jpg", quality=86, optimize=True)
    left, top = (lon_a - LON0) * KX, (LAT0 - lat_b) * KY
    print(f'{name}: left={left:.1f} top={top:.1f} width={W / scale:.1f} height={H / scale:.1f} px={W}x{H}')

which = sys.argv[1:] or ["base", "kaz", "site"]
if "base" in which: layer("base", -160, 175, -15, 82, 1.0, 5)
if "kaz" in which: layer("kaz", 44, 92, 38, 57, 2.6, 7)
if "site" in which: layer("site", 76.2, 81.4, 48.8, 51.4, 8.0, 9)
