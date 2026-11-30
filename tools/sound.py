"""Synthesize the film's sound design from tools/sound.json into assets/audio/<category>/*.m4a.
Every sound is generated here (seeded, so a rebuild gives the same file): no third-party samples, no licence limits.
Stems: music (slow harmonic pads per chapter + sparse soft piano), ambience (steppe wind, night, room tone),
foley (paper, projector, settling rubble), sfx (low muffled impacts), transitions (reverse swells).
Each stem is ducked under every subtitle cue (compositions/titles.html). Usage: python tools/sound.py"""
import json, re, subprocess, tempfile, os, wave
import numpy as np
from scipy.signal import butter, sosfilt

C = json.load(open("tools/sound.json", encoding="utf-8"))
R, DUR = C["rate"], C["duration"]
N = int(R * DUR)
T = np.arange(N, dtype=np.float32) / R
rng = np.random.default_rng(1949)
db = lambda x: 10 ** (x / 20)
lp = lambda x, f, o=2: sosfilt(butter(o, f, "low", fs=R, output="sos"), x, axis=-1)
hp = lambda x, f, o=2: sosfilt(butter(o, f, "high", fs=R, output="sos"), x, axis=-1)
bp = lambda x, a, b, o=2: sosfilt(butter(o, [a, b], "band", fs=R, output="sos"), x, axis=-1)
ss = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))

def region(a, b, fade=1.0):  # 0..1 envelope over [a, b] with smooth edges
    return ss(a - fade, a + fade * 0.2, T) * (1 - ss(b - fade * 0.2, b + fade, T))

def rms_norm(x, mask=None):
    m = x if mask is None else x[..., mask > 0.5]
    r = np.sqrt(np.mean(m.astype(np.float64) ** 2)) if m.size else 1
    return x / (r or 1)

def place(out, sig, t0, pan=0.0):  # add a short stereo/mono event at time t0
    i = int(t0 * R)
    if sig.ndim == 1: sig = np.stack([sig * (1 - pan) ** 0.5, sig * (1 + pan) ** 0.5]) / 1.2
    j = min(N, i + sig.shape[1]); i0 = max(0, i)
    if j > i0: out[:, i0:j] += sig[:, i0 - i:j - i]

# ---------- ducking curve from the subtitle cues ----------
cues = [(float(a), float(b)) for a, b in re.findall(r'data-start="([\d.]+)" data-duration="([\d.]+)"', open("compositions/titles.html", encoding="utf-8").read())]
K = 1000  # control rate
g = np.zeros(int(DUR * K) + 1)
for a, b in cues: g[int(a * K):int((a + b) * K)] = 1
sm, a_c, r_c = np.zeros_like(g), np.exp(-1 / (C["duck"]["attack"] * K)), np.exp(-1 / (C["duck"]["release"] * K))
v = 0.0
for i, x in enumerate(g):  # fast down, slow up; the attack starts a little before the speech
    c = a_c if x > v else r_c; v = c * v + (1 - c) * x; sm[i] = v
sm = np.roll(sm, -int(0.15 * K))
SPEECH = np.interp(T, np.arange(len(sm)) / K, sm).astype(np.float32)
duck = lambda dB: (1 - SPEECH * (1 - db(dB))).astype(np.float32)

# ---------- music ----------
def pad(notes, seed):
    r = np.random.default_rng(seed); out = np.zeros((2, N), np.float32)
    for f in notes:
        for ch in range(2):
            for d in (-0.0016, 0.0, 0.0013):
                ph, lf = r.uniform(0, 6.28), r.uniform(0.03, 0.08)
                amp = 0.55 + 0.45 * np.sin(2 * np.pi * lf * T + r.uniform(0, 6.28))
                out[ch] += (np.sin(2 * np.pi * f * (1 + d + ch * 0.0004) * T + ph) + 0.22 * np.sin(4 * np.pi * f * (1 + d) * T + ph)) * amp / (1 + f / 220)
    return lp(out, 1400).astype(np.float32)

def piano(notes, a, b, seed):
    r = np.random.default_rng(seed); out = np.zeros((2, N), np.float32); t, k = a + 2.0, 0
    L = int(R * 4.5); tt = np.arange(L) / R
    while t < b - 3:
        f = notes[k % len(notes)]
        tone = sum((1 / h ** 1.6) * np.sin(2 * np.pi * h * f * tt) * np.exp(-tt * (0.9 + 0.7 * h)) for h in (1, 2, 3, 4))
        tone *= np.minimum(1, tt / 0.006)
        place(out, lp(tone, 2600).astype(np.float32), t, r.uniform(-0.4, 0.4))
        t += r.choice([3.2, 4.0, 4.8]); k += 1
    return out

M = C["music"]; music = np.zeros((2, N), np.float32); X = M["xfade"]
for i, s in enumerate(M["sections"]):
    env = ss(s["from"] - X / 2, s["from"] + X / 2, T) * (1 - ss(s["to"] - X / 2, s["to"] + X / 2, T))
    if s["from"] <= 0: env = 1 - ss(s["to"] - X / 2, s["to"] + X / 2, T)
    p = rms_norm(pad(s["notes"], 100 + i))
    if s.get("pulse"):  # a slow low heartbeat under the test years
        beat = np.zeros((2, N), np.float32); L = int(R * 0.5); tt = np.arange(L) / R
        thump = np.sin(2 * np.pi * 52 * tt) * np.exp(-tt * 9)
        for t0 in np.arange(s["from"], s["to"], 1 / s["pulse"]): place(beat, thump.astype(np.float32), t0)
        p += 0.9 * rms_norm(beat)
    if s.get("piano"): p += 0.7 * rms_norm(piano(s["piano"], s["from"], s["to"], 200 + i))
    music += p * env
fo = M.get("fade_out"); music *= (1 - ss(fo[0], fo[1], T)) if fo else 1
music *= ss(0.0, 3.0, T)  # gentle start
music = music * db(M["gain_db"]) * duck(C["duck"]["music_db"])

# ---------- ambience ----------
def wind(seed, lo=180, hi=1400):
    r = np.random.default_rng(seed)
    n = r.standard_normal((2, N)).astype(np.float32)
    w = bp(n, lo, hi) + 0.6 * lp(n, 260)
    gust = lp(r.standard_normal(N), 0.35, 1); gust = 0.45 + 0.55 * (gust - gust.min()) / (np.ptp(gust) + 1e-9)
    return (w * gust).astype(np.float32)

A = C["ambience"]; amb = np.zeros((2, N), np.float32)
W = rms_norm(wind(7))
for a, b in A["wind"]: amb += W * region(a, b, 1.2)
cr = np.zeros((2, N), np.float32); r = np.random.default_rng(11)
for a, b in A["night"]:
    amb += 0.5 * W * region(a, b, 1.0)
    L = int(R * 0.03); tt = np.arange(L) / R; chirp = (np.sin(2 * np.pi * 4600 * tt) * np.sin(np.pi * tt / tt[-1])).astype(np.float32)
    for pan in (-0.6, 0.5):
        t0 = a + r.uniform(0, 0.6)
        while t0 < b:
            for k in range(3): place(cr, chirp * 0.6, t0 + k * 0.045, pan)
            t0 += r.uniform(0.7, 1.3)
    amb += 0.35 * rms_norm(cr, region(a, b)[None].repeat(2, 0)[0]) * region(a, b, 1.0)
room = rms_norm(lp(np.cumsum(r.standard_normal((2, N)), axis=1).astype(np.float32) * 0.02, 300) + 0.02 * np.sin(2 * np.pi * 100 * T))
for a, b in A["room"]: amb += 0.7 * room * region(a, b, 0.8)
amb = amb * db(A["gain_db"]) * duck(C["duck"]["ambience_db"])

# ---------- foley ----------
F = C["foley"]; fol = np.zeros((2, N), np.float32); r = np.random.default_rng(23)
for t0 in F["paper"]:
    L = int(R * 0.45); tt = np.arange(L) / R
    s = hp(r.standard_normal(L), 1500) * np.exp(-((tt - 0.12) / 0.11) ** 2)
    s += hp(np.where(r.random(L) > 0.996, r.standard_normal(L) * 6, 0), 2500) * np.exp(-tt * 5)
    place(fol, (s / np.abs(s).max()).astype(np.float32), t0 - 0.05, r.uniform(-0.5, 0.5))
for a, b in F["projector"]:
    tick = hp(r.standard_normal(int(R * 0.003)), 2000).astype(np.float32)
    pj = np.zeros((2, N), np.float32)
    for t0 in np.arange(a, b, 1 / 24): place(pj, tick * (0.6 + 0.4 * r.random()), t0 + r.normal(0, 0.002))
    fol += 0.18 * pj * region(a, b, 0.6)
for a, b in F["rubble"]:
    for t0 in np.sort(r.uniform(a, b, 90)):
        L = int(R * 0.04); tt = np.arange(L) / R
        place(fol, (lp(r.standard_normal(L), 2500) * np.exp(-tt * 90) * (1 - (t0 - a) / (b - a)) * 0.5).astype(np.float32), t0, r.uniform(-0.7, 0.7))
fol = fol * db(F["gain_db"]) * duck(C["duck"]["foley_db"])

# ---------- sfx: low muffled impacts ----------
S = C["sfx"]; sfx = np.zeros((2, N), np.float32)
L = int(R * 2.4); tt = np.arange(L) / R
freq = 38 + 34 * np.exp(-tt * 2.5); ph = 2 * np.pi * np.cumsum(freq) / R
imp = np.sin(ph) * np.exp(-tt * 1.7) + 0.5 * lp(rng.standard_normal(L), 180) * np.exp(-tt * 14)
imp = (imp / np.abs(imp).max()).astype(np.float32)
for t0, gdb in S["impact"]: place(sfx, imp * db(gdb), t0)
sfx *= db(S["gain_db"])

# ---------- transitions: reverse swells landing on a cut ----------
Tr = C["transitions"]; tra = np.zeros((2, N), np.float32)
for t0, d in Tr["swell"]:
    L = int(R * d); tt = np.arange(L) / R; e = (tt / d) ** 3
    s = np.stack([bp(rng.standard_normal(L), 300, 3000), bp(rng.standard_normal(L), 300, 3000)]) * e
    s += 0.4 * np.sin(2 * np.pi * (110 + 110 * tt / d) * tt) * e
    s[:, -int(R * 0.03):] *= np.linspace(1, 0, int(R * 0.03))
    place(tra, (s / np.abs(s).max()).astype(np.float32), t0 - d)
tra *= db(Tr["gain_db"])

# ---------- ui: typography & interface (key clicks, counters, pencil, paper, map pulses, anticipation) ----------
U = C["ui"]; ui = np.zeros((2, N), np.float32); r = np.random.default_rng(77)
def key():  # typewriter key: bright click + short body knock
    L = int(R * 0.06); tt = np.arange(L) / R
    k = hp(r.standard_normal(L), 2500) * np.exp(-tt * 260) * 0.9 + np.sin(2 * np.pi * r.uniform(150, 190) * tt) * np.exp(-tt * 70) * 0.6
    return (k / np.abs(k).max() * r.uniform(0.6, 0.9)).astype(np.float32)
def tick(f=2600, d=0.012):
    L = int(R * d * 3); tt = np.arange(L) / R
    return (np.sin(2 * np.pi * f * tt) * np.exp(-tt / d * 3) + 0.3 * hp(r.standard_normal(L), 3000) * np.exp(-tt * 400)).astype(np.float32)
def thud(gain=1.0):
    L = int(R * 1.2); tt = np.arange(L) / R; f = 46 + 30 * np.exp(-tt * 6)
    x = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-tt * 4) + 0.3 * lp(r.standard_normal(L), 200) * np.exp(-tt * 30)
    return (x / np.abs(x).max() * gain).astype(np.float32)
def whoosh(d=0.7):
    L = int(R * d); tt = np.arange(L) / R; env = np.sin(np.pi * tt / d) ** 2
    n = r.standard_normal(L); x = bp(n, 400, 1800) * env
    return (x / np.abs(x).max() * 0.5).astype(np.float32)
def pencil(d):
    L = int(R * d); tt = np.arange(L) / R
    am = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 7 * tt + r.uniform(0, 3)))
    x = bp(r.standard_normal(L), 2200, 6000) * am * np.minimum(1, tt / 0.03) * np.minimum(1, (d - tt) / 0.06)
    return (x / np.abs(x).max() * 0.55).astype(np.float32)
def slap():
    L = int(R * 0.25); tt = np.arange(L) / R
    x = bp(r.standard_normal(L), 300, 4000) * np.exp(-tt * 40) + 0.6 * np.sin(2 * np.pi * 90 * tt) * np.exp(-tt * 30)
    return (x / np.abs(x).max() * 0.7).astype(np.float32)
def pulse():
    L = int(R * 0.5); tt = np.arange(L) / R
    return (np.sin(2 * np.pi * 330 * tt) * np.exp(-tt * 9) * np.minimum(1, tt / 0.01) * 0.35).astype(np.float32)
def typed(t0, n, step):
    for i in range(n): place(ui, key(), t0 + i * step, r.uniform(-0.25, 0.25))
def counter(t0, d):
    # ticks slow down like the power3.out counter, then the value locks with a low thud
    for u in np.linspace(0, 1, 26)[:-1]: place(ui, tick(3200, 0.006) * 0.5, t0 + d * (1 - (1 - u) ** (1 / 3)) * 0.98, 0)
    place(ui, thud(0.8), t0 + d)
# map overlays from the template
import html as _h
TPL = open("tools/world.template.html", encoding="utf-8").read()
for m in re.finditer(r'<div id="([\w-]+)" class="[^"]*" data-kind="ov" data-anim="([^"]+)"((?: data-[\w-]+="[^"]*")*) data-in="([\d.]+)"[^>]*>(.*?)</div>', TPL):
    _id, anim, extra, tin, inner = m.group(1), m.group(2).split(), m.group(3), float(m.group(4)), m.group(5)
    step = float(re.search(r'data-step="([\d.]+)"', extra).group(1)) if "data-step" in extra else 0.055
    dur = float(re.search(r'data-dur="([\d.]+)"', extra).group(1)) if "data-dur" in extra else 1.2
    text = re.sub(r"<[^>]+>", "", _h.unescape(inner.split("</div>")[0]))
    if "type" in anim: typed(tin, len([ch for ch in text if not ch.isspace()]), step)
    if "count" in anim: counter(tin, dur)
    if "words" in anim or "mask" in anim: place(ui, whoosh(0.7) * 0.6, tin - 0.2, 0)
    if "under" in anim: place(ui, pencil(0.5), tin + 0.6, 0.2)
for t0, n, step in U["typed"]: typed(t0, n, step)
for t0, d in U["counters"]: counter(t0, d)
for t0, d in U["pencil"]: place(ui, pencil(d), t0, 0.2)
for t0 in U["paper"]: place(ui, slap(), t0, r.uniform(-0.3, 0.3))
for t0 in U["pins"]: place(ui, pulse(), t0, r.uniform(-0.4, 0.4))
def pinpush():  # a pushpin into cork: a dry click and a soft dull knock
    L = int(R * 0.12); tt = np.arange(L) / R
    x = hp(r.standard_normal(L), 1800) * np.exp(-tt * 500) * 0.8 + np.sin(2 * np.pi * 220 * tt) * np.exp(-tt * 60) * 0.5
    return (x / np.abs(x).max() * 0.75).astype(np.float32)
for t0 in U.get("pinpush", []): place(ui, pinpush(), t0 + 0.22, r.uniform(-0.4, 0.4))  # +0.22: the pin lands at the end of its 0.25 s drop
# anticipation: tick … tick … tick, the music dips, a deep accent lands on the reveal
A = U["anticipation"]; dip = np.zeros(N, np.float32)
for t0 in A["times"]:
    for k, dt in enumerate((1.2, 0.8, 0.4)): place(ui, tick(2400 if k % 2 == 0 else 1700, 0.012) * (0.45 + 0.15 * k), t0 - dt, 0)
    place(ui, thud(1.0), t0)
    dip = np.maximum(dip, ss(t0 - 1.4, t0 - 0.9, T) * (1 - ss(t0 + 1.0, t0 + 2.2, T)))
music *= (1 - dip * (1 - db(A["dip_db"])))[None, :]
ui *= db(U["gain_db"])

# ---------- write stems ----------
def write(x, rel):
    out = os.path.join("assets/audio", rel); os.makedirs(os.path.dirname(out), exist_ok=True)
    pk = np.abs(x).max(); assert pk < 0.9, (rel, pk)  # headroom: the mix with the voice must never clip
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "s.wav")
        with wave.open(w, "wb") as f:
            f.setnchannels(2); f.setsampwidth(2); f.setframerate(R)
            f.writeframes((x.T * 32767).astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", w, "-c:a", "aac", "-b:a", "160k", out], check=True)
    print(f"{rel}: peak {20 * np.log10(pk + 1e-12):.1f} dBFS, rms {20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12):.1f} dBFS")

for k, x in (("music", music), ("ambience", amb), ("foley", fol), ("sfx", sfx), ("transitions", tra), ("ui", ui)): write(x, C["stems"][k])
