#!/usr/bin/env python3
"""Turn a two-host podcast script into an MP3 using Kokoro TTS (natural-sounding voices).

Script format: lines starting "ALEX:" or "SAM:" are spoken; "[STING]" inserts a
short musical sting; anything else is ignored.

Usage: build_episode_kokoro.py MODEL_DIR OUT.mp3 VOICE_STYLE script1.txt [script2.txt ...]
  MODEL_DIR holds kokoro-v1.0.onnx and voices-v1.0.bin
  VOICE_STYLE is "british" or "american"
"""
import re, subprocess, sys, tempfile, wave
from pathlib import Path
import numpy as np
from kokoro_onnx import Kokoro

model_dir, out_mp3, style, scripts = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4:]
STYLES = {
    "british":  ({"ALEX": "bm_george", "SAM": "bf_emma"}, "en-gb"),
    "american": ({"ALEX": "am_michael", "SAM": "af_heart"}, "en-us"),
}
VOICES, LANG = STYLES[style]
kokoro = Kokoro(str(model_dir / "kokoro-v1.0.onnx"), str(model_dir / "voices-v1.0.bin"))
RATE = 24000

def silence(sec):
    return np.zeros(int(RATE * sec), np.float32)

def sting():
    t = np.linspace(0, 1.6, int(RATE * 1.6), endpoint=False)
    out = np.zeros_like(t)
    for i, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
        s = i * 0.12
        env = np.where(t >= s, np.exp(-(t - s) * 3.0), 0)
        out += 0.12 * env * np.sin(2 * np.pi * f * (t - s))
    return out.astype(np.float32)

pieces = []
for line in "\n".join(Path(s).read_text() for s in scripts).splitlines():
    line = line.strip()
    if line == "[STING]":
        pieces += [silence(0.5), sting(), silence(0.5)]
        continue
    m = re.match(r"^(ALEX|SAM):\s*(.+)$", line)
    if m:
        audio, sr = kokoro.create(m.group(2), voice=VOICES[m.group(1)], speed=1.0, lang=LANG)
        assert sr == RATE
        pieces += [audio.astype(np.float32), silence(0.35)]

audio = np.concatenate(pieces)
audio = audio / max(1e-6, np.abs(audio).max()) * 0.9
pcm = (audio * 32767).astype(np.int16)
with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
    with wave.open(tmp.name, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm.tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name,
                    "-af", "loudnorm=I=-16:TP=-1.5", "-ac", "1", "-b:a", "96k", str(out_mp3)], check=True)
print(f"wrote {out_mp3}: {len(audio)/RATE/60:.1f} min")
