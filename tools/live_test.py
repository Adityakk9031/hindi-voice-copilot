"""Live end-to-end test through the real hub: two fake phones stream recorded footage, the "wearer" speaks real
Hindi audio into the head phone's mic, and reacts to what the assistant says (read from the dashboard feed).

    uv run python tools/live_test.py --source sessions/<recorded session> --start 77 --end 93 --voice <dir of .pcm clips>

Everything after the phones is real: hub, clock sync, pixel checks, VAD, barge-in, Speko STT + TTS, OpenAI vision
and understanding, follow-through, labels, recording. The voice clips are 16 kHz PCM16 files named after the
wearer's lines (task, items, done_state, wait, review_no, followup, question, what, next, later).
Room noise is mixed into the mic the whole time.
"""
import argparse
import asyncio
import csv
import json
import random
import ssl
import struct
import time
from pathlib import Path

import cv2
import numpy as np
import websockets

SSL = ssl.create_default_context()
SSL.check_hostname = False
SSL.verify_mode = ssl.CERT_NONE
ROOT = Path(__file__).resolve().parents[1]


def load_frames(src: Path, role: str, a: float, b: float):
    rows = [r for r in csv.DictReader(open(src / f"{role}_frames.csv")) if a <= float(r["t"]) <= b]
    rows.sort(key=lambda r: float(r["t"]))
    return [(src / "frames" / role / f"{int(r['idx']):06d}.jpg").read_bytes() for r in rows]


class Phone:
    def __init__(self, role, url, frames, offset_ms):
        self.role, self.url, self.frames, self.offset = role, url, frames, offset_ms
        self.mode = "normal"          # normal | alt | dark
        self.alt_frames = []
        self.speech = bytearray()     # queued wearer speech (16 kHz PCM16)
        self.play_until = 0.0         # when the assistant audio we received ends
        self.audio_started = []       # times assistant audio began after silence
        self.ws = None

    def now(self):
        return time.time() * 1000 + self.offset

    async def run(self, stop: asyncio.Event):
        async with websockets.connect(self.url, ssl=SSL, max_size=2**24) as ws:
            self.ws = ws
            await ws.send(json.dumps({"type": "hello", "role": self.role}))
            tasks = [asyncio.create_task(self.recv()), asyncio.create_task(self.video(stop))]
            if self.role == "head":
                tasks.append(asyncio.create_task(self.mic(stop)))
            await stop.wait()
            for t in tasks:
                t.cancel()

    async def recv(self):
        async for m in self.ws:
            if isinstance(m, bytes):
                now = time.time()
                if now > self.play_until + 0.3:
                    self.audio_started.append(now)
                self.play_until = max(self.play_until, now) + len(m) / 2 / 24000
            else:
                d = json.loads(m)
                if d["type"] == "ping":
                    await self.ws.send(json.dumps({"type": "pong", "t0": d["t0"], "tp": self.now()}))
                elif d["type"] == "tts_stop":
                    self.play_until = time.time()

    async def video(self, stop):
        i, step, dark = 0, 1, None
        while not stop.is_set():
            t = time.time()
            if self.mode == "dark":
                if dark is None:
                    img = np.random.randint(0, 12, (480, 640, 3), np.uint8)
                    dark = cv2.imencode(".jpg", img)[1].tobytes()
                jpg = dark
            else:
                if self.mode != getattr(self, "_last_mode", None):
                    i, step, self._last_mode = 0, 1, self.mode     # switching clips: start the new one from its top
                src = self.alt_frames if self.mode == "alt" and self.alt_frames else self.frames
                jpg = src[i % len(src)] if self.mode == "alt" else src[i]
                if self.mode != "alt":     # ping-pong through the clip so motion stays natural
                    i += step
                    if i >= len(src) - 1 or i <= 0:
                        step = -step
                        i = max(0, min(i, len(src) - 1))
                else:
                    i += 1
            await self.ws.send(bytes([1]) + struct.pack("<d", self.now()) + jpg)
            await asyncio.sleep(max(0, 1 / 15 - (time.time() - t)))

    async def mic(self, stop):
        n = 640  # 40 ms at 16 kHz
        nxt = time.time()
        while not stop.is_set():
            noise = (np.random.randn(n) * 120).astype(np.int16)     # quiet room hum
            if len(self.speech) >= 2:
                take = bytes(self.speech[:n * 2]); del self.speech[:n * 2]
                s = np.frombuffer(take, np.int16)
                s = np.pad(s, (0, n - len(s)))
                chunk = np.clip(s.astype(np.int32) + noise, -32768, 32767).astype(np.int16)
            else:
                chunk = noise
            await self.ws.send(bytes([2]) + struct.pack("<d", self.now() - 40) + chunk.tobytes())
            nxt += 0.04
            await asyncio.sleep(max(0, nxt - time.time()))

    def say(self, pcm: bytes):
        self.speech += pcm + bytes(16000)   # + 0.5 s of silence so the turn ends


async def main(a):
    src = ROOT / a.source
    wss = a.url.replace("https://", "wss://")
    head = Phone("head", wss + "/ws/phone", load_frames(src, "head", a.start, a.end), 1234.0)
    wrist = Phone("wrist", wss + "/ws/phone", load_frames(src, "wrist", a.start, a.end), -777.0)
    head.alt_frames = load_frames(src, "head", a.noh_start, a.noh_end)       # looking away: no hands in view
    voice = {p.stem: p.read_bytes() for p in Path(a.voice).glob("*.pcm")}
    events, said = [], []
    stop = asyncio.Event()
    log = []

    def note(msg):
        log.append(f"{time.time() - T0:6.1f}  {msg}")
        print(log[-1], flush=True)

    async def dash():
        async with websockets.connect(wss + "/ws/dash", ssl=SSL, max_size=2**24) as ws:
            async for m in ws:
                d = json.loads(m)
                if d.get("type") == "event":
                    events.append(d["event"])
                    e = d["event"]
                    if e["type"] == "assistant":
                        said.append(e)
                        note(f"🤖 [{e['kind']}/{e.get('code')}] {e['text_hi']}  ({e['text_en']})")
                    elif e["type"] in ("wearer",):
                        note(f"   heard: {e['text_hi']}  → {e.get('intent')}")
                    elif e["type"] in ("request_done", "request_failed", "barge_in", "low_confidence", "review",
                                       "task_context", "task_plan", "object_identified", "issue_start"):
                        note(f"   · {e['type']} {e.get('code') or e.get('key') or ''}")

    async def speak(key, wait_quiet=True):
        if wait_quiet:
            await asyncio.sleep(0.6)                     # the assistant's audio starts arriving a moment after its text
            while time.time() < head.play_until + 0.8:
                await asyncio.sleep(0.1)
        note(f"👷 says: {json.loads(Path(a.voice, 'lines.json').read_text())[key]}")
        head.say(voice[key])

    handled = set()

    async def react():
        while not stop.is_set():
            await asyncio.sleep(0.2)
            for i, e in enumerate(said):
                if i in handled:
                    continue
                handled.add(i)
                k, code = e["kind"], e.get("code")
                if k == "question" and code in ("task", "items", "done_state"):
                    asyncio.create_task(speak(code))
                elif k == "question":
                    asyncio.create_task(speak("question"))
                elif k == "review":
                    asyncio.create_task(speak("review_no"))
                elif k == "followup":
                    asyncio.create_task(speak("followup"))
                elif k in ("correction", "repeat", "reminder") and code == "head_no_hands":
                    if not state["barged"] and k == "correction":
                        state["barged"] = True
                        async def barge():
                            await asyncio.sleep(0.9)            # talk over it
                            await speak("wait", wait_quiet=False)
                        asyncio.create_task(barge())
                    elif k in ("repeat", "reminder") or state["barged"]:
                        async def look_down():
                            await asyncio.sleep(2.5)
                            head.mode = "normal"; note("👷 looks down")
                        asyncio.create_task(look_down())
                elif k in ("correction", "reminder") and code == "wrist_blocked":
                    async def uncover():
                        await asyncio.sleep(2.5)
                        wrist.mode = "normal"; note("👷 uncovers wrist camera")
                    asyncio.create_task(uncover())

    state = {"barged": False}
    T0 = time.time()
    phones = [asyncio.create_task(head.run(stop)), asyncio.create_task(wrist.run(stop))]
    dtask = asyncio.create_task(dash())
    await asyncio.sleep(4)
    import httpx
    async with httpx.AsyncClient(verify=False) as cl:
        st = (await cl.get(a.url + "/api/state")).json()
        if sorted(st["phones"]) != ["head", "wrist"]:
            stop.set()
            raise SystemExit(f"phones did not connect: {st['phones']}")
        r = await cl.post(a.url + "/api/start", json={"assistant": True, "label": "live-test"})
        note(f"session start {r.json()}")
        T0 = time.time()
        rtask = asyncio.create_task(react())
        plan = [(60, lambda: (setattr(head, "mode", "alt"), note("👷 looks up at the door"))),
                (130, lambda: (setattr(wrist, "mode", "dark"), note("👷 covers wrist camera"))),
                (170, lambda: asyncio.create_task(speak("what"))),
                (190, lambda: asyncio.create_task(speak("next"))),
                (210, lambda: asyncio.create_task(speak("later"))),
                (222, lambda: (setattr(head, "mode", "alt"), note("👷 looks away while snoozed"))),
                (236, lambda: (setattr(head, "mode", "normal"), note("👷 looks back")))]
        done = set()
        while time.time() - T0 < a.seconds:
            await asyncio.sleep(0.2)
            for i, (t, fn) in enumerate(plan):
                if i not in done and time.time() - T0 >= t:
                    done.add(i); fn()
        r = await cl.post(a.url + "/api/stop", json={})
        note(f"session stop {r.json()}")
    stop.set()
    rtask.cancel(); dtask.cancel()
    await asyncio.sleep(1)
    out = ROOT / "reports" / f"live-test-{time.strftime('%Y%m%d-%H%M%S')}.log"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(log) + "\n")
    print("log:", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://localhost:8443")
    ap.add_argument("--source", default="sessions/20261208-021557-with")
    ap.add_argument("--start", type=float, default=77)
    ap.add_argument("--end", type=float, default=93)
    ap.add_argument("--noh-start", dest="noh_start", type=float, default=0)
    ap.add_argument("--noh-end", dest="noh_end", type=float, default=8)
    ap.add_argument("--voice", default="")
    ap.add_argument("--seconds", type=float, default=250)
    asyncio.run(main(ap.parse_args()))
