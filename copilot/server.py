"""The hub: HTTPS server on the Mac. Phones stream to it, the dashboard watches it.

Phone -> hub (WebSocket /ws/phone):
  text   {"type":"hello","role":"head"|"wrist"|<any new sensor>} , {"type":"pong","t0":..,"tp":..}
  binary [1 byte kind][8 bytes float64 LE phone-clock ms][payload]   kind 1 = JPEG frame, 2 = PCM16 16 kHz mic
Hub -> phone:
  text   {"type":"ping","t0":..} , {"type":"tts_stop"}
  binary PCM16 24 kHz mono assistant speech (head phone only)
"""
import asyncio
import json
import logging
import struct
import time

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response

from . import config
from .clock import ClockSync, now_ms
from .dialogue import Copilot
from .quality import StreamAnalyzer
from .session import Session

log = logging.getLogger("hub")
STATIC = config.ROOT / "static"


class Hub:
    def __init__(self):
        self.session: Session | None = None
        self.phones: dict[str, WebSocket] = {}
        self.clocks: dict[str, ClockSync] = {}
        self.latest: dict[str, bytes] = {}
        self.analyzers: dict[str, StreamAnalyzer] = {}
        self.dash_queues: set[asyncio.Queue] = set()
        self.voice_role = "head"  # which phone has the mic + earphone (normally head; switchable for testing)
        self.copilot = Copilot(self)

    def dash(self, msg: dict):
        for q in list(self.dash_queues):
            if q.qsize() < 200:
                q.put_nowait(msg)

    async def to_head(self, msg: dict):
        """Control message to the voice phone (the one with the earphone – normally head)."""
        ws = self.phones.get(self.voice_role)
        if ws:
            try:
                await ws.send_text(json.dumps(msg))
            except Exception:
                pass

    async def to_head_audio(self, pcm: bytes):
        ws = self.phones.get(self.voice_role)
        if ws:
            try:
                await ws.send_bytes(pcm)
            except Exception:
                pass

    async def send_config(self, role: str):
        ws = self.phones.get(role)
        if ws:
            try:
                await ws.send_text(json.dumps({"type": "config", "w": config.CAPTURE_W, "h": config.CAPTURE_H,
                                               "fps": config.CAPTURE_FPS, "q": config.JPEG_QUALITY,
                                               "mic": role == self.voice_role}))
            except Exception:
                pass

    async def set_voice(self, role: str):
        """Move the mic + earphone to `role` and tell every phone."""
        self.voice_role = role
        log.info("voice phone: %s", role)
        self.dash({"type": "voice_role", "role": role})
        for r in list(self.phones):
            await self.send_config(r)

    def analyzer(self, role: str) -> StreamAnalyzer:
        if role not in self.analyzers:
            self.analyzers[role] = StreamAnalyzer(role, lambda r, m, _img: self.copilot.monitor.add(r, m))
        return self.analyzers[role]

    def clock_report(self) -> dict:
        return {r: {"offset_ms": round(c.offset_ms, 1), "rtt_ms": round(c.rtt_ms, 1),
                    "uncertainty_ms": round(c.uncertainty_ms, 1)} for r, c in self.clocks.items()}


hub = Hub()
app = FastAPI()


@app.on_event("startup")
async def _start():
    asyncio.create_task(hub.copilot.run())


@app.get("/")
async def dashboard():
    return FileResponse(STATIC / "dashboard.html")


@app.get("/phone")
async def phone():
    return FileResponse(STATIC / "phone.html", headers={"Cache-Control": "no-store"})


@app.get("/frame/{role}.jpg")
async def frame(role: str):
    jpg = hub.latest.get(role)
    return Response(jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"}) if jpg else Response(status_code=204)


@app.get("/api/state")
async def state():
    return JSONResponse({"session": hub.session.id if hub.session else None, "phones": list(hub.phones),
                         "clock": hub.clock_report(), "status": hub.copilot.status()})


@app.post("/api/start")
async def start(body: dict):
    if hub.session:
        return JSONResponse({"error": "session already running", "session": hub.session.id}, status_code=409)
    hub.copilot.reset()
    hub.session = Session(assistant_on=bool(body.get("assistant", True)), label=str(body.get("label", ""))[:40])
    hub.session.event({"type": "session_start", "t": 0, "assistant_on": hub.session.assistant_on,
                       "phones": list(hub.phones), "clock": hub.clock_report()})
    hub.dash({"type": "session", "id": hub.session.id})
    return {"session": hub.session.id}


@app.post("/api/stop")
async def stop():
    s = hub.session
    if not s:
        return {"error": "no session"}
    st = hub.copilot.status()
    s.event({"type": "session_end", "t": round(s.t(), 2), "status": st, "clock": hub.clock_report()})
    s.meta["final_status"] = st
    hub.session = None
    s.stop(hub.clock_report())
    hub.dash({"type": "session", "id": None})
    return {"session": s.id, "dir": str(s.dir), "usable": st["usable"]}


@app.websocket("/ws/dash")
async def ws_dash(ws: WebSocket):
    await ws.accept()
    q: asyncio.Queue = asyncio.Queue()
    hub.dash_queues.add(q)
    try:
        while True:
            await ws.send_text(json.dumps(await q.get(), ensure_ascii=False))
    except Exception:
        pass
    finally:
        hub.dash_queues.discard(q)


@app.websocket("/ws/phone")
async def ws_phone(ws: WebSocket):
    await ws.accept()
    role = None
    pinger = None

    async def ping_loop():
        while True:
            await ws.send_text(json.dumps({"type": "ping", "t0": now_ms()}))
            await asyncio.sleep(1.0)

    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("text"):
                d = json.loads(msg["text"])
                if d["type"] == "hello":
                    role = d["role"]
                    if role in hub.phones:
                        try:
                            await hub.phones[role].close()
                        except Exception:
                            pass
                    hub.phones[role] = ws
                    hub.clocks[role] = ClockSync()
                    pinger = asyncio.create_task(ping_loop())
                    log.info("phone connected: %s", role)
                    # voice phone (mic + earphone): a phone that asks for it gets it; head is the default
                    if d.get("voice") or (role == "head" and hub.voice_role not in hub.phones) \
                            or (role != "head" and hub.voice_role == role):
                        await hub.set_voice(role if d.get("voice") else "head")
                    else:
                        await hub.send_config(role)
                    hub.dash({"type": "phones", "phones": list(hub.phones)})
                elif d["type"] == "voice" and role:
                    await hub.set_voice(role if d.get("voice") else ("head" if role != "head" else
                                        next((r for r in hub.phones if r != "head"), "head")))
                elif d["type"] == "pong" and role:
                    hub.clocks[role].add(d["t0"], d["tp"], now_ms())
                elif d["type"] == "log":
                    log.info("[%s] %s", role, d.get("msg"))
            elif msg.get("bytes") and role:
                b = msg["bytes"]
                kind = b[0]
                phone_ms = struct.unpack("<d", b[1:9])[0]
                hub_ms = hub.clocks[role].to_hub(phone_ms)
                payload = b[9:]
                if kind == 1:
                    hub.latest[role] = payload
                    hub.analyzer(role).submit(payload, hub_ms)
                    if hub.session:
                        hub.session.frame(role, payload, hub_ms, phone_ms)
                elif kind == 2:
                    if role != hub.voice_role:
                        continue  # only the voice phone's mic is used
                    if hub.session:
                        hub.session.mic(payload, hub_ms)
                    await hub.copilot.mic(payload)
    except WebSocketDisconnect:
        pass
    finally:
        if pinger:
            pinger.cancel()
        if role and hub.phones.get(role) is ws:
            del hub.phones[role]
            hub.dash({"type": "phones", "phones": list(hub.phones)})
            if hub.session:
                hub.session.event({"type": "phone_disconnected", "role": role, "t": round(hub.session.t(), 2)})
            log.info("phone disconnected: %s", role)
