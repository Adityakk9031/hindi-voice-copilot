"""One recording session on disk: frames + timestamps per camera, mic audio, quality, events.

sessions/<id>/
  frames/<role>/000001.jpg      every received frame, untouched
  <role>_frames.csv            idx, t (session seconds, hub clock), hub_ms, phone_ms
  <role>.mp4                   built at stop from the exact timestamps (variable frame rate)
  mic.wav, mic_chunks.csv      wearer microphone (head phone)
  assistant.wav                what the assistant said into the earphone, placed at the right time
                               (cut where the wearer interrupted it)
  quality.csv                  one row per second per camera
  events.jsonl                 everything said, heard, noticed and verified
  meta.json                    settings, clock offsets, assistant on/off
"""
import csv
import json
import queue
import subprocess
import threading
import time
from pathlib import Path

from . import config


class StreamRecorder:
    """Writes JPEG frames on a background thread so the network loop never blocks."""

    def __init__(self, sdir: Path, role: str, t0_ms: float):
        self.role, self.t0_ms = role, t0_ms
        self.fdir = sdir / "frames" / role
        self.fdir.mkdir(parents=True, exist_ok=True)
        self.csv_path = sdir / f"{role}_frames.csv"
        self.mp4_path = sdir / f"{role}.mp4"
        self.q: queue.Queue = queue.Queue(maxsize=600)
        self.n = 0
        self.dropped = 0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def add(self, jpeg: bytes, hub_ms: float, phone_ms: float):
        try:
            self.q.put_nowait((jpeg, hub_ms, phone_ms))
        except queue.Full:
            self.dropped += 1

    def _run(self):
        with open(self.csv_path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["idx", "t", "hub_ms", "phone_ms"])
            while True:
                item = self.q.get()
                if item is None:
                    break
                jpeg, hub_ms, phone_ms = item
                self.n += 1
                (self.fdir / f"{self.n:06d}.jpg").write_bytes(jpeg)
                w.writerow([self.n, f"{(hub_ms - self.t0_ms) / 1000:.4f}", f"{hub_ms:.1f}", f"{phone_ms:.1f}"])
                if self.n % 30 == 0:
                    f.flush()

    def close(self):
        self.q.put(None)
        self.thread.join(timeout=30)

    def build_mp4(self):
        """Variable-frame-rate MP4 whose frame times match the recorded timestamps exactly."""
        rows = sorted(csv.DictReader(open(self.csv_path)), key=lambda r: float(r["t"]))  # JPEG encode can reorder
        if len(rows) < 2:
            return
        lst = self.fdir.parent / f"{self.role}_concat.txt"
        with open(lst, "w") as f:
            for a, b in zip(rows, rows[1:]):
                f.write(f"file '{self.role}/{int(a['idx']):06d}.jpg'\nduration {max(float(b['t']) - float(a['t']), 0.001):.4f}\n")
            f.write(f"file '{self.role}/{int(rows[-1]['idx']):06d}.jpg'\n")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-fps_mode", "vfr", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", str(self.mp4_path)], check=False)


class Session:
    def __init__(self, assistant_on: bool, label: str = ""):
        self.t0_ms = time.time() * 1000
        stamp = time.strftime("%Y%m%d-%H%M%S")
        import re
        label = re.sub(r"[^a-zA-Z0-9_-]+", "-", label).strip("-").lower()   # no spaces in folder names
        self.id = f"{stamp}-{'with' if assistant_on else 'without'}{('-' + label) if label else ''}"
        self.dir = config.SESSIONS_DIR / self.id
        self.dir.mkdir(parents=True)
        self.assistant_on = assistant_on
        self.recorders: dict[str, StreamRecorder] = {}
        self._lock = threading.Lock()
        self.events_f = open(self.dir / "events.jsonl", "a", encoding="utf-8")
        self.mic_f = open(self.dir / "mic.pcm", "wb")
        self.mic_csv = csv.writer(open(self.dir / "mic_chunks.csv", "w", newline=""))
        self.mic_csv.writerow(["t", "bytes_before"])
        self.mic_bytes = 0
        self.say_chunks: list[tuple[float, bytes]] = []   # (session t when sent to the phone, PCM16 24 kHz)
        self.say_cuts: list[float] = []                    # session t of each barge-in / stop
        self.quality_f = open(self.dir / "quality.csv", "w", newline="")
        self.quality_w = None
        self.meta = {"id": self.id, "assistant_on": assistant_on, "t0_ms": self.t0_ms,
                     "capture": [config.CAPTURE_W, config.CAPTURE_H, config.CAPTURE_FPS],
                     "vision_model": config.VISION_MODEL, "clock": {}}

    def t(self, hub_ms: float | None = None) -> float:
        """Session time in seconds on the hub clock."""
        return ((hub_ms if hub_ms is not None else time.time() * 1000) - self.t0_ms) / 1000

    def frame(self, role: str, jpeg: bytes, hub_ms: float, phone_ms: float):
        rec = self.recorders.get(role)
        if rec is None:
            rec = self.recorders[role] = StreamRecorder(self.dir, role, self.t0_ms)
        rec.add(jpeg, hub_ms, phone_ms)

    def mic(self, pcm: bytes, hub_ms: float):
        self.mic_csv.writerow([f"{self.t(hub_ms):.4f}", self.mic_bytes])
        self.mic_f.write(pcm)
        self.mic_bytes += len(pcm)

    def assistant_audio(self, pcm: bytes):
        # streamed TTS chunks can split a 16-bit sample in two – keep the odd byte for the next chunk
        pcm = getattr(self, "_say_carry", b"") + pcm
        self._say_carry = pcm[len(pcm) // 2 * 2:]
        pcm = pcm[:len(pcm) // 2 * 2]
        if pcm:
            self.say_chunks.append((self.t(), pcm))

    def assistant_cut(self):
        self.say_cuts.append(self.t())

    def _build_assistant_wav(self):
        """Rebuild what the earphone played: chunks play back-to-back from when they arrive, and stop at a cut."""
        import numpy as np
        import wave
        if not self.say_chunks:
            return
        rate = config.TTS_RATE
        total = int((self.meta["duration_s"] + 5) * rate)
        out = np.zeros(total, np.int16)
        play = 0.0
        cuts = sorted(self.say_cuts)
        for t, pcm in self.say_chunks:
            a = np.frombuffer(pcm, np.int16)
            if t > play + 0.25:          # a new utterance (not the continuation of the previous one)
                play = t
            start, end = play, play + len(a) / rate
            cut = next((c for c in cuts if start - 0.05 <= c < end), None)
            if cut is not None:
                a = a[:max(0, int((cut - start) * rate))]
            i = int(start * rate)
            a = a[:max(0, total - i)]
            out[i:i + len(a)] = a
            play = end if cut is None else cut
        with wave.open(str(self.dir / "assistant.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(out.tobytes())

    def quality(self, row: dict):
        if self.quality_w is None:
            self.quality_w = csv.DictWriter(self.quality_f, fieldnames=list(row.keys()))
            self.quality_w.writeheader()
        self.quality_w.writerow(row)
        self.quality_f.flush()

    def event(self, ev: dict):
        with self._lock:
            self.events_f.write(json.dumps(ev, ensure_ascii=False) + "\n")
            self.events_f.flush()

    def stop(self, clocks: dict):
        self.meta["clock"] = clocks
        self.meta["duration_s"] = self.t()
        for r in self.recorders.values():
            r.close()
        self.meta["frames"] = {k: {"n": r.n, "dropped_on_disk": r.dropped} for k, r in self.recorders.items()}
        self.events_f.close()
        self.quality_f.close()
        self.mic_f.close()
        (self.dir / "meta.json").write_text(json.dumps(self.meta, indent=2))

        def finish():
            for r in self.recorders.values():
                r.build_mp4()
            if self.mic_bytes:
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(config.MIC_RATE),
                                "-ac", "1", "-i", str(self.dir / "mic.pcm"), str(self.dir / "mic.wav")], check=False)
                (self.dir / "mic.pcm").unlink(missing_ok=True)
            self._build_assistant_wav()
        threading.Thread(target=finish, daemon=True).start()
