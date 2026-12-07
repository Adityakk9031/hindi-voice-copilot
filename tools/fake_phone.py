"""Pretend to be a phone, for testing the hub without hardware.

  uv run python tools/fake_phone.py head  [--video clip.mp4] [--seconds 30]
  uv run python tools/fake_phone.py wrist [--video clip.mp4]

Without --video it sends a moving test pattern with a few seconds of black frames (to trigger 'blocked').
"""
import argparse
import asyncio
import json
import ssl
import struct
import time

import cv2
import numpy as np
import websockets


def frames(video, w=640, h=480):
    if video:
        cap = cv2.VideoCapture(video)
        while True:
            ok, f = cap.read()
            if not ok:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            yield cv2.resize(f, (w, h))
    i = 0
    while True:
        i += 1
        f = np.zeros((h, w, 3), np.uint8)
        if not (100 <= i % 300 < 160):  # 4 s of black every 20 s
            cv2.rectangle(f, (0, 0), (w, h), (90, 110, 130), -1)
            x = int((np.sin(i / 15) * 0.4 + 0.5) * w)
            cv2.circle(f, (x, h // 2), 60, (40, 200, 240), -1)
            cv2.putText(f, f"frame {i}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        yield f


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("role")
    ap.add_argument("--video")
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--url", default="wss://localhost:8443/ws/phone")
    ap.add_argument("--fps", type=int, default=15)
    ap.add_argument("--talk", help="WAV to 'say' into the mic 0.6 s after the assistant starts speaking (tests barge-in)")
    a = ap.parse_args()
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    async with websockets.connect(a.url, ssl=ctx, max_size=2**24) as ws:
        await ws.send(json.dumps({"type": "hello", "role": a.role}))
        audio_bytes = 0
        talk_pcm = b""
        if a.talk:
            import subprocess
            talk_pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", a.talk, "-f", "s16le", "-ar", "16000",
                                       "-ac", "1", "-"], capture_output=True).stdout
        talk_at = None

        async def reader():
            nonlocal audio_bytes
            async for m in ws:
                if isinstance(m, bytes):
                    nonlocal talk_at
                    if audio_bytes == 0 and talk_pcm and talk_at is None:
                        talk_at = time.time() + 0.6
                    audio_bytes += len(m)
                    continue
                d = json.loads(m)
                if d["type"] == "ping":
                    await ws.send(json.dumps({"type": "pong", "t0": d["t0"], "tp": time.time() * 1000 + 1234.0}))

        rt = asyncio.create_task(reader())
        gen = frames(a.video)
        end = time.time() + a.seconds
        n = 0
        while time.time() < end:
            f = next(gen)
            jpg = cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()
            ts = time.time() * 1000 + 1234.0  # deliberately wrong phone clock: the hub must correct it
            await ws.send(struct.pack("<Bd", 1, ts) + jpg)
            if a.role == "head":
                chunk = int(16000 / a.fps) * 2
                if talk_at and time.time() >= talk_at and talk_pcm:
                    mic, talk_pcm = talk_pcm[:chunk], talk_pcm[chunk:]
                    mic = mic.ljust(chunk, b"\x00")
                    if not talk_pcm:
                        print("fake wearer finished talking")
                else:
                    mic = b"\x00" * chunk
                await ws.send(struct.pack("<Bd", 2, ts) + mic)
            n += 1
            await asyncio.sleep(1 / a.fps)
        rt.cancel()
        print(f"{a.role}: sent {n} frames, received {audio_bytes} bytes of speech audio")


asyncio.run(main())
