"""Put a background-removed presenter clip into the studio set (teal wall + walnut desk) with a cleaner matte.
Matte: shrink 1 px and feather (kills the light halo), darken the semi-transparent rim (defringe),
remove the chair back right of a line along the sleeve, mild sharpening (the source is 848x464, upscaled).
Usage: python tools/roman_studio.py <clip> <scale> <x> <y> <desk_y> [line_x0 line_y0 line_x1 line_y1]
  reads _dl/cut/<clip>_cut.webm, _dl/cut/<clip>.wav, _dl/cut/studio_bg.png, _dl/cut/studio_desk_<desk_y>.png
  writes assets/video/<clip>_studio.mp4"""
import subprocess, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import grey_erosion, uniform_filter

clip, S, X, Y, DESK = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
CHAIR = tuple(map(int, sys.argv[6:10])) if len(sys.argv) >= 10 else None
W, H = 1920, 1080
bg = np.asarray(Image.open("_dl/cut/studio_bg.png").convert("RGB"), np.float32)
desk = np.asarray(Image.open(f"_dl/cut/studio_desk_{DESK}.png").convert("RGBA"), np.float32)
dA = desk[..., 3:4] / 255

dec = subprocess.Popen(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", f"_dl/cut/{clip}_cut.webm", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                        "-i", f"_dl/cut/{clip}.wav", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", f"assets/video/{clip}_studio.mp4"], stdin=subprocess.PIPE)
n = 0
while True:
    buf = dec.stdout.read(W * H * 4)
    if len(buf) < W * H * 4: break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 4).astype(np.float32)
    rgb, a = f[..., :3], f[..., 3] / 255
    if CHAIR:  # the chair back sits right of the sleeve: cut everything right of the line (x0,y0)->(x1,y1)
        x0, y0, x1, y1 = CHAIR
        yy, xx = np.mgrid[y0:y1, 0:W]
        a[y0:y1][xx > x0 + (yy - y0) * (x1 - x0) / (y1 - y0)] = 0
    # just above the desk: drop light, colourless bits (laptop / table edges); the shirt is blue and skin is warm, so they stay
    zy0 = max(0, int((DESK - Y) / S) - 90); z = rgb[zy0:]; lum = z.mean(-1); sat = z.max(-1) - z.min(-1)
    a[zy0:][(lum > 85) & (sat < 30)] = 0
    a = grey_erosion(a, size=(3, 3))           # shrink 1 px: the halo lives in the outer ring
    a = uniform_filter(a, size=3)              # feather
    rim = (a > 0.02) & (a < 0.98)
    rgb[rim] *= 0.82                           # defringe: the rim carried the bright classroom wall
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).filter(ImageFilter.UnsharpMask(radius=2, percent=55, threshold=2))
    am = Image.fromarray((a * 255).astype(np.uint8))
    nw, nh = round(W * S), round(H * S)
    im, am = im.resize((nw, nh), Image.LANCZOS), am.resize((nw, nh), Image.LANCZOS)
    fg = np.zeros((H, W, 3), np.float32); fa = np.zeros((H, W, 1), np.float32)
    sx0, sy0 = max(0, -X), max(0, -Y); dx0, dy0 = max(0, X), max(0, Y)
    w, h = min(nw - sx0, W - dx0), min(nh - sy0, H - dy0)
    fg[dy0:dy0 + h, dx0:dx0 + w] = np.asarray(im, np.float32)[sy0:sy0 + h, sx0:sx0 + w]
    fa[dy0:dy0 + h, dx0:dx0 + w, 0] = np.asarray(am, np.float32)[sy0:sy0 + h, sx0:sx0 + w] / 255
    out = bg * (1 - fa) + fg * fa
    out = out * (1 - dA) + desk[..., :3] * dA
    enc.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes()); n += 1
enc.stdin.close(); enc.wait(); dec.wait()
print(f"{clip}: {n} frames -> assets/video/{clip}_studio.mp4")
