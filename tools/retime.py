# One-shot retime: each presenter slot becomes exactly as long as its take; everything after it shifts.
# Reads tools/hosts.json [{id, start, dur, cut?}]: current slot start/dur; the take plays from 0 to `cut` (or its full length).
# Rewrites times in place in narration.json, world.template.html, archive.html, presenters.html, index.html,
# then run `node tools/build.mjs`. All files are computed first and written together at the end, hosts.json last,
# so a failed run changes nothing; a finished run rewrites hosts.json to the new slots, so the next run starts from them.
import json, re, subprocess, sys

H = json.load(open("tools/hosts.json", encoding="utf-8"))
OLD_TOTAL = float(re.search(r'id="root"[^>]*data-duration="([\d.]+)"', open("index.html", encoding="utf-8").read())[1])
OT = f"{OLD_TOTAL:g}"

def clip_len(i):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f"assets/video/host_{i}.mp4"]).decode())

for h in H:
    h["new"] = round(min(h.get("cut", 1e9), clip_len(h["id"])), 2)
H.sort(key=lambda h: h["start"])
assert all(a["start"] + a["dur"] <= b["start"] + 1e-6 for a, b in zip(H, H[1:])), "presenter slots overlap"

def W(t):
    """old film time -> new film time; inside a slot scale proportionally."""
    if t >= 999:  # "until the end" placeholder
        return t
    shift = 0.0
    for h in H:
        s, d, n = h["start"], h["dur"], h["new"]
        if t < s:
            break
        if t < s + d:
            return round(s + shift + (t - s) * n / d, 2)
        shift += n - d
    return round(t + shift, 2)

grid = [k / 100 for k in range(int(OLD_TOTAL * 100) + 1)]
assert W(0) == 0 and all(W(a) <= W(b) for a, b in zip(grid, grid[1:])), "time map is not monotonic"
NEW_TOTAL = W(OLD_TOTAL)
num = lambda x: f"{x:g}"

def interval(m):  # data-start="s" data-duration="d" -> remapped as an interval
    s, d = float(m.group(2)), float(m.group(4))
    return f'{m.group(1)}"{num(W(s))}"{m.group(3)}"{num(round(W(s + d) - W(s), 2))}"'
IV = re.compile(r'(data-start=)"([\d.]+)"(\s+data-duration=)"([\d.]+)"')

OUT = {}  # path -> new text; written only after every file was computed
def edit(path, fn):
    OUT[path] = fn(open(path, encoding="utf-8").read())

# ---- narration: lines spoken inside a slot keep their offset from the slot start (the take starts at frame 0) ----
def slot_of(t):
    return next((h for h in H if h["start"] <= t < h["start"] + h["dur"]), None)
nar = json.load(open("tools/narration.json", encoding="utf-8"))
for b in nar:
    h = slot_of(b["start"])
    if h:
        off, end = W(h["start"]) - h["start"], W(h["start"]) + h["new"]
        b["start"], b["end"] = round(b["start"] + off, 2), round(min(b["end"] + off, end), 2)
    else:
        b["start"], b["end"] = W(b["start"]), W(b["end"])
OUT["tools/narration.json"] = (
    "[\n" + ",\n".join("  " + json.dumps(b, ensure_ascii=False) for b in nar) + "\n]\n")

# ---- world template ----
def world(s):
    s = IV.sub(interval, s)
    s = re.sub(r'data-(in|out)="([\d.]+)"', lambda m: f'data-{m.group(1)}="{num(W(float(m.group(2))))}"', s)
    s = re.sub(r'^(\s*\[)([\d.]+)(, )', lambda m: m.group(1) + num(W(float(m.group(2)))) + m.group(3), s, flags=re.M)  # camera K
    s = re.sub(r'\}, ([\d.]+)\);', lambda m: f"}}, {num(W(float(m.group(1))))});", s)  # tween positions
    s = re.sub(r'(tint\("[^"]+", [\d.]+, )([\d.]+), ([\d.]+)\)',
               lambda m: f"{m.group(1)}{num(W(float(m.group(2))))}, {num(W(float(m.group(3))))})", s)
    s = re.sub(r'const t0 = ([\d.]+)', lambda m: f"const t0 = {num(W(float(m.group(1))))}", s)
    s = re.sub(r'\[\[12, .*?\]\]\.forEach', lambda m: re.sub(r'\[([\d.]+), ([\d.]+)\]',
               lambda q: f"[{num(W(float(q.group(1))))}, {q.group(2)}]", m.group(0)), s)
    return s.replace(f"{{ t: {OT}, duration: {OT}", f"{{ t: {num(NEW_TOTAL)}, duration: {num(NEW_TOTAL)}")
edit("tools/world.template.html", world)

# ---- archive ----
def archive(s):
    s = IV.sub(interval, s)
    s = re.sub(r'const runs = (\[.*?\]);', lambda m: "const runs = " + re.sub(r'\[([\d.]+), ([\d.]+)\]',
               lambda q: f"[{num(W(float(q.group(1))))}, {num(W(float(q.group(2))))}]", m.group(1)) + ";", s)
    return re.sub(r'\}, ([\d.]+)\);', lambda m: f"}}, {num(W(float(m.group(1))))});", s)
edit("compositions/archive.html", archive)

# ---- presenters: slot = whole take ----
def presenters(s):
    for h in H:
        s = re.sub(rf'(id="v{h["id"]}"[^>]*?data-start=)"[\d.]+"(\s+data-duration=)"[\d.]+"',
                   lambda m: f'{m.group(1)}"{num(W(h["start"]))}"{m.group(2)}"{num(h["new"])}"', s)
        s = re.sub(rf'\["#lt{h["id"]}", [\d.]+, [\d.]+\]', f'["#lt{h["id"]}", {num(W(h["start"]))}, {num(h["new"])}]', s)
    return s
edit("compositions/presenters.html", presenters)

edit("index.html", lambda s: IV.sub(interval, s))  # root + every scene host (e.g. the diorama at 92.3)
OUT["tools/hosts.json"] = json.dumps([{"id": h["id"], "start": W(h["start"]), "dur": h["new"], "cut": h["new"]} for h in H], indent=1)
for path in sorted(OUT, key=lambda p: p == "tools/hosts.json"):  # hosts.json last
    open(path, "w", encoding="utf-8", newline="").write(OUT[path])
print("new total", NEW_TOTAL)
for h in H:
    print(h["id"], h["start"], "->", W(h["start"]), "len", h["dur"], "->", h["new"])
