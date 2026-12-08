"""Ears and mouth: voice-activity detection on the Mac, Speko streaming STT and TTS (Hindi).

Speko has no speech-start/stop events, so the Mac decides when the wearer is talking
(webrtcvad). That drives three things: what audio is sent to STT, when a turn ends
(input.commit) and barge-in (stop the assistant the moment the wearer speaks).
"""
import asyncio
import hashlib
import json
import logging
import uuid
from collections import deque

import webrtcvad
import websockets

from . import config

log = logging.getLogger("voice")
FRAME_BYTES = int(config.MIC_RATE * 0.02) * 2  # 20 ms of PCM16


class VAD:
    def __init__(self):
        self.vad = webrtcvad.Vad(config.VAD_AGGRESSIVENESS)
        self.buf = b""
        self.preroll: deque[bytes] = deque(maxlen=15)  # 300 ms kept so the first syllable isn't lost
        self.in_speech = False
        self.voiced_ms = 0
        self.silence_ms = 0

    def feed(self, pcm: bytes):
        """Yields ("start", audio) / ("audio", audio) / ("end", b"") / ("voiced", ms) events."""
        self.buf += pcm
        while len(self.buf) >= FRAME_BYTES:
            fr, self.buf = self.buf[:FRAME_BYTES], self.buf[FRAME_BYTES:]
            voiced = self.vad.is_speech(fr, config.MIC_RATE)
            if not self.in_speech:
                self.preroll.append(fr)
                self.voiced_ms = self.voiced_ms + 20 if voiced else max(0, self.voiced_ms - 20)
                if voiced:
                    yield "voiced", self.voiced_ms
                if self.voiced_ms >= config.SPEECH_START_MS:
                    self.in_speech, self.silence_ms = True, 0
                    yield "start", b"".join(self.preroll)
                    self.preroll.clear()
            else:
                yield "audio", fr
                if voiced:
                    self.silence_ms = 0
                    self.voiced_ms += 20
                    yield "voiced", self.voiced_ms
                else:
                    self.silence_ms += 20
                    if self.silence_ms >= config.SPEECH_END_MS:
                        self.in_speech, self.voiced_ms = False, 0
                        yield "end", b""


def _routing(provider: str, model: str) -> dict:
    if provider and model:
        return {"mode": "explicit", "provider": provider, "model": model}
    return {"mode": "auto", "objective": "latency"}


class SpekoSTT:
    """Persistent streaming STT socket. Audio is only sent while the wearer is speaking."""

    def __init__(self, on_partial, on_final):
        self.on_partial, self.on_final = on_partial, on_final
        self.ws = None
        self.reader = None
        self.parts: list[str] = []
        self.pending_commit: str | None = None
        self.commit_done = asyncio.Event()
        self.route = ""
        self.last_error = ""

    async def connect(self):
        if self.ws is not None:
            return
        self.ws = await websockets.connect(
            f"{config.SPEKO_ROUTER}/v1/stt/stream", max_size=2**22, ping_interval=20,
            additional_headers={"Authorization": f"Bearer {config.SPEKO_API_KEY}",
                                "Idempotency-Key": str(uuid.uuid4())})
        await self.ws.send(json.dumps({
            "type": "session.configure", "routing": _routing(config.STT_PROVIDER, config.STT_MODEL),
            "audio": {"encoding": "pcm_s16le", "sample_rate_hz": config.MIC_RATE, "channels": 1},
            "language": config.STT_LANGUAGE}))
        self.reader = asyncio.create_task(self._read())

    async def _read(self):
        try:
            async for msg in self.ws:
                if isinstance(msg, bytes):
                    continue
                ev = json.loads(msg)
                typ = ev.get("type")
                if typ == "session.ready":
                    self.route = json.dumps({k: v for k, v in ev.items() if k != "type"})[:300]
                    log.info("STT ready %s", self.route)
                elif typ == "transcript.delta":
                    await self.on_partial(" ".join(self.parts + [ev.get("text", "")]))
                elif typ == "transcript.final":
                    if ev.get("text"):
                        self.parts.append(ev["text"])
                    if self.pending_commit and ev.get("commit_id") == self.pending_commit:
                        self.commit_done.set()
                elif typ == "error":
                    self.last_error = json.dumps(ev)[:300]
                    log.warning("STT error %s", self.last_error)
                elif typ == "session.closed":
                    break
        except Exception as e:
            self.last_error = f"{type(e).__name__}: {e}"
        finally:
            self.ws = None
            self.commit_done.set()

    async def audio(self, pcm: bytes):
        try:
            await self.connect()
            await self.ws.send(pcm)
        except Exception as e:
            self.last_error = f"{type(e).__name__}: {e}"
            self.ws = None

    async def end_turn(self):
        """Wearer stopped talking: commit and hand over the full utterance."""
        if self.ws is None:
            text, self.parts = " ".join(self.parts).strip(), []
            if text:
                await self.on_final(text)
            return
        cid = uuid.uuid4().hex[:16]
        self.pending_commit = cid
        self.commit_done.clear()
        try:
            await self.ws.send(json.dumps({"type": "input.commit", "commit_id": cid}))
            await asyncio.wait_for(self.commit_done.wait(), timeout=4)
        except Exception:
            pass
        self.pending_commit = None
        text, self.parts = " ".join(self.parts).strip(), []
        if text:
            await self.on_final(text)


class SpekoTTS:
    """Persistent streaming TTS socket. speak() streams PCM chunks to `on_audio`; cancel() stops instantly."""

    def __init__(self, on_audio):
        self.on_audio = on_audio
        self.ws = None
        self.reader = None
        self.active = False
        self.done = asyncio.Event()
        self.collect: bytearray | None = None
        self.explicit = True
        self.last_error = ""
        self.lock = asyncio.Lock()

    async def connect(self):
        if self.ws is not None:
            return
        self.ws = await websockets.connect(
            f"{config.SPEKO_ROUTER}/v1/tts/stream", max_size=2**24, ping_interval=20,
            additional_headers={"Authorization": f"Bearer {config.SPEKO_API_KEY}",
                                "Idempotency-Key": str(uuid.uuid4())})
        cfg = {"type": "session.configure",
               "routing": _routing(config.TTS_PROVIDER, config.TTS_MODEL) if self.explicit else _routing("", ""),
               "audio": {"encoding": "pcm_s16le", "sample_rate_hz": config.TTS_RATE, "channels": 1},
               "language": config.TTS_LANGUAGE}
        if self.explicit and config.TTS_VOICE:
            cfg["voice"] = config.TTS_VOICE
        await self.ws.send(json.dumps(cfg))
        self.reader = asyncio.create_task(self._read())

    async def _read(self):
        try:
            async for msg in self.ws:
                if isinstance(msg, bytes):
                    if self.collect is not None:
                        self.collect.extend(msg)
                    elif self.active:
                        await self.on_audio(msg)
                    continue
                ev = json.loads(msg)
                typ = ev.get("type")
                if typ == "utterance.done":
                    self.done.set()
                elif typ == "error":
                    self.last_error = json.dumps(ev)[:300]
                    log.warning("TTS error %s", self.last_error)
                    if self.explicit and "rout" in self.last_error.lower():
                        self.explicit = False  # pinned voice/provider rejected → fall back to auto routing
                    self.done.set()
                elif typ == "session.closed":
                    break
        except Exception as e:
            self.last_error = f"{type(e).__name__}: {e}"
        finally:
            self.ws = None
            self.done.set()

    async def _utter(self, text: str, timeout: float):
        await self.connect()
        self.done.clear()
        await self.ws.send(json.dumps({"type": "input.append", "text": text}))
        await self.ws.send(json.dumps({"type": "input.commit"}))
        await asyncio.wait_for(self.done.wait(), timeout=timeout)

    async def speak(self, text: str):
        async with self.lock:
            self.active = True
            try:
                for attempt in (1, 2):   # a dropped socket gets one fresh retry, so the line isn't lost
                    try:
                        await self._utter(text, 15)
                        break
                    except asyncio.CancelledError:
                        raise
                    except Exception as e:
                        self.last_error = f"{type(e).__name__}: {e}"
                        log.warning("TTS attempt %d failed: %s", attempt, self.last_error)
                        if self.ws is not None:
                            try:
                                await self.ws.close()
                            except Exception:
                                pass
                        self.ws = None
                        if not self.active:
                            break        # cancelled by a barge-in meanwhile
            finally:
                self.active = False

    async def cancel(self):
        if self.active and self.ws is not None:
            self.active = False
            try:
                await self.ws.send(json.dumps({"type": "input.cancel"}))
            except Exception:
                pass

    async def synth_bytes(self, text: str) -> bytes:
        """Whole utterance as PCM bytes (used to pre-render the fixed Hindi phrases once)."""
        async with self.lock:
            self.collect = bytearray()
            try:
                await self._utter(text, 20)
                return bytes(self.collect)
            except Exception as e:
                self.last_error = f"{type(e).__name__}: {e}"
                return b""
            finally:
                self.collect = None


def cache_path(text: str):
    h = hashlib.sha1(f"{config.TTS_PROVIDER}|{config.TTS_MODEL}|{config.TTS_VOICE}|{text}".encode()).hexdigest()[:16]
    return config.CACHE_DIR / "tts" / f"{h}.pcm"
