# Dumps every timed object of the film into TIMINGS.md (id, what it is, in/out, text, file to edit).
# Run: python tools/inventory.py   (from the project root; rerun after any retime)
import html, json, re

def fmt(t):
    t = float(t)
    return f"{int(t // 60)}:{t % 60:05.2f}" if t < 999 else "до конца"

def text_of(chunk, n=70):
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", chunk))).strip()
    return (t[:n] + "…") if len(t) > n else t

def blocks(src):
    """yield (id, attrs, inner-text) for every element carrying data-in / data-start."""
    for m in re.finditer(r'<(\w+)\s([^>]*?\bid="([^"]+)"[^>]*?)>', src):
        a = m.group(2)
        if "data-in=" not in a and "data-start=" not in a:
            continue
        rest = src[m.end():m.end() + 2000]
        nxt = re.search(r'<\w+\s[^>]*\bid="|<!--|<script', rest)  # text stops at the next object
        yield m.group(3), m.group(1), a, text_of(rest[:nxt.start()] if nxt else rest)

attr = lambda a, k: (re.search(rf'data-{k}="([^"]*)"', a) or [None, None])[1]
KIND = {"pin": "точка на карте", "card": "карточка (фото/видео/документ)", "wl": "надпись на карте",
        "ov": "плашка / надпись на экране", "scrim": "затемнение", "draw": "линия рисуется",
        "fade": "элемент проявляется", "fill": "условная заливка", "count": "счётчик"}
out = ["# Тайминги и объекты фильма", "",
       "Сгенерировано `python tools/inventory.py`. Время — мм:сс.сс от начала фильма.",
       "Чтобы поменять объект: правьте файл из колонки «Файл» (атрибуты `data-in`/`data-out` или `data-start`/`data-duration`), "
       "для карты — `tools/world.template.html`, затем `node tools/build.mjs`.", ""]

# ---- presenters ----
p = open("compositions/presenters.html", encoding="utf-8").read()
out += ["## Ведущий (compositions/presenters.html)", "", "| id | Клип | Начало | Конец | Длина |", "|---|---|---|---|---|"]
for m in re.finditer(r'<video id="(v\d+)"([^>]*)>', p):
    a = m.group(2); s, d = float(attr(a, "start")), float(attr(a, "duration"))
    out.append(f"| {m.group(1)} | {re.search(r'src=\"([^\"]+)\"', a)[1].split('/')[-1]} | {fmt(s)} | {fmt(s + d)} | {d:g} с |")
lts = re.findall(r'\["#(lt\d+)", ([\d.]+), ([\d.]+)\]', p)
out += ["", "Плашки ведущего (имя / дата): " + "; ".join(
    f"`{i}` {fmt(float(s) + 1)}–{fmt(float(s) + float(d) - 0.9)} «{text_of(re.search(rf'id=\"{i}\"[^>]*>(.*?)</div>\s*</div>', p, re.S)[1])}»"
    for i, s, d in lts), ""]

# ---- archive ----
a_src = open("compositions/archive.html", encoding="utf-8").read()
out += ["## Архив и синхроны (compositions/archive.html)", "", "| id | Что | Начало | Конец | Текст / файл |", "|---|---|---|---|---|"]
for i, tag, a, txt in blocks(a_src):
    s, d = float(attr(a, "start")), float(attr(a, "duration"))
    what = "видео" + (" со звуком" if 'data-has-audio="true"' in a else "") if tag == "video" else "подпись"
    out.append(f"| {i} | {what} | {fmt(s)} | {fmt(s + d)} | {re.search(r'src=\"([^\"]+)\"', a)[1].split('/')[-1] if tag == 'video' else txt} |")

# ---- world ----
w = open("tools/world.template.html", encoding="utf-8").read()
out += ["", "## Карта, плашки, схемы (tools/world.template.html → `node tools/build.mjs`)", "",
        "| id | Тип | Появляется | Уходит | Текст |", "|---|---|---|---|---|"]
rows = []
for i, tag, a, txt in blocks(w):
    k = attr(a, "kind")
    if k:
        tin, tout = attr(a, "in"), attr(a, "out")
        rows.append((float(tin), i, KIND.get(k, k), fmt(tin), fmt(tout) if tout else "до конца сцены", txt))
    elif attr(a, "start"):
        s, d = float(attr(a, "start")), float(attr(a, "duration"))
        rows.append((s, i, "видео в карточке", fmt(s), fmt(s + d), re.search(r'src="([^"]+)"', a)[1].split("/")[-1]))
out += [f"| {i} | {k} | {a} | {b} | {t} |" for _, i, k, a, b, t in sorted(rows)]

cam = re.search(r"const K = \[(.*?)\];", w, re.S)[1]
out += ["", "### Камера (массив `K` в tools/world.template.html: [старт, долгота, широта, зум, сек. перелёта])", "",
        "| Старт | Перелёт | Куда |", "|---|---|---|"]
for m in re.finditer(r"\[([\d.]+), [^\]]*?, ([\d.]+)\],?\s*(?://\s*(.*))?", cam):
    out.append(f"| {fmt(m.group(1))} | {m.group(2)} с | {(m.group(3) or '').split('//')[0].strip()} |")

# ---- subtitles ----
out += ["", "## Субтитры (tools/narration.json → `node tools/build.mjs`)", "", "| # | Начало | Конец | Текст |", "|---|---|---|---|"]
for n, b in enumerate(json.load(open("tools/narration.json", encoding="utf-8"))):
    out.append(f"| {n} | {fmt(b['start'])} | {fmt(b['end'])} | {('*синхрон:* ' if b.get('sot') else '') + b['text']} |")

open("TIMINGS.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(rows), "world objects;", "TIMINGS.md written")
