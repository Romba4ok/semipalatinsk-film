"""Finish a rendered film: loudness to -14 LUFS / -1 dBTP (two-pass loudnorm, picture copied untouched) and a light web copy.
Usage: python tools/finalize.py renders/semipalatinsk.mp4
  -> renders/semipalatinsk_master.mp4 (original picture, normalised sound)
  -> renders/semipalatinsk_web.mp4    (H.264 CRF 22, ~5-10x smaller, for YouTube / messengers)"""
import json, re, subprocess, sys

src = sys.argv[1]
stem = src[:-4]
TARGET = "I=-14:TP=-1:LRA=11"
# pass 1: measure
r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-vn", "-af", f"loudnorm={TARGET}:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))
print(f"measured: {m['input_i']} LUFS, true peak {m['input_tp']} dBTP")
# pass 2: apply (linear when possible), copy the picture
af = (f"loudnorm={TARGET}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:v", "-map", "0:a", "-c:v", "copy", "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "256k",
                "-movflags", "+faststart", f"{stem}_master.mp4"], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{stem}_master.mp4", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", f"{stem}_web.mp4"], check=True)
for f in (f"{stem}_master.mp4", f"{stem}_web.mp4"):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = r.split("I:")[-1].split("LUFS")[0].strip(); P = r.split("Peak:")[-1].split("dBFS")[0].strip()
    size = int(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=size", "-of", "csv=p=0", f], capture_output=True, text=True).stdout) / 1e6
    print(f"{f}: {I} LUFS, peak {P} dBFS, {size:.0f} MB")
