import sys
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=4)
import wave, numpy as np
w = wave.open(sys.argv[1])
a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
segs, info = m.transcribe(a, language="en")
for s in segs:
    print(f"[{s.start:6.1f}-{s.end:6.1f}] {s.text.strip()}")
