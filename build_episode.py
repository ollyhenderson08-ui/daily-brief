#!/usr/bin/env python3
"""Turn a two-host podcast script into an MP3.

Script format: lines starting "ALEX:" or "SAM:" are spoken; "[STING]" inserts a
short musical sting; anything else is ignored.

Usage: build_episode.py VOICES_DIR OUT.mp3 script1.txt [script2.txt ...]
"""
import re, subprocess, sys, tempfile, wave
from pathlib import Path
import numpy as np
from piper import PiperVoice

voices_dir, out_mp3, scripts = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
VOICE_FILES = {"ALEX": "en-us-ryan-high", "SAM": "en-us-lessac-medium"}
RATE = 22050

def load(name):
    return PiperVoice.load(str(voices_dir / name / f"{name}.onnx"))

voices = {k: load(v) for k, v in VOICE_FILES.items()}

def synth(voice, text):
    chunks = [c.audio_float_array for c in voice.synthesize(text)]
    audio = np.concatenate(chunks) if chunks else np.zeros(0, np.float32)
    sr = voice.config.sample_rate
    if sr != RATE:  # resample to common rate
        x = np.linspace(0, len(audio), int(len(audio) * RATE / sr), endpoint=False)
        audio = np.interp(x, np.arange(len(audio)), audio).astype(np.float32)
    return audio

def silence(sec):
    return np.zeros(int(RATE * sec), np.float32)

def sting():
    t = np.linspace(0, 1.6, int(RATE * 1.6), endpoint=False)
    out = np.zeros_like(t)
    for i, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
        start = i * 0.12
        env = np.where(t >= start, np.exp(-(t - start) * 3.0), 0)
        out += 0.12 * env * np.sin(2 * np.pi * f * (t - start))
    return out.astype(np.float32)

pieces = []
lines = "\n".join(Path(s).read_text() for s in scripts).splitlines()
for line in lines:
    line = line.strip()
    if line == "[STING]":
        pieces += [silence(0.4), sting(), silence(0.4)]
        continue
    m = re.match(r"^(ALEX|SAM):\s*(.+)$", line)
    if m:
        pieces += [synth(voices[m.group(1)], m.group(2)), silence(0.45)]

audio = np.concatenate(pieces)
audio = audio / max(1e-6, np.abs(audio).max()) * 0.9
pcm = (audio * 32767).astype(np.int16)
with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
    with wave.open(tmp.name, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm.tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name,
                    "-af", "loudnorm=I=-16:TP=-1.5", "-ac", "1", "-b:a", "96k", str(out_mp3)], check=True)
print(f"wrote {out_mp3}: {len(audio)/RATE/60:.1f} min")
