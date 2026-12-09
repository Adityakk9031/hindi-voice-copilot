"""Build the demo videos from real recorded sessions.

Every clip shows the two synced cameras (head | wrist), plays the real audio (the wearer's mic + the assistant's
voice) and shows what was said and what the assistant did as captions. Hindi text is drawn by headless Chrome
(this ffmpeg has no text filters and Pillow has no Devanagari shaping), everything else with OpenCV.

    uv run python tools/demo_video.py with|without|explain|all
Output: deliverables/videos/*.mp4
"""
from __future__ import annotations

import bisect
import csv
import html
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SESS = ROOT / "sessions"
OUT = ROOT / "deliverables" / "videos"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
W, H, FPS, SR = 1280, 720, 15, 24000
TOP, CAM_H, CAP_Y = 56, 480, 536          # top bar 0–56, cameras 56–536, captions 536–720
FONT = "'Kohinoor Devanagari','Devanagari Sangam MN','Helvetica Neue',Arial,sans-serif"
TMP = Path(tempfile.mkdtemp(prefix="demo_"))


# ------------------------------------------------------------------ text drawing (Chrome)
def render_html(blocks: list[str], w: int, h: int, css: str = "") -> list[np.ndarray]:
    """Render many same-size HTML blocks in one Chrome screenshot per sheet, return BGR images."""
    out: list[np.ndarray] = []
    per = max(1, 15000 // h)
    for s in range(0, len(blocks), per):
        part = blocks[s:s + per]
        body = "".join(f'<div class="b" style="width:{w}px;height:{h}px;overflow:hidden;position:relative">{b}</div>'
                       for b in part)
        page = TMP / f"sheet{s}.html"
        page.write_text(f"<html><head><meta charset='utf-8'><style>body{{margin:0;font-family:{FONT};"
                        f"background:#111;color:#fff}} {css}</style></head><body>{body}</body></html>", encoding="utf-8")
        png = TMP / f"sheet{s}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        f"--window-size={w},{h * len(part)}", f"--screenshot={png}", page.as_uri()],
                       capture_output=True, timeout=120)
        img = cv2.imread(str(png))
        for i in range(len(part)):
            out.append(img[i * h:(i + 1) * h].copy())
    return out


CAP_CSS = """
.cap{position:absolute;inset:0;padding:8px 18px;background:#14161b}
.row{font-size:25px;line-height:1.25;margin:2px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.en{font-size:17px;color:#aab;margin:0 0 4px 38px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.a{color:#7cc4ff}.w{color:#ffc061}
.badge{position:absolute;left:18px;right:18px;bottom:8px;font-size:20px;padding:5px 12px;border-radius:6px;
       white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.red{background:#8e1f1f}.green{background:#1d6b35}.blue{background:#1f4f8e}.gray{background:#3a3d44}.amber{background:#8a5a00}
.top{position:absolute;inset:0;background:#0b0c10;padding:10px 18px;font-size:26px;font-weight:600}
.top span{color:#8fd18f}
"""


def esc(s) -> str:
    return html.escape(str(s or ""))


def caption_html(a, w, badge) -> str:
    x = '<div class="cap">'
    if a:
        x += f'<div class="row a">🤖 {esc(a[0])}</div><div class="en">{esc(a[1])}</div>'
    if w:
        x += f'<div class="row w">👷 {esc(w[0])}</div><div class="en">{esc(w[1])}</div>'
    if badge:
        x += f'<div class="badge {badge[0]}">{esc(badge[1])}</div>'
    return x + "</div>"


# ------------------------------------------------------------------ English for the wearer's Hindi
TR_FILE = ROOT / "deliverables" / "translations.json"
TR: dict[str, str] = json.loads(TR_FILE.read_text()) if TR_FILE.exists() else {}


def translate_all(lines: list[str]):
    """One-time translation of transcript lines that have no English yet (cached in deliverables/)."""
    todo = sorted({l for l in lines if l and l not in TR})
    if not todo:
        return
    import asyncio
    sys.path.insert(0, str(ROOT))
    from copilot.brain import Brain

    async def go():
        b = Brain()
        for i in range(0, len(todo), 25):
            part = todo[i:i + 25]
            res, _ = await b._chat("gpt-6-luna", [
                {"role": "system", "content": "Translate each Hindi line (speech-to-text from a worker folding clothes) "
                                              "into short natural English. Reply JSON {\"t\": [english, ...]} in the same order."},
                {"role": "user", "content": json.dumps(part, ensure_ascii=False)}], max_tokens=2000)
            for h, e in zip(part, (res or {}).get("t", [])):
                TR[h] = e
    asyncio.run(go())
    TR_FILE.parent.mkdir(parents=True, exist_ok=True)
    TR_FILE.write_text(json.dumps(TR, ensure_ascii=False, indent=1))


# ------------------------------------------------------------------ sessions
class Session:
    def __init__(self, sid: str):
        self.sid = sid
        self.dir = SESS / sid
        self.events = [json.loads(l) for l in open(self.dir / "events.jsonl")]
        self.on = any(e["type"] == "session_start" and e.get("assistant_on") for e in self.events)
        self.frames = {}
        for role in ("head", "wrist"):
            p = self.dir / f"{role}_frames.csv"
            if p.exists():
                rows = list(csv.DictReader(open(p)))
                self.frames[role] = ([float(r["t"]) for r in rows],
                                     [self.dir / "frames" / role / f"{int(r['idx']):06d}.jpg" for r in rows])
        self._cache = {}
        self.audio = self._mix()
        self.quality = list(csv.DictReader(open(self.dir / "quality.csv"))) if (self.dir / "quality.csv").exists() else []

    def frame(self, role: str, t: float) -> np.ndarray:
        blank = np.zeros((CAM_H, 640, 3), np.uint8)
        if role not in self.frames:
            return blank
        ts, paths = self.frames[role]
        i = bisect.bisect_right(ts, t) - 1
        if i < 0:
            return blank
        key = (role, i)
        if key not in self._cache:
            if len(self._cache) > 64:
                self._cache.clear()
            img = cv2.imread(str(paths[i]))
            self._cache[key] = cv2.resize(img, (640, CAM_H)) if img is not None else blank
        return self._cache[key]

    def _read(self, name: str, rate: int) -> np.ndarray | None:
        p = self.dir / name
        if not p.exists():
            return None
        wav = TMP / f"{self.sid}_{name}"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(p), "-ac", "1", "-ar", str(rate), str(wav)])
        with wave.open(str(wav)) as w:
            return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768

    def _mix(self) -> np.ndarray:
        """Wearer mic + assistant voice on the session clock (t=0 at Start), 24 kHz mono."""
        mic = self._read("mic.wav", SR)
        ast = self._read("assistant.wav", SR)
        n = max(len(mic) if mic is not None else 0, len(ast) if ast is not None else 0) + SR * 2
        mix = np.zeros(n, np.float32)
        if mic is not None:
            off = 0.0
            mc = self.dir / "mic_chunks.csv"
            if mc.exists():
                first = next(csv.DictReader(open(mc)), None)
                off = float(first["t"]) if first else 0.0
            k = int(round(off * SR))
            mic = mic * 2.2      # the head mic is quiet; the room noise is already suppressed on the phone
            if k >= 0:
                mix[k:k + len(mic)] += mic[: n - k]
            else:
                mix[: len(mic) + k] += mic[-k:]
        if ast is not None:
            mix[: len(ast)] += ast * 1.3
        return np.tanh(mix)        # soft limit: no harsh clipping when both talk at once

    def audio_seg(self, a: float, b: float) -> np.ndarray:
        x = self.audio[int(a * SR):int(b * SR)]
        need = int(round((b - a) * SR))
        return np.pad(x, (0, max(0, need - len(x))))

    # ---- what to show as captions at time t
    def caption_state(self, t: float):
        a = w = badge = None
        for e in self.events:
            et = e.get("t", 0)
            ty = e["type"]
            if et > t:
                continue
            if ty == "assistant":
                hold = max(4.5, len(e.get("text_hi", "")) * 0.09 + 2.5)
                if t < et + hold:
                    tag = {"correction": "fix", "reminder": "reminder", "question": "question", "review": "LOW-CONFIDENCE CHECK",
                           "followup": "FOLLOW-UP", "reply": "answer", "ack": "", "repeat": "repeat", "snooze_ack": "",
                           "warning": "warning"}.get(e.get("kind"), "")
                    a = (e.get("text_hi", ""), (f"[{tag}] " if tag else "") + (e.get("text_en") or ""))
            elif ty == "wearer" and e.get("text_hi"):
                if t < (e.get("t_end") or et) + 4:
                    en = TR.get(e["text_hi"]) or e.get("text_en") or ""
                    intent = e.get("intent") or ""
                    w = (e["text_hi"], (f"[{intent}] " if intent else "") + en)
            if ty == "low_confidence" and t < et + 8:
                badge = ("red", f"⚠ LOW CONFIDENCE {e.get('step_confidence')} · {e.get('code', '').replace('_', ' ')} · "
                                f"{e.get('what_en', '')} · span {e['video_span'][0]:.0f}–{e['video_span'][1]:.0f} s")
            elif ty == "review" and e.get("request_id") and t < et + 10:
                badge = ("green", f"✔ SAVED · verdict: {e.get('verdict')} · right way: {e.get('correct_way') or '–'} · "
                                  f"{len(e.get('statements', []))} exact statements · {e.get('confidence')}")
            elif ty == "review_more" and t < et + 6 and len(str(e.get("correct_way", "")).split()) >= 3:
                badge = ("green", f"✔ added to the review: {e.get('correct_way')}")
            elif ty == "object_identified" and t < et + 6:
                o = e.get("object", {})
                badge = ("blue", f"🔎 object identified (fresh high-detail look): {o.get('name')} · {o.get('colour', '')} · "
                                 f"{o.get('state', '')}")
            elif ty == "request_done" and t < et + 4:
                badge = ("green", f"✔ fixed and verified from the cameras: {e.get('code', '').replace('_', ' ')} "
                                  f"({e.get('seconds_to_outcome')} s)")
            elif ty == "barge_in" and t < et + 4:
                badge = ("amber", "✋ wearer talked over the assistant → it stopped at once (barge-in)")
            elif ty == "task_context" and t < et + 5:
                badge = ("blue", f"📝 task context saved · {e.get('key')}: {e.get('value_en')}")
            elif ty == "task_plan" and t < et + 4:
                badge = ("blue", "📋 expectations for this task built from the wearer's own answers")
        if not self.on:
            badge = self.problem_badge(t)
        return a, w, badge

    def problem_badge(self, t: float):
        """Without the assistant: show what the pixel checks saw – nobody told the wearer."""
        rows = [r for r in self.quality if abs(float(r["t"]) - t) < 0.6]
        msgs = []
        for r in rows:
            if r["role"] == "head" and float(r["hands"]) < 0.2:
                msgs.append("hands NOT in the head camera")
            if r["role"] == "wrist" and float(r["blocked"]) > 0.7:
                msgs.append("wrist camera blocked")
            if r["role"] == "wrist" and float(r["usable"]) < 0.2:
                msgs.append("wrist view not usable (blur)")
        if msgs:
            return ("red", "⚠ " + " · ".join(msgs) + " — nobody tells the wearer")
        return ("gray", "recording… (no assistant)")


# ------------------------------------------------------------------ composing
class Composer:
    def __init__(self, path: Path):
        self.path = path
        self.vtmp = TMP / (path.stem + "_v.mp4")
        self.ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                    "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                                    "-crf", "22", "-pix_fmt", "yuv420p", str(self.vtmp)], stdin=subprocess.PIPE)
        self.audio: list[np.ndarray] = []
        self.n = 0
        self.chapters: list[tuple[float, str]] = []

    @property
    def t(self) -> float:
        return self.n / FPS

    def _put(self, img):
        self.ff.stdin.write(img.tobytes())
        self.n += 1

    def still(self, img: np.ndarray, seconds: float, audio: np.ndarray | None = None):
        if audio is not None:
            seconds = max(seconds, len(audio) / SR + 0.6)
        k = int(round(seconds * FPS))
        a = np.zeros(int(round(k / FPS * SR)), np.float32)
        if audio is not None:
            a[: len(audio)] = audio[: len(a)]
        for _ in range(k):
            self._put(img)
        self.audio.append(a)

    def clip(self, s: Session, a: float, b: float, title: str):
        self.chapters.append((self.t, title))
        states, keys = {}, []
        k = int(round((b - a) * FPS))
        for i in range(k):
            st = s.caption_state(a + i / FPS)
            keys.append(st)
            states.setdefault(st, None)
        uniq = list(states)
        imgs = render_html([caption_html(*u) for u in uniq], W, H - CAP_Y, CAP_CSS)
        cap = dict(zip(uniq, imgs))
        top = render_html([f'<div class="top">{esc(title)}</div>'], W, TOP, CAP_CSS)[0]
        label = "WITH assistant" if s.on else "WITHOUT assistant"
        for i in range(k):
            t = a + i / FPS
            img = np.zeros((H, W, 3), np.uint8)
            img[:TOP] = top
            img[TOP:TOP + CAM_H, :640] = s.frame("head", t)
            img[TOP:TOP + CAM_H, 640:] = s.frame("wrist", t)
            img[CAP_Y:] = cap[keys[i]]
            stamp = f"{label} | session {s.sid} | t = {int(t // 60):02d}:{t % 60:04.1f}"
            for x, y, txt, col in ((6, TOP + 4, "HEAD camera", (255, 255, 255)),
                                   (646, TOP + 4, "WRIST camera (under the right wrist)", (255, 255, 255)),
                                   (6, CAP_Y - 30, stamp, (120, 255, 120) if s.on else (120, 170, 255))):
                (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                img[y:y + th + 12, x:x + tw + 12] = (img[y:y + th + 12, x:x + tw + 12] * 0.25).astype(np.uint8)
                cv2.putText(img, txt, (x + 6, y + th + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 1, cv2.LINE_AA)
            self._put(img)
        seg = s.audio_seg(a, a + k / FPS)
        # short fades so cuts don't click
        f = min(len(seg) // 2, int(0.05 * SR))
        if f:
            seg[:f] *= np.linspace(0, 1, f)
            seg[-f:] *= np.linspace(1, 0, f)
        self.audio.append(seg)

    def finish(self):
        self.ff.stdin.close()
        self.ff.wait()
        audio = np.concatenate(self.audio) if self.audio else np.zeros(1, np.float32)
        wav = TMP / (self.path.stem + ".wav")
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(self.vtmp), "-i", str(wav), "-c:v", "copy",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(self.path)], check=True)
        print(f"{self.path}  {self.t:.0f} s")
        for t, c in self.chapters:
            print(f"  {int(t // 60)}:{int(t % 60):02d}  {c}")


# ------------------------------------------------------------------ slides + narration
SLIDE_CSS = """
.s{position:absolute;inset:0;padding:46px 64px;background:linear-gradient(135deg,#0f1420,#1b2436);color:#eef}
h1{font-size:46px;margin:0 0 18px;color:#fff} h2{font-size:24px;color:#8fc3ff;margin:0 0 22px;font-weight:500}
li,p{font-size:25px;line-height:1.45;margin:6px 0} ul{margin:0;padding-left:30px}
.k{color:#ffc061}.g{color:#8fd18f}.r{color:#ff8a8a}.small{font-size:19px;color:#aab}
table{border-collapse:collapse;font-size:21px;width:100%} td,th{border-bottom:1px solid #334;padding:6px 10px;text-align:left}
th{color:#8fc3ff;font-weight:500}
.box{display:inline-block;border:2px solid #4a6fa5;border-radius:10px;padding:10px 16px;margin:6px;font-size:22px;background:#16203a}
.arrow{font-size:30px;color:#8fc3ff;margin:0 4px}
pre{font-size:15px;background:#0b0e16;padding:12px;border-radius:8px;white-space:pre-wrap;color:#cde}
"""


def slides(htmls: list[str]) -> list[np.ndarray]:
    return render_html([f'<div class="s">{h}</div>' for h in htmls], W, H, SLIDE_CSS)


def narrate(text: str, voice: str = "Samantha", rate: int = 165) -> np.ndarray:
    aiff = TMP / f"n{abs(hash(text))}.aiff"
    wav = aiff.with_suffix(".wav")
    subprocess.run(["say", "-v", voice, "-r", str(rate), "-o", str(aiff), text], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(aiff), "-ac", "1", "-ar", str(SR), str(wav)], check=True)
    with wave.open(str(wav)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768 * 0.9


def card(c: Composer, html_body: str, speech: str, min_s: float = 3.0):
    img = slides([html_body])[0]
    c.still(img, min_s, narrate(speech) if speech else None)


# ------------------------------------------------------------------ the three videos
def title_html(title: str, sub: str, extra: str = "") -> str:
    return f'<div style="margin-top:170px"><h1 style="font-size:54px">{title}</h1><h2 style="font-size:28px">{sub}</h2>{extra}</div>'


def chapter_html(n: str, title: str, lines: list[str]) -> str:
    lis = "".join(f"<li>{l}</li>" for l in lines)
    return f'<div style="margin-top:110px"><h2>{n}</h2><h1>{title}</h1><ul>{lis}</ul></div>'


def transcript_lines(sessions: list[Session]) -> list[str]:
    return [e["text_hi"] for s in sessions for e in s.events if e["type"] == "wearer" and e.get("text_hi")]


def build_with():
    S = {k: Session(k) for k in ("20261209-092430-with", "20261208-232902-with", "20261208-230520-with",
                                 "20261208-113813-with")}
    translate_all(transcript_lines(list(S.values())))
    c = Composer(OUT / "2_with_assistant.mp4")
    card(c, title_html("WITH the assistant", "Real recordings · two synced phones (head + wrist) · Hindi voice co-pilot",
                       "<p class='small'>Unedited segments from 4 real sessions (8–9 Dec 2026). You hear the wearer's mic "
                       "and the assistant's voice exactly as recorded. Captions = what each side said + what was saved.</p>"),
         "With the assistant. These are real recordings, unedited segments, with the original sound of the wearer and the assistant.")
    plan = [
        ("20261209-092430-with", 2, 56, "1 · Start: fixes the camera, then asks 3 opening questions",
         ["Hands not in the head camera → asks to lower the head → verified → 'great'",
          "Asks: what task? which things? where do things go when done?",
          "Answers are saved as task context and turned into expectations"],
         "First, it fixes the head camera, then asks three opening questions, so it knows what normal looks like for this task."),
        ("20261209-092430-with", 58, 124, "2 · Folded clothes kept apart → low confidence → asks → follow-up",
         ["Wearer keeps folded clothes in two places on purpose",
          "Vision scores the step 0.3 and flags it with a time span",
          "Asks if it is right, then 'what is the right way?', saves both answers",
          "In between, the wearer asks 'ये क्या है?' – it looks again in high detail and answers"],
         "Next, folded clothes are kept apart on purpose. The assistant flags a low-confidence moment, asks if it was right, then asks for the right way, and saves the exact words with timestamps."),
        ("20261208-232902-with", 64, 101, "3 · Cloth dropped on the floor → asked → 'by mistake' → right way saved",
         ["A cloth falls to the floor", "Flagged: hygiene / safety, score 0.2",
          "Wearer: 'it fell by mistake' → follow-up → 'pick it up, fold it, put it back'"],
         "Here a cloth drops on the floor. It asks, the wearer says it fell by mistake, and the right way is recorded."),
        ("20261209-092430-with", 138, 177, "4 · Half-folded cloth put on the stack → 'wrong' + right way",
         ["An unfolded cloth is put on top of the folded stack",
          "Flagged: left unfinished, score 0.3 – and a camera fix in between",
          "Wearer: 'not right, I put it there by mistake, it must be folded first'"],
         "Then a half folded cloth goes on top of the stack. It is flagged, asked about, and saved as wrong, with the fix."),
        ("20261208-230520-with", 52, 84, "5 · Camera problem fixed hands-free + 'what is this?'",
         ["'I can't see your hands – lower your head a little' → verified from the camera → 'great'",
          "'ये क्या है?' → fresh high-detail look → 'red-and-white checked cloth' (saved as a label)"],
         "It also keeps the recording usable: it asks to lower the head, checks the camera, and answers what is this."),
        ("20261208-113813-with", 27, 52, "6 · Talking over it (barge-in) and asking questions",
         ["The wearer talks while the assistant is speaking → it stops at once",
          "Questions about the cloth are answered from what the cameras see"],
         "Finally, barge in. When the wearer talks over it, it stops immediately and listens."),
    ]
    for sid, a, b, title, lines, speech in plan:
        card(c, chapter_html(title.split(" · ")[0], title.split(" · ", 1)[1], lines), speech)
        c.clip(S[sid], a, b, title)
    card(c, chapter_html("Summary", "What the WITH recordings contain", [
        "<span class='g'>Task context</span> from the wearer + expectations built from it",
        "<span class='g'>Low-confidence moments</span> with time spans, the exact question, the wearer's exact answer",
        "<span class='g'>Right way</span> recorded after a 'wrong' answer (follow-up)",
        "<span class='g'>Camera fixes</span> requested and verified, object labels on request, barge-in",
        "All in <span class='k'>events.jsonl</span> next to head.mp4, wrist.mp4, mic.wav, assistant.wav"]),
        "Everything you saw is saved with timestamps next to the two videos and the audio.")
    c.finish()


def build_without():
    S = {k: Session(k) for k in ("20261208-113643-without", "20261208-225958-without")}
    c = Composer(OUT / "1_without_assistant.mp4")
    card(c, title_html("WITHOUT the assistant", "Same room, same phones, same cloth-folding task · assistant OFF",
                       "<p class='small'>Unedited real recordings (8 Dec 2026). The fast pixel checks still run in the "
                       "background, so the red bar shows problems the cameras had – but nobody tells the wearer.</p>"),
         "Without the assistant. Same room, same phones, same task. The red bar shows camera problems that nobody tells the wearer about.")
    card(c, chapter_html("Recording 1", "Without assistant · 57 s · full, unedited",
                         ["Watch the head camera: the hands are often out of view", "The wrist view is often blurred or pointed away"]),
         "Recording one, about one minute, shown in full.")
    c.clip(S["20261208-113643-without"], 0, 57.4, "Recording 1 · WITHOUT assistant · full")
    card(c, chapter_html("Recording 2", "Without assistant · 92 s · full, unedited",
                         ["Clothes dropped, kept apart, folded loosely – nothing is asked, nothing is labelled",
                          "Camera problems come and go without anyone noticing"]),
         "Recording two, about one and a half minutes, also in full.")
    c.clip(S["20261208-225958-without"], 0, 92.3, "Recording 2 · WITHOUT assistant · full")
    replays = [
        ("20261208-113643-without", 1, 16, "Replay · hands out of the head camera for 15 s",
         "Replay. For fifteen seconds the hands are out of the head camera. Nobody says anything, so this part is useless for learning."),
        ("20261208-225958-without", 27, 36, "Replay · wrist camera blurred and pointed away",
         "Here the wrist camera is blurred and pointed away for about eight seconds."),
        ("20261208-225958-without", 36, 44, "Replay · head camera loses the hands again",
         "And the head camera loses the hands again."),
        ("20261208-113643-without", 39, 57, "Replay · end of recording 1: hands gone, wrist blurred",
         "At the end of recording one, the hands are gone and the wrist view is blurred."),
        ("20261208-225958-without", 56, 66, "Replay · hands leave the head camera while working",
         "In recording two the hands leave the head camera again, in the middle of the work."),
        ("20261208-225958-without", 67, 80, "Replay · wrist camera blurred for most of the step",
         "Here the wrist camera is blurred for most of the step. A robot cannot learn the grip from this."),
        ("20261208-225958-without", 82, 92.3, "Replay · the last ten seconds: both views poor",
         "And in the last ten seconds, both views are poor. Nobody asked what the task was, or whether anything was done the right way."),
    ]
    for sid, a, b, title, speech in replays:
        card(c, chapter_html("Problems nobody caught", title.split(" · ", 1)[1], []), speech, 2.5)
        c.clip(S[sid], a, b, title)
    card(c, chapter_html("What this data is missing", "Without the assistant the dataset has:", [
        "<span class='r'>No task context</span> – nobody asked what the task is or where things go",
        "<span class='r'>No low-confidence labels</span> – drops, clothes kept apart, half-folded cloths are not marked",
        "<span class='r'>No 'right way'</span> – the robot cannot tell a slip from the correct method",
        "<span class='r'>No camera fixes</span> – in recording 2 the hands were missing from the head camera ~36% of the time, "
        "and nobody said so",
        "No object labels, no answers – only raw video"]),
        "So without the assistant the data has no task context, no low confidence labels, no right way, and no camera fixes. Only raw video.")
    c.finish()


def stats_rows():
    real = ["20261208-003713-with", "20261208-013910-with", "20261208-021557-with", "20261208-113813-with",
            "20261208-230520-with", "20261208-232902-with", "20261208-234433-with", "20261209-092430-with"]
    n = dict(minutes=0.0, said=0, heard=0, answered=0, lowc=0, reviews=0, right=0, fixed=0, obj=0, barge=0)
    for sid in real:
        for l in open(SESS / sid / "events.jsonl"):
            e = json.loads(l)
            ty = e["type"]
            n["minutes"] = n["minutes"] + (e.get("t", 0) / 60 if ty == "session_end" else 0)
            n["said"] += ty == "assistant"
            n["heard"] += ty == "wearer"
            n["answered"] += ty == "annotation" and bool(e.get("request_id"))
            n["lowc"] += ty == "low_confidence"
            n["reviews"] += ty == "review" and bool(e.get("statements"))
            n["right"] += ty == "review" and bool(e.get("correct_way"))
            n["fixed"] += ty == "request_done"
            n["obj"] += ty == "object_identified"
            n["barge"] += ty == "barge_in"
    return len(real), n


def build_explain():
    S = {k: Session(k) for k in ("20261209-092430-with", "20261208-232902-with")}
    translate_all(transcript_lines(list(S.values())))
    k, n = stats_rows()
    c = Composer(OUT / "3_explanation.mp4")
    card(c, title_html("A Hindi voice co-pilot for first-person robot-learning recordings",
                       "Kollected.ai paid trial · prototype · 9 Dec 2026"),
         "This is a Hindi voice co-pilot for people who record first person video to teach robots everyday work. "
         "In the next five minutes: the problem, how it works, real examples, results, and what is still weak.")
    card(c, chapter_html("The problem", "Raw first-person recordings lose most of their value", [
        "Hands drift out of the head camera, the wrist camera blurs or points away – nobody notices until later",
        "The video shows <i>what</i> was done, not <i>why</i>, with <i>which</i> things, or whether it was the <i>right way</i>",
        "A slip (cloth dropped, salt box not put back) looks like the method – a robot would learn it",
        "Workers speak Hindi, have their hands full, and should not be lectured about their own job"]),
         "Raw recordings lose value in two ways. The cameras drift, and nobody notices until later. And the video shows what was done, but not why, with which things, or whether it was the right way. "
         "A slip, like a dropped cloth, looks exactly like the method, so a robot would learn it. The wearer speaks Hindi, has busy hands, and knows the job, so the assistant must not lecture.")
    card(c, chapter_html("Setup", "Two phones, one Mac, two cloud services", [
        "<span class='box'>Head phone: camera + mic + earphones</span><span class='arrow'>→</span>"
        "<span class='box'>Mac hub (Python, HTTPS, WebSockets)</span><span class='arrow'>←</span>"
        "<span class='box'>Wrist phone: camera under the right wrist</span>",
        "Clocks synced to a few ms; both videos, mic, assistant voice and an event log saved per session",
        "Pixel checks every frame on the Mac (OpenCV + MediaPipe): dark, blur, blocked, hands missing",
        "Vision every ~6 s (gpt-6-luna) · Hindi speech in/out with Speko (Soniox STT, Cartesia TTS)"]),
         "The setup is two Android phones and a Mac. The head phone has the camera, the mic and the earphones. The wrist phone is strapped under the right wrist. "
         "The Mac runs the hub. It syncs the clocks, saves everything, runs fast pixel checks on every frame, looks at the scene with a vision model every six seconds, and talks in Hindi through Speko.")
    card(c, chapter_html("How it behaves", "Fix the recording, ask what the camera can't see, help when asked", [
        "<b>Start:</b> asks 3 questions – what task, which things, where things go when done → builds expectations",
        "<b>Notice:</b> camera problems → short Hindi request → checks the camera until it is fixed → 'बढ़िया'",
        "<b>Low confidence:</b> a step that goes against the expectations is scored below 0.4 and flagged with its time span",
        "<b>Ask → follow-up:</b> 'is this right?' → if not: 'what is the right way?' → exact words saved",
        "<b>Stay out of the way:</b> waits for quiet hands, one thing at a time, 'बाद में' = silence, talk over it = it stops"]),
         "It behaves in a simple way. At the start, it asks three questions and builds expectations for the task. "
         "It notices camera problems and asks for a short fix, then checks the camera until it is fixed. "
         "When a step goes against the expectations, it scores it low, flags the time span, asks if it was right, and if not, asks for the right way. "
         "It waits for a calm moment, says one thing at a time, goes quiet when told later, and stops the moment the wearer talks.")
    plan = next((e["plan"] for e in S["20261209-092430-with"].events if e["type"] == "task_plan"), {})
    card(c, chapter_html("Real example 1", "Opening questions → expectations (9 Dec)", [
        "The wearer's answers become a plan the assistant scores every step against:",
        "<span class='k'>steps:</span> " + esc("; ".join(plan.get("steps", [])[:3])),
        "<span class='k'>done right:</span> " + esc("; ".join(plan.get("done_right_looks_like", [])[:3])),
        "<span class='k'>watch for:</span> " + esc("; ".join(plan.get("watch_for", [])[:3]))]),
         "Real example one. At the start it asks the three questions. From the answers it builds a plan: the steps, what done right looks like, and the slips to watch for. Every vision check scores the current step against this plan.")
    c.clip(S["20261209-092430-with"], 17, 55, "Real example 1 · opening questions → task context → expectations")
    card(c, chapter_html("Real example 2", "Cloth dropped on the floor (8 Dec, 1:04–1:40)", [
        "Flagged as hygiene / safety, score 0.2 → 'should it stay here?' → 'no, it fell by mistake' → "
        "'then what is the right way?' → 'pick it up, fold it, put it back'"]),
         "Real example two. A cloth drops to the floor. It is flagged, the wearer says it fell by mistake, and the follow up records the right way.", 2)
    c.clip(S["20261208-232902-with"], 68, 100, "Real example 2 · dropped cloth → asked → by mistake → right way")
    card(c, chapter_html("Real example 3", "Half-folded cloth on the stack (9 Dec, 2:21–2:57)", [
        "Watch the red caption: low confidence 0.3 · then the question · then the wearer's answer · then SAVED"]),
         "Here is a real example, with the original sound.", 2)
    c.clip(S["20261209-092430-with"], 141, 172, "Real example · low confidence → question → answer → saved")
    card(c, chapter_html("What gets saved", "One folder per session, everything on one clock", [
        "head.mp4 · wrist.mp4 · mic.wav · assistant.wav · quality.csv · events.jsonl",
        "<pre>{\"type\": \"review\", \"code\": \"left_unfinished\", \"video_span\": [141.7, 149.7],\n"
        " \"asked_hi\": \"ये कपड़ा अभी ऐसे छोड़ना ठीक है?\", \"verdict\": \"wrong\",\n"
        " \"said_hi\": \"नहीं, नहीं, ऐसे रखना ठीक नहीं है… इसे फोल्ड करके रखना।\",\n"
        " \"correct_way\": \"Fold it before putting it away.\", \"confidence\": \"confirmed_wrong_with_fix\"}</pre>",
        "Also: task context + plan, every question and answer, camera problems with start/end, object labels"]),
         "Everything is saved on one clock, next to the two videos and both audio tracks. "
         "This is the actual record for that moment: the time span, the question, the wearer's exact words, the verdict, and the right way.")
    card(c, chapter_html("Results so far", f"{k} real sessions with the assistant · {n['minutes']:.0f} minutes", [
        f"Assistant spoke {n['said']} times · understood {n['heard']} wearer turns · {n['answered']} answers saved as labels",
        f"{n['lowc']} low-confidence moments flagged · {n['reviews']} answered by the wearer · {n['right']} with the right way",
        f"{n['fixed']} camera problems fixed and verified · {n['obj']} objects identified on request · {n['barge']} barge-ins handled",
        "Typical delays: ack ≈ 0.4 s after speech · understanding ≈ 1.6 s · vision ≈ 4 s",
        "Without the assistant: 0 of all of these"]),
         f"Across {k} real sessions with the assistant, it flagged {n['lowc']} low confidence moments, and the wearer answered {n['reviews']} of them. "
         f"It fixed {n['fixed']} camera problems and verified each one, identified {n['obj']} objects, and handled {n['barge']} barge ins. Without the assistant, all of these are zero.")
    card(c, chapter_html("With vs without", "Same room, same phones, same task", [
        "<table><tr><th></th><th>without</th><th>with</th></tr>"
        "<tr><td>task context from the wearer</td><td class='r'>none</td><td class='g'>3 answers + plan</td></tr>"
        "<tr><td>slips marked low confidence (drop, apart, half-folded)</td><td class='r'>0</td><td class='g'>flagged with time spans</td></tr>"
        "<tr><td>'is this right?' + 'what is the right way?'</td><td class='r'>none</td><td class='g'>exact words saved</td></tr>"
        "<tr><td>camera problems told to the wearer and verified</td><td class='r'>0</td><td class='g'>fixed in ~11 s (median)</td></tr>"
        "<tr><td>object labels / answers on request</td><td class='r'>0</td><td class='g'>yes</td></tr>"
        "<tr><td>hands seen in head camera (pixel detector)</td><td>18–29%</td><td>18–30% – detector misses hands holding cloth</td></tr>"
        "</table>"]),
         "Comparing with and without. Without the assistant there is no task context, no marked slips, no right way, and no camera fixes. "
         "With it, all of these are in the data. One honest note: the pixel hand detector misses hands that hold cloth, so the raw camera usable percentage is not a fair score yet. The labels are the real gain.")
    card(c, chapter_html("How it was tested", "Scripted flow test + live end-to-end test + real recordings", [
        "<b>Flow test:</b> a scripted world and wearer drive the real dialogue code – 15/15 checks pass",
        "<b>Live test:</b> two fake phones stream recorded footage and Hindi speech through the real hub, Speko and OpenAI",
        "<b>Real recordings</b> found what tests could not: hand detector missing hands that hold cloth, "
        "a phone freezing its camera and mic, slips judged as normal",
        "Each was fixed and re-checked on the same footage"]),
         "It was tested three ways. A scripted flow test drives the real dialogue code, and passes fifteen of fifteen checks. "
         "A live test streams recorded footage and Hindi speech through the real hub and services. "
         "And real recordings found what the tests could not, like a phone freezing its camera. Each problem was fixed and re-checked on the same footage.")
    card(c, chapter_html("Honest limits", "What still breaks, and what comes next", [
        "<span class='r'>Sometimes it misses a slip</span> – vision looks every ~6 s and is not deterministic",
        "<span class='r'>Hand detector</span> misses hands holding cloth → 'can't see hands' false alarms (now cross-checked with vision)",
        "<span class='r'>Phones</span> can freeze camera/mic (Bluetooth, notifications) → now auto-restart + dashboard alarm",
        "<span class='g'>Next:</span> on-device / local models for the fast checks and speech, more tasks (cooking, chopping, cleaning)"]),
         "It is a prototype, and sometimes it breaks. It can miss a slip, because it looks every six seconds and the model is not deterministic. "
         "The hand detector misses hands that hold cloth, so it is now cross checked with vision. Phones can freeze their camera, so the page now restarts it and the dashboard raises an alarm. "
         "Next steps are local models and more household tasks.")
    card(c, title_html("Thank you", "Files: deliverables/ · videos/1_without_assistant.mp4 · videos/2_with_assistant.mp4 · videos/3_explanation.mp4",
                       "<p class='small'>Code, session data and reports are in the git repository.</p>"),
         "The two recordings, with and without the assistant, and all the data are in the deliverables folder. Thank you.")
    c.finish()


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("without", "all"):
        build_without()
    if what in ("with", "all"):
        build_with()
    if what in ("explain", "all"):
        build_explain()
