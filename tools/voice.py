"""Build the voice-over track from Artur's takes (_dl/voice_parts/zk_XX.wav) and retime the subtitles to the real speech.
Each take: leading silence trimmed, optional tempo (pitch kept), gain to the presenters' level (-17 LUFS), placed at its start time.
Writes assets/audio/voice/voice.m4a and updates start/end (and text, where the reading differs) in tools/narration.json.
Usage: python tools/voice.py   (then: node tools/build.mjs; python tools/sound.py)"""
import json, subprocess, os, wave
import numpy as np

R = 48000; DUR = 415.6
# zk index -> (film start of the speech, tempo). Default start = the subtitle window start.
MOVE = {2: (10.8, 1.0), 10: (91.3, 1.12), 11: (104.15, 1.12), 18: (179.8, 1.0), 22: (213.3, 1.0), 32: (295.0, 1.0)}
# what Artur actually reads where it differs from the script (subtitles follow the voice)
TEXT = {
  11: "В ранние годы радиоактивные выпадения уходили за пределы площадок. Один из изученных путей облучения — радиоактивный йод. Выпадения проникали в почву. Трава, выраставшая из этой почвы, становилась пищей местного скота, чьё молоко потом употреблял человек.",
  17: "На Семипалатинском полигоне испытания продолжались. Подземный взрыв не значит безопасный: возможны выходы радиоактивных газов, а также остаются загрязнённые участки. Чтобы закончить эту историю, понадобились общество и политика.",
  30: "Движение добивалось прекращения взрывов, государственный акт закрепил закрытие.",
}
IDS = [0, 1, 2, 3, 6, 9, 10, 11, 17, 18, 21, 22, 30, 31, 32, 36, 41]
N = json.load(open("tools/narration.json", encoding="utf-8"))
track = np.zeros(int(R * DUR), np.float32)

def load(path, tempo):
    af = ["aresample=48000"] + ([f"atempo={tempo}"] if tempo != 1.0 else [])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-af", ",".join(af), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()

def speech_bounds(x):
    w = int(R * 0.02); e = np.array([np.sqrt(np.mean(x[k:k + w] ** 2) + 1e-10) for k in range(0, len(x) - w, w)]); d = 20 * np.log10(e)
    on = np.where(d > np.percentile(d, 95) - 28)[0]
    return on[0] * 0.02, (on[-1] + 1) * 0.02

def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(r.split("I:")[-1].split("LUFS")[0])

log = []
for i in IDS:
    src = f"_dl/voice_parts/zk_{i:02d}.wav"
    start, tempo = MOVE.get(i, (N[i]["start"], 1.0))
    x = load(src, tempo)
    a, b = speech_bounds(x)
    cut = max(0.0, a - 0.04); x = x[int(cut * R):]                       # keep 40 ms before the first sound
    x = x * 10 ** ((-17.0 - lufs(src)) / 20)                               # match the presenters
    f = int(R * 0.01); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    t0 = start - 0.04; k = int(t0 * R); track[k:k + len(x)] += x[: len(track) - k]
    s0, s1 = start, start + (b - a)
    N[i]["start"], N[i]["end"] = round(s0, 2), round(s1, 2)
    if i in TEXT: N[i]["text"] = TEXT[i]
    log.append(f"zk_{i:02d}: {s0:7.2f}–{s1:7.2f} ({s1 - s0:5.2f} s{', tempo ' + str(tempo) if tempo != 1 else ''})")

assert np.abs(track).max() < 1.0, np.abs(track).max()
os.makedirs("assets/audio/voice", exist_ok=True)
with wave.open("_dl/voice_track.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((track * 32767).astype("<i2").tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "_dl/voice_track.wav", "-c:a", "aac", "-b:a", "192k", "assets/audio/voice/voice.m4a"], check=True)
json.dump(N, open("tools/narration.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n".join(log))
# overlap check: speech must not run into the next spoken entry or a presenter / archive sync
ends = sorted((N[i]["start"], N[i]["end"], i) for i in IDS)
for (a0, a1, ia), (b0, b1, ib) in zip(ends, ends[1:]):
    if a1 > b0: print(f"!! zk_{ia:02d} runs into zk_{ib:02d} by {a1 - b0:.2f} s")
