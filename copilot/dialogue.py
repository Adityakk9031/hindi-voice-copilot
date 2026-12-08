"""The co-pilot: decides what to say and when, checks that requests were carried out, logs everything.

Inputs: fast checks (Monitor), scene model (Brain.look), wearer speech (VAD -> Speko STT -> Brain.understand).
Outputs: Hindi speech to the head phone's earphones, events.jsonl, dashboard updates.
"""
import asyncio
import logging
import time
import uuid

import numpy as np

from . import config
from .brain import Brain
from .quality import Monitor
from .voice import VAD, SpekoSTT, SpekoTTS, cache_path

log = logging.getLogger("copilot")

# code: (hindi, english, verify, alternative hindi for the second attempt)
TEMPLATES = {
    "head_no_hands": ("हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो।", "I can't see your hands. Lower your head a little.",
                      "hands_visible:head", "सिर नीचे करो, हाथ सामने रखो।"),
    "head_hands_low": ("सिर थोड़ा और नीचे करो।", "Lower your head a bit more.",
                       "hands_center:head", "हाथ कैमरे के बीच में रखो।"),
    "wrist_blocked": ("कलाई वाला कैमरा ढका है। खोल दो।", "The wrist camera is covered. Uncover it.",
                      "clear:wrist", "कलाई के फोन के सामने से कपड़ा हटाओ।"),
    "head_blocked": ("सिर वाला कैमरा ढका है। खोल दो।", "The head camera is covered. Uncover it.",
                     "clear:head", "सिर के फोन के सामने से हटाओ।"),
    "head_dark": ("यहाँ अंधेरा है। रोशनी में करो।", "It is too dark. Move to the light.", "light_ok:head",
                  "बत्ती जला दो या उजाले में आओ।"),
    "wrist_dark": ("हाथ पर अंधेरा है। रोशनी में करो।", "The wrist view is too dark.", "light_ok:wrist",
                   "हाथ को उजाले की तरफ रखो।"),
    "head_bright": ("बहुत तेज़ रोशनी है। थोड़ा मुड़ो।", "Too much light. Turn a little.", "light_ok:head",
                    "धूप से थोड़ा हटो।"),
    "wrist_bright": ("हाथ पर बहुत तेज़ रोशनी है।", "Too much light on the wrist view.", "light_ok:wrist",
                     "हाथ को धूप से थोड़ा हटाओ।"),
    "head_blurry": ("सिर वाला कैमरा धुंधला है। साफ करो।", "Head camera is blurry. Wipe it.", "sharp:head",
                    "सिर के फोन का कैमरा कपड़े से पोंछो।"),
    "wrist_blurry": ("कलाई वाला कैमरा धुंधला है। साफ करो।", "Wrist camera is blurry. Wipe it.", "sharp:wrist",
                     "कलाई के फोन का कैमरा पोंछो।"),
    "head_shaky": ("सिर धीरे घुमाओ।", "Move your head slowly.", "steady:head", "सिर को थोड़ा स्थिर रखो।"),
    "too_fast": ("थोड़ा धीरे करो।", "Do it a little slower.", "slow", "आराम से, धीरे धीरे करो।"),
    "wrist_stream_lost": ("कलाई वाला फोन बंद हो गया।", "The wrist phone stopped.", "stream_ok:wrist",
                          "कलाई वाला फोन देखो, चालू करो।"),
}
PHRASES = {
    "ack": ("बढ़िया, धन्यवाद।", "Great, thank you."),
    "noted": ("ठीक है, समझ गया।", "Okay, got it."),
    "snooze": ("ठीक है, बाद में।", "Okay, later."),
}
# "रुको" (stop) is NOT a snooze word: it just interrupts (barge-in), it shouldn't silence the assistant for 2 minutes
SNOOZE_WORDS = ("बाद में", "चुप", "बस करो", "मत बोलो", "शांत रहो")
REPEAT_WORDS = ("दोबारा", "फिर से", "समझ नहीं", "क्या बोला", "क्या कहा", "सुनाई नहीं", "फिर बोलो")
ASK_KINDS = ("question", "review", "followup")   # requests answered by talking, not by fixing the camera
FOLLOWUP_RIGHT_WAY = ("तो सही तरीका क्या है?", "Then what is the right way?")
REVIEW_THANKS = ("ठीक है, लिख लिया। धन्यवाद।", "Okay, noted. Thank you.")
# Asked one after another at the start: the task, the things used, and what "done right" looks like.
# The answers become labels for the whole recording and the baseline for spotting doubtful steps later.
OPENING_QUESTIONS = [
    ("task", "आज कौन सा काम कर रहे हो?", "What task are you doing today?"),
    ("items", "इसमें कौन कौन सी चीज़ें इस्तेमाल करोगे?", "Which things will you use for it?"),
    ("done_state", "काम पूरा होने पर चीज़ें कहाँ और कैसे रखोगे?", "When it is done, where and how will things be kept?"),
]
OPENING_QUESTION = OPENING_QUESTIONS[0][1:]
# "what is this / which one / what colour…" → look again at full detail instead of answering from the last scene note
LOOK_WORDS = ("क्या है", "कौन सा", "कौनसा", "कौन से", "कौन सी", "किसका", "किसकी", "किस चीज़", "कैसा है", "कैसी है",
              "रंग", "कलर", "दिख रहा", "दिख रही", "पहचान", "नाम क्या", "what is", "which")
DEICTIC = ("ये", "यह", "इस", "इसे", "इसका", "इसकी", "इसको", "वो", "वह", "उस", "हाथ में")
HESITATIONS = ("उह", "उम", "अं", "आ", "हम्म", "एम", "उम्म", "अम", "उ", "ह्म", "हम")
FILLERS = ("ठीक है", "ओके", "ok", "okay", "हाँ", "हां", "हम्म", "अच्छा", "हे", "जी")
PRIORITY = ["wrist_stream_lost", "head_blocked", "wrist_blocked", "head_dark", "wrist_dark", "head_no_hands",
            "head_blurry", "wrist_blurry", "head_bright", "wrist_bright", "head_hands_low", "too_fast", "head_shaky"]


class Copilot:
    def __init__(self, hub):
        self.hub = hub
        self.monitor = Monitor()
        self.brain = Brain()
        self.voice_on = bool(config.SPEKO_API_KEY)
        self.tts = SpekoTTS(self._tts_audio)
        self.stt = SpekoSTT(self._stt_partial, self._stt_final)
        self.reset()

    def reset(self):
        """Fresh conversation state for a new session (connections and caches are kept)."""
        self.last_answer = None
        self.last_review = None
        self.question_candidate = None
        self.opening_asked = False
        self.opening_queue = list(OPENING_QUESTIONS)
        self.task_context: dict[str, str] = {}   # task / items / done_state, from the wearer's own words
        self.prev_conf = None
        self.task_plan: dict = {}                 # expectations built from task_context (what "done right" looks like)
        self.doubt_queue: list = []   # flagged doubtful steps waiting to be asked, oldest first
        self.reviews: dict[str, dict] = {}      # request id -> low-confidence review being filled in
        self.doubt_seen: dict[str, float] = {}  # code -> time last flagged (one flag per event)
        self.head_ring = []                     # (time, jpeg) head frames kept for the scene model's memory
        self.where_things_are = ""
        self.session_started = time.time()
        self.last_prompt = 0.0      # last assistant-initiated correction/question (replies and acks don't count)
        self.last_heard = 0.0       # last time the wearer finished speaking
        self.mic_loud_at = time.time()   # last time the mic picked up something voice-loud
        self.mic_warned_at = 0.0
        self.known = []             # facts the wearer told us – the scene model must not ask them again
        self.monitor.issue_since.clear()
        with self.monitor.lock:
            self.monitor.hist.clear()  # a camera only counts once it sends frames in this session
        self.monitor.usable_s = {"head": 0.0, "wrist": 0.0, "both": 0.0}
        self.monitor.total_s = 0.0
        self.vad = VAD()
        self.speaking_until = 0.0
        self.speak_task: asyncio.Task | None = None
        self.current_say: dict | None = None
        self.open_req: dict | None = None
        self.last_spoke = 0.0
        self.last_urgent = 0.0
        self.snooze_until = 0.0
        self.code_cooldown: dict[str, float] = {}
        self.said: list[str] = []
        self.done: list[str] = []
        self.asked_about: list[str] = []
        self.scene: dict = {}
        self.vision_hands_at = 0.0   # last time the scene model saw hands in the head view
        self.off_target_looks = 0    # consecutive looks that said the wrist camera is off target
        self.vision_candidate: dict | None = None
        self.question_candidate: dict | None = None
        self.opening_asked = False
        self.vision_check_now = asyncio.Event()
        self.speech_start_t: float | None = None
        self.last_issue_set: set[str] = set()
        self.issue_started: dict[str, float] = {}
        self.stats = {"requests": 0, "done": 0, "failed": 0, "questions": 0, "answered": 0, "barge_ins": 0,
                      "low_confidence": 0, "reviews_answered": 0,
                      "latency_vision": [], "latency_turn": []}

    # ------------------------------------------------------------------ helpers
    @property
    def session(self):
        return self.hub.session

    @property
    def assistant_on(self) -> bool:
        return self.session is not None and self.session.assistant_on

    def t(self) -> float:
        return self.session.t() if self.session else 0.0

    def speaking(self) -> bool:
        return time.time() < self.speaking_until or (self.speak_task is not None and not self.speak_task.done())

    def emit(self, ev: dict):
        ev.setdefault("t", round(self.t(), 2))
        if self.session:
            self.session.event(ev)
        self.hub.dash({"type": "event", "event": ev})

    # ------------------------------------------------------------------ speaking
    async def _tts_audio(self, pcm: bytes):
        await self.hub.to_head_audio(pcm)
        if self.session:
            self.session.assistant_audio(pcm)  # so the recording has the assistant's voice too
        self.speaking_until = max(self.speaking_until, time.time()) + len(pcm) / 2 / config.TTS_RATE

    def say(self, hi: str, en: str, kind: str, code: str = "", request_id: str = "", extra: dict | None = None):
        """Speak (non-blocking). Everything said is logged with its time, even when voice is off."""
        ev = {"type": "assistant", "kind": kind, "code": code, "text_hi": hi, "text_en": en,
              "request_id": request_id, **(extra or {})}
        self.current_say = ev
        self.last_spoke = time.time()
        self.said = (self.said + [en])[-12:]
        self.emit(ev)
        if self.voice_on:
            self.speak_task = asyncio.create_task(self._speak(hi))

    async def _speak(self, hi: str):
        self.speaking_until = time.time() + 0.3
        cached = cache_path(hi)
        if cached.exists():
            pcm = cached.read_bytes()
            for i in range(0, len(pcm), 9600):
                await self._tts_audio(pcm[i:i + 9600])
        else:
            await self.tts.speak(hi)

    async def barge_in(self):
        """Wearer started talking over the assistant: stop at once."""
        if not self.speaking():
            return
        if self.speak_task and not self.speak_task.done():
            self.speak_task.cancel()
        self.speak_task = None
        await self.tts.cancel()
        await self.hub.to_head({"type": "tts_stop"})
        if self.session:
            self.session.assistant_cut()
        self.speaking_until = 0
        self.stats["barge_ins"] += 1
        cut = self.current_say or {}
        self.emit({"type": "barge_in", "interrupted_text_en": cut.get("text_en"), "request_id": cut.get("request_id")})

    async def prerender(self):
        """Render all fixed Hindi phrases once, so common corrections play instantly and cost nothing."""
        if not self.voice_on:
            return
        texts = [v[0] for v in TEMPLATES.values()] + [v[3] for v in TEMPLATES.values()] + [v[0] for v in PHRASES.values()] + [q[1] for q in OPENING_QUESTIONS] + [FOLLOWUP_RIGHT_WAY[0], REVIEW_THANKS[0]]
        cache = config.CACHE_DIR / "tts"
        cache.mkdir(parents=True, exist_ok=True)
        for txt in texts:
            p = cache_path(txt)
            if not p.exists():
                pcm = await self.tts.synth_bytes(txt)
                if pcm:
                    p.write_bytes(pcm)
        log.info("TTS cache ready (%d phrases). last error: %s", len(texts), self.tts.last_error or "none")

    # ------------------------------------------------------------------ requests
    def open_request(self, kind: str, code: str, hi: str, en: str, verify: str, alt_hi: str = "", span=None):
        rid = uuid.uuid4().hex[:8]
        now = self.t()
        if kind == "correction" and code not in TEMPLATES and not verify.startswith("vision:") \
                and self.monitor.check(verify, time.time() * 1000 - 3000):
            # e.g. vision says "show the grip" but proposes "clear:wrist", which is already true:
            # it would be marked done instantly. Let the next vision look decide instead.
            verify = f"vision:{en}"
        self.open_req = {"id": rid, "kind": kind, "code": code, "hi": hi, "en": en, "alt_hi": alt_hi or hi,
                         "verify": verify, "asked_t": now, "asked_ms": time.time() * 1000, "attempts": 1,
                         "deadline": time.time() + (config.QUESTION_TIMEOUT_S if kind in ("question", "review", "followup") else config.REQUEST_TIMEOUT_S),
                         "video_span": span or [round(max(0, now - 8), 2), round(now, 2)]}
        if kind in ("question", "review", "followup"):
            self.stats["questions"] += 1
        else:
            self.stats["requests"] += 1
        self.last_prompt = time.time()
        self.say(hi, en, kind, code, rid, {"verify": verify, "video_span": self.open_req["video_span"]})
        if verify.startswith("vision:"):
            self.vision_check_now.set()

    def close_request(self, outcome: str, **extra):
        r = self.open_req
        if not r:
            return
        self.open_req = None
        took = round(self.t() - r["asked_t"], 2)
        self.code_cooldown[r["code"]] = time.time() + (90 if outcome == "done" else 60)
        if outcome == "done" and r["kind"] not in ASK_KINDS:
            self.done.append(r["en"])
            self.stats["done"] += 1
        elif outcome == "failed":
            self.stats["failed"] += 1
        self.emit({"type": f"request_{outcome}", "request_id": r["id"], "code": r["code"], "kind": r["kind"],
                   "verify": r["verify"], "seconds_to_outcome": took, "attempts": r["attempts"], **extra})

    def _tick_request(self):
        r = self.open_req
        if r is None or self.speaking():
            return
        v = r["verify"]
        if r["kind"] not in ASK_KINDS and not v.startswith("vision:") and self.monitor.check(v, r["asked_ms"]):
            self.close_request("done")
            self.say(*PHRASES["ack"], kind="ack", request_id=r["id"])
            return
        if time.time() > r["deadline"]:
            if r["attempts"] < 2 and r["kind"] not in ASK_KINDS:
                r["attempts"] += 1
                r["deadline"] = time.time() + config.REQUEST_TIMEOUT_S
                r["asked_ms"] = time.time() * 1000
                self.say(r["alt_hi"], r["en"], "reminder", r["code"], r["id"])
            else:
                self.close_request("failed" if r["kind"] not in ASK_KINDS else "unanswered")
                if r["kind"] in ASK_KINDS and time.time() - self.mic_loud_at > 15:
                    self._mic_silent()
                if r["kind"] == "question" and any(q[0] == r["code"] for q in OPENING_QUESTIONS):
                    # no answer to an opening question: don't spend another minute on the rest of them
                    self.opening_queue = []
                if r["kind"] in ("review", "followup"):
                    self._finish_review(r.get("review_id", r["id"]))  # no answer: stays low confidence

    def _mic_silent(self):
        """A question went unanswered and the mic heard nothing voice-loud: the mic is probably not working."""
        now = time.time()
        self.emit({"type": "mic_silent", "seconds_quiet": round(now - self.mic_loud_at, 1)})
        self.hub.dash({"type": "alarm", "text": "⚠ MIC HEARS NOTHING – check the head phone's mic / Bluetooth earphones"})
        if now - self.mic_warned_at > 60:
            self.mic_warned_at = now
            self.say("मुझे आपकी आवाज़ नहीं आ रही। माइक देखो।", "I can't hear you. Please check the mic.", "warning")

    # ------------------------------------------------------------------ main loops
    async def run(self):
        asyncio.create_task(self.prerender())
        asyncio.create_task(self.vision_loop())
        next_sec = time.time() + 1
        while True:
            await asyncio.sleep(0.25)
            try:
                if self.session is None:
                    next_sec = time.time() + 1
                    continue
                if time.time() >= next_sec:
                    next_sec = max(next_sec + 1, time.time() + 0.5)
                    for row in self.monitor.second_rows(self.t()):
                        self.session.quality(row)
                    self._log_issue_changes()
                    self.hub.dash({"type": "status", "status": self.status()})
                if self.assistant_on:
                    self._tick_request()
                    self._maybe_speak()
            except Exception:
                log.exception("tick failed")

    def _log_issue_changes(self):
        """Every problem's start and end goes into the log – also in sessions without the assistant."""
        now_issues = self.monitor.issues()
        cur = set(now_issues)
        for k in cur - self.last_issue_set:
            self.issue_started[k] = self.t() - now_issues[k]["duration"]
            self.emit({"type": "issue_start", "code": k, "t": round(self.issue_started[k], 2)})
            if k.endswith("_stream_lost"):
                self.hub.dash({"type": "alarm", "text": f"⚠ {k.split('_')[0].upper()} PHONE STOPPED SENDING VIDEO – "
                                                       "wake it up / open the page in front / tap the screen"})
        for k in self.last_issue_set - cur:
            st = self.issue_started.pop(k, self.t())
            self.emit({"type": "issue_end", "code": k, "video_span": [round(st, 2), round(self.t(), 2)]})
        self.last_issue_set = cur

    def _maybe_speak(self):
        if self.speaking() or time.time() < self.snooze_until or self.speech_start_t is not None:
            return
        now = time.time()
        issues = self.monitor.issues()
        if "head_stream_lost" in issues:
            return   # the head phone is frozen or gone: anything said now would not be heard
        if "head_no_hands" in issues and now - self.vision_hands_at < 15:
            # the pixel hand detector misses hands that hold cloth; the scene model just saw them – don't nag
            issues = {k: v for k, v in issues.items() if k != "head_no_hands"}
        r = self.open_req
        due = next((c for c in PRIORITY if c in issues and c in TEMPLATES and issues[c]["urgent"]
                    and self.code_cooldown.get(c, 0) <= now and now - self.last_spoke >= config.URGENT_GAP_S), None)
        if r and r["kind"] in ASK_KINDS and now - r["asked_ms"] / 1000 > 4 and due:
            # a waiting question must not block an urgent recording problem (camera lost/covered, no hands)
            self.close_request("interrupted")
            if r.get("review_id"):
                self._finish_review(r["review_id"])
            elif r["kind"] == "question" and r["code"] in self.asked_about:
                self.asked_about.remove(r["code"])   # it may be asked again later
                opener = next((q for q in OPENING_QUESTIONS if q[0] == r["code"]), None)
                if opener:
                    self.opening_queue.insert(0, opener)   # ask it again once the problem is fixed
                    self.opening_asked = False
        if self.open_req:
            return
        for code in PRIORITY:
            if code not in issues or code not in TEMPLATES or self.code_cooldown.get(code, 0) > now:
                continue
            urgent = issues[code]["urgent"]
            gap = config.URGENT_GAP_S if urgent else config.NORMAL_GAP_S
            if now - self.last_spoke < gap:
                continue
            hi, en, verify, alt = TEMPLATES[code]
            st = self.issue_started.get(code, self.t())
            self.open_request("correction", code, hi, en, verify, alt, span=[round(st, 2), round(self.t(), 2)])
            return
        # scene-model suggestions: questions and corrections the pixel checks can't see
        quiet = now - self.last_spoke >= 4 and now - self.last_heard >= 4     # nobody is mid-sentence
        if not quiet:
            return
        since_start = now - self.session_started
        if self.opening_queue:
            # opening conversation: understand the task before anything else
            if since_start >= 8:
                code, hi, en = self.opening_queue.pop(0)
                self.asked_about.append(code)
                self.open_request("question", code, hi, en, "answer")
            return
        self.opening_asked = True
        c = self.vision_candidate
        if c and now - c["at"] <= 25 and now - self.last_prompt >= config.QUESTION_GAP_S:
            self.vision_candidate = None
            self.open_request("correction", c["code"], c["say_hi"], c["say_en"], c["verify"])
            return
        d = self.doubt_queue[0] if self.doubt_queue else None
        if d and now - self.last_prompt >= config.QUESTION_GAP_S * 0.4:
            # ask about a doubtful step once the hands settle (the step is over), or a few seconds later anyway –
            # it is the most valuable question, and the moment is still fresh
            if self.monitor.hands_idle() or now - d["at"] >= 6:
                self.doubt_queue.pop(0)
                self.open_request("review", d["code"], d["say_hi"], d["say_en"], "answer", span=d["span"])
                self.open_req["review_id"] = self.open_req["id"]
                self.reviews[self.open_req["id"]] = {
                    "type": "review", "request_id": self.open_req["id"], "code": d["code"], "doubt_en": d["what_en"],
                    "video_span": d["span"], "flagged_at": d["flagged_t"], "confidence": "low",
                    "asked_hi": d["say_hi"], "asked_en": d["say_en"], "statements": [],
                    "verdict": None, "reason": None, "correct_way": None, "show_span": None}
                return
        q = self.question_candidate
        if q and now - q["at"] <= 30 and q["about"] not in self.asked_about:
            since = now - self.last_prompt
            # a calm moment is best, but if the hands never stop, ask anyway after a while
            if since >= config.QUESTION_GAP_S and (self.monitor.hands_idle() or since >= 1.6 * config.QUESTION_GAP_S):
                self.question_candidate = None
                self.asked_about.append(q["about"])
                self.open_request("question", q["about"], q["say_hi"], q["say_en"], "answer")

    async def vision_loop(self):
        while True:
            try:
                await asyncio.wait_for(self.vision_check_now.wait(), timeout=config.VISION_INTERVAL_S)
            except asyncio.TimeoutError:
                pass
            self.vision_check_now.clear()
            if not (self.assistant_on and self.brain.enabled):
                continue
            r = self.open_req
            pending = {r["id"]: r["verify"][7:]} if r and r["verify"].startswith("vision:") else {}
            ctx = {"session_minute": round(self.t() / 60, 1), "already_said": self.said[-8:], "done": self.done[-10:],
                   "asked_about": self.asked_about[-10:], "wearer_told_us": self.known[-10:], "pending_verify": pending,
                   "usable_percent": self.monitor.summary(), "last_steps": self.scene.get("history", [])[-5:],
                   "where_things_are": self.where_things_are,
                   "task_context_from_wearer": self.task_context, "task_expectations": self.task_plan,
                   "doubts_already_asked": [f'{v["doubt_en"]} (at {v["flagged_at"]:.0f}s)' for v in
                                            list(self.reviews.values())[-6:]]}
            head = self.hub.best_frame("head")
            now = time.time()
            # memory for "taken from where / put back?": two older head frames (~15 s and ~35 s ago)
            earlier = []
            for ago in (35, 15):
                old = [(t, j) for t, j in self.head_ring if now - t >= ago]
                if old:
                    earlier.append((now - old[-1][0], old[-1][1]))
            if head:
                self.head_ring = [(t, j) for t, j in self.head_ring if now - t < 60] + [(now, head)]
            res, dt = await self.brain.look(head, self.hub.best_frame("wrist"), ctx, earlier)
            if not res:
                continue
            self.stats["latency_vision"].append(round(dt, 2))
            scene = res.get("scene") or {}
            hist = (self.scene.get("history", []) + [scene.get("task_step", "")])[-20:]
            self.scene = {**scene, "history": hist}
            if scene.get("where_things_are"):
                self.where_things_are = scene["where_things_are"][:300]
            self.emit({"type": "vision", "latency_s": round(dt, 2), "scene": scene,
                       "issue": res.get("issue"), "question": res.get("question"), "doubt": res.get("doubt")})
            if scene.get("hands_visible_head"):
                self.vision_hands_at = time.time()
            conf = scene.get("step_confidence")
            if isinstance(conf, (int, float)):
                self.stats.setdefault("confidence", []).append(round(float(conf), 2))
            dbt = res.get("doubt")
            if not dbt and isinstance(conf, (int, float)) and conf < 0.4 and scene.get("confidence_reason") and \
                    self.prev_conf is not None and self.prev_conf < 0.4:
                # two low scores in a row with a stated reason, but no explicit doubt: ask anyway
                dbt = {"code": "other", "what_en": scene["confidence_reason"], "since_s": 6,
                       "say_en": "Is this the right way?", "say_hi": "क्या ये सही तरीका है?"}
            self.prev_conf = conf if isinstance(conf, (int, float)) else None
            if dbt and dbt.get("say_hi") and time.time() > self.doubt_seen.get(dbt.get("code"), 0):
                # Low-confidence moment: mark it on the timeline now, even if it never gets asked
                self.doubt_seen[dbt.get("code")] = time.time() + 45   # one flag per event
                ago = min(max(float(dbt.get("since_s") or 0), 0), 60)
                t_now = self.t()
                span = [round(max(0, t_now - dt - ago - 4), 2), round(t_now, 2)]
                self.stats["low_confidence"] += 1
                self.emit({"type": "low_confidence", "code": dbt.get("code"), "what_en": dbt.get("what_en"),
                           "video_span": span, "step_confidence": conf})
                if len(self.doubt_queue) < 3:
                    self.doubt_queue.append({"at": time.time(), "span": span, "flagged_t": round(t_now, 2),
                                             "code": dbt.get("code") or "other", "what_en": dbt.get("what_en") or "",
                                             "say_hi": dbt["say_hi"], "say_en": dbt.get("say_en") or ""})
            answers = res.get("verify_answers") or {}
            if r and self.open_req is r and answers.get(r["id"]) is True:
                self.close_request("done", verified_by="vision")
                self.say(*PHRASES["ack"], kind="ack", request_id=r["id"])
                continue
            iss, q = res.get("issue"), res.get("question")
            self.off_target_looks = self.off_target_looks + 1 if iss and iss.get("code") == "wrist_off_target" else 0
            if iss and iss.get("code") == "wrist_off_target" and self.off_target_looks < 2:
                iss = None   # the under-wrist view is often odd for a moment; only say it if it stays off
            if iss and iss.get("code") == "variation":
                # asking for a different hand/direction is useful data, but only once, and not in the first 3 minutes
                if self.t() < 180 or "variation" in self.asked_about:
                    iss = None
                else:
                    self.asked_about.append("variation")
            if iss and iss.get("say_hi") and iss.get("code") not in self.code_cooldown:
                self.vision_candidate = {"kind": "correction", "at": time.time(), **iss,
                                         "verify": iss.get("verify") or "vision:Was the request carried out?"}
            if q and q.get("say_hi") and q.get("about") not in self.asked_about:
                self.question_candidate = {"kind": "question", "at": time.time(), **q}

    # ------------------------------------------------------------------ listening
    async def mic(self, pcm: bytes):
        if not (self.assistant_on and self.voice_on):
            return
        if len(pcm) >= 2 and np.abs(np.frombuffer(pcm[: len(pcm) // 2 * 2], np.int16)).max() > 1500:
            self.mic_loud_at = time.time()
        for kind, data in self.vad.feed(pcm):
            if kind == "voiced" and data >= config.BARGE_IN_MS and self.speaking():
                await self.barge_in()
            elif kind == "start":
                self.speech_start_t = self.t() - len(data) / 2 / config.MIC_RATE
                await self.stt.audio(data)
            elif kind == "audio":
                await self.stt.audio(data)
            elif kind == "end":
                asyncio.create_task(self.stt.end_turn())

    async def _stt_partial(self, text: str):
        self.hub.dash({"type": "partial", "text": text})

    async def _stt_final(self, text: str):
        t0 = self.speech_start_t if self.speech_start_t is not None else self.t()
        self.speech_start_t = None
        t1 = self.t()
        self.last_heard = time.time()
        r = self.open_req
        ev = {"type": "wearer", "text_hi": text, "t": round(t0, 2), "t_end": round(t1, 2),
              "reply_to": r["id"] if r else None}
        words = text.strip().split()
        if len(words) <= 4 and any(w in text for w in SNOOZE_WORDS):
            self.emit({**ev, "intent": "snooze"})
            self.snooze_until = time.time() + config.SNOOZE_S
            self.say(*PHRASES["snooze"], kind="snooze_ack")
            return
        bare = text.strip(" ?।.!,")
        if self.current_say and len(words) <= 4 and (any(w in text for w in REPEAT_WORDS) or bare == "क्या"):
            self.emit({**ev, "intent": "repeat"})
            self.say(self.current_say["text_hi"], self.current_say["text_en"], "repeat", self.current_say.get("code", ""),
                     self.current_say.get("request_id", ""))
            return
        ctx = {"assistant_last_said": (self.current_say or {}).get("text_en"),
               "open_request": ({"kind": r["kind"], "asked": r["en"],
                                 **({"doubtful_step": self.reviews[r["review_id"]]["doubt_en"]}
                                    if r.get("review_id") in self.reviews else {})} if r else None),
               "scene": {k: v for k, v in self.scene.items() if k != "history"},
               "recent_steps": self.scene.get("history", [])[-5:], "wearer_told_us": self.known[-5:],
               "task_context_from_wearer": self.task_context}
        norm = text.replace("-", " ").replace("‐", " ")   # STT writes "कौन-सा"
        asks_back = "?" in text or any(w in norm.split() for w in ("क्या", "कौन", "कैसे", "कहाँ", "क्यों", "कब", "कितना", "कितने"))
        content = [w for w in (x.strip(" ?।.!,") for x in words) if w and w not in HESITATIONS]
        if r and r["kind"] in ASK_KINDS and not content:
            # only "उह…" – they are still thinking; keep the question open for the real answer
            self.emit({**ev, "intent": "hesitation"})
            return
        pre_acked = False
        if r and r["kind"] == "question" and len(words) >= 2 and not asks_back and self.open_req is r:
            # a plain answer to a plain question: acknowledge at once (~0.3 s) instead of after the model (~2 s);
            # the understanding and the label still happen right after
            self.say(*PHRASES["noted"], kind="ack")
            pre_acked = True
        looks = (not (r and r.get("review_id"))) and any(w in norm for w in LOOK_WORDS) and \
            (any(w in norm.split() for w in DEICTIC) or "?" in text)
        if looks:
            res, dt = await self.brain.look_and_answer(text, ctx, self.hub.best_frame("head"), self.hub.best_frame("wrist"))
            if res and res.get("object"):
                obj = res["object"]
                self.known.append(f'object in hand: {obj.get("name")} ({obj.get("colour")}, {obj.get("state")})')
                self.emit({"type": "object_identified", "object": obj, "asked_hi": text,
                           "video_span": [round(max(0, t0 - 2), 2), round(t1, 2)], "confidence": obj.get("confidence")})
            if not res:
                res, dt = await self.brain.understand(text, ctx)
        else:
            res, dt = await self.brain.understand(text, ctx)
        if dt:
            self.stats["latency_turn"].append(round(dt, 2))
        res = res or {"intent": "answer" if r and r["kind"] in ASK_KINDS else "other"}
        self.emit({**ev, "intent": res.get("intent"), "text_en": res.get("answer_en"), "labels": res.get("labels"),
                   "understand_latency_s": round(dt, 2)})
        intent = res.get("intent")
        rv = self.reviews.get(r.get("review_id")) if r else None
        if rv is not None and intent not in ("snooze", "repeat") and not (intent == "question" or
                                                                         (asks_back and len(words) <= 6)):
            self._review_answer(r, rv, text, res, t0, t1)
            return
        lr = self.last_review
        if lr and r is None and time.time() - lr["closed_at"] < 15 and intent in ("answer", "other") and not asks_back:
            # the right way said a moment after the review closed: add it to that review instead of losing it
            lab = res.get("labels") or {}
            self.emit({"type": "review_more", "request_id": lr["request_id"], "said_hi": text,
                       "said_en": res.get("answer_en"), "t": round(t0, 2), "t_end": round(t1, 2),
                       "correct_way": lab.get("correct_way") or res.get("answer_en") or text,
                       "show_span": [round(t1, 2), round(t1 + 20, 2)] if lab.get("will_show") else None})
            self.last_review = None
            return
        la = self.last_answer
        if r is None and la and time.time() - la["t"] < 8 and la.get("code") in self.task_context and \
                intent in ("answer", "other") and not asks_back:
            # the rest of an opening answer arrived just after the question closed ("उह… टीशर्ट, ड्रेस")
            r = {"id": la["request_id"], "code": la["code"], "kind": "question"}
        if r and r["kind"] == "question" and self.open_req is not r and la and la["request_id"] == r["id"]:
            # The wearer paused mid-answer ("उह…") and the rest arrived as a second turn while the first was
            # being understood: add it to the same annotation, don't acknowledge twice.
            self.emit({"type": "annotation_more", "request_id": r["id"], "answer_hi": text,
                       "answer_en": res.get("answer_en"), "labels": res.get("labels") or {},
                       "answered_at": [round(t0, 2), round(t1, 2)]})
            if r["code"] in self.task_context:
                # the rest of an opening answer: it often holds the real task ("…समेट रहा हूँ। फोल्ड कर रहा हूँ")
                more = res.get("answer_en") or text
                self.task_context[r["code"]] = f'{self.task_context[r["code"]]}; {more}'
                self.emit({"type": "task_context", "key": r["code"], "value_en": self.task_context[r["code"]],
                           "said_hi": text})
                asyncio.create_task(self._make_plan())
            return
        if r and r["kind"] == "question" and self.open_req is not r:
            r = None  # that question was already closed (timed out) – treat as a fresh remark
        if r and r["kind"] == "question" and intent in ("answer", "other", "done"):
            self.last_answer = {"request_id": r["id"], "t": time.time(), "code": r["code"]}
            self.stats["answered"] += 1
            self.emit({"type": "annotation", "request_id": r["id"], "about": r["code"], "question_en": r["en"],
                       "answer_hi": text, "answer_en": res.get("answer_en"), "labels": res.get("labels") or {},
                       "video_span": r["video_span"], "answered_at": [round(t0, 2), round(t1, 2)]})
            self.close_request("answered")
            ans = res.get("answer_en") or text          # the model sometimes leaves the summary empty: keep their words
            self.known.append(f'{r["en"]} -> {ans}')
            if any(q[0] == r["code"] for q in OPENING_QUESTIONS):
                self.task_context[r["code"]] = ans
                self.emit({"type": "task_context", "key": r["code"], "value_en": ans, "said_hi": text})
                asyncio.create_task(self._make_plan())   # refine the expectations with every opening answer
            if not pre_acked:
                self.say(*PHRASES["noted"], kind="ack")
        elif intent == "answer" and not r and res.get("answer_en") and len(words) >= 3:
            # the wearer explained something without being asked – just as valuable as an answered question
            self.known.append(res["answer_en"])
            self.emit({"type": "annotation", "request_id": None, "about": "volunteered", "question_en": None,
                       "answer_hi": text, "answer_en": res.get("answer_en"), "labels": res.get("labels") or {},
                       "video_span": [round(max(0, t0 - 8), 2), round(t1, 2)], "answered_at": [round(t0, 2), round(t1, 2)]})
        elif intent == "done" and r:
            self.vision_check_now.set()  # wearer says it's done – check the video right away; words alone don't close it
        elif intent == "snooze":
            self.snooze_until = time.time() + config.SNOOZE_S
            self.say(*PHRASES["snooze"], kind="snooze_ack")
        elif res.get("reply_hi") and (intent == "question" or
                                      (len(words) >= 3 and text.strip(" ?।.!,").lower() not in FILLERS)):
            # "ठीक है" / "ओके" / "हाँ" are the wearer acknowledging – answering them is just chatter
            self.say(res["reply_hi"], res.get("reply_en") or "", "reply")

    async def _make_plan(self):
        ctx = dict(self.task_context)
        plan, dt = await self.brain.plan_task(ctx)
        if plan and ctx == self.task_context:      # ignore an older plan if a newer answer came in meanwhile
            self.task_plan = plan
            self.emit({"type": "task_plan", "plan": plan, "from": ctx, "latency_s": round(dt, 2)})

    def finish_session(self):
        """Stop pressed: close whatever is still open, so nothing is lost from the record."""
        if self.open_req:
            r = self.open_req
            self.close_request("open_at_end")
            if r.get("review_id"):
                self._finish_review(r["review_id"])
        for rid in list(self.reviews):
            self._finish_review(rid)
        for d in self.doubt_queue:   # flagged but never asked: stays low confidence in the dataset
            self.emit({"type": "review", "request_id": None, "code": d["code"], "doubt_en": d["what_en"],
                       "video_span": d["span"], "flagged_at": d["flagged_t"], "confidence": "low", "statements": [],
                       "verdict": None, "reason": None, "correct_way": None, "show_span": None, "asked_hi": None})
        self.doubt_queue = []

    async def warm_up(self):
        """Open the speech sockets before the wearer's first word, so the first reply isn't slower."""
        try:
            await self.stt.connect()
            await self.tts.connect()
        except Exception as e:
            log.warning("warm-up failed: %s", e)

    # ------------------------------------------------------------------ low-confidence reviews
    def _review_answer(self, r: dict, rv: dict, text: str, res: dict, t0: float, t1: float):
        """The wearer answered "was this step right?" or "what is the right way?" – keep their exact words."""
        lab = res.get("labels") or {}
        rv["statements"].append({"t": [round(t0, 2), round(t1, 2)], "asked_en": r["en"], "said_hi": text,
                                 "said_en": res.get("answer_en")})
        if lab.get("verdict") and rv["verdict"] in (None, "unsure"):
            rv["verdict"] = lab["verdict"]   # the first clear verdict stands ("hurry" isn't overwritten by "wrong")
        for k in ("reason", "correct_way"):
            if lab.get(k):
                rv[k] = lab[k]
        if lab.get("will_show"):
            rv["show_span"] = [round(t1, 2), round(t1 + 20, 2)]  # they're demonstrating the right way on camera
        if self.open_req is r:
            self.close_request("answered")
        self.stats["reviews_answered"] += 1
        if r["kind"] == "review" and rv["verdict"] in ("wrong", "hurry", "unsure") and not rv["correct_way"]:
            # it wasn't right – ask for the right way, so the dataset holds both the wrong and the correct version
            self.open_request("followup", r["code"], *FOLLOWUP_RIGHT_WAY, "answer", span=rv["video_span"])
            self.open_req["review_id"] = rv["request_id"]
            return
        self._finish_review(rv["request_id"])
        self.say(*REVIEW_THANKS, kind="ack")

    def _finish_review(self, rid: str):
        rv = self.reviews.pop(rid, None)
        if not rv:
            return
        v = rv["verdict"]
        # the wearer has spoken about this kind of doubt: don't ask it again this session (unanswered: a while later)
        self.doubt_seen[rv["code"]] = time.time() + (120 if rv["statements"] else 90)
        self.doubt_queue = [d for d in self.doubt_queue if d["code"] != rv["code"]]
        rv["confidence"] = ("confirmed_correct" if v == "correct" else
                            "confirmed_wrong_with_fix" if v in ("wrong", "hurry") and rv["correct_way"] else
                            "confirmed_wrong" if v in ("wrong", "hurry") else "low")
        if rv["statements"]:
            self.known.append(f'{rv["doubt_en"]} -> {v}: {rv["reason"] or ""} {rv["correct_way"] or ""}'.strip())
        self.emit({**rv, "t": round(self.t(), 2)})
        self.last_review = {"request_id": rv["request_id"], "closed_at": time.time()} if rv["statements"] else None

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        r = self.open_req
        lv, lt = self.stats["latency_vision"], self.stats["latency_turn"]
        return {
            "t": round(self.t(), 1), "assistant_on": self.assistant_on, "speaking": self.speaking(),
            "snoozed": time.time() < self.snooze_until, "open_request": {k: r[k] for k in ("id", "kind", "code", "en", "verify", "attempts")} if r else None,
            "issues": list(self.monitor.issues().keys()), "usable": self.monitor.summary(),
            "fps": {k: round(self.monitor.fps(k), 1) for k in ("head", "wrist")},
            "scene": {k: v for k, v in self.scene.items() if k != "history"},
            "stats": {k: v for k, v in self.stats.items() if not k.startswith("latency") and k != "confidence"},
            "confidence_now": self.prev_conf,
            "latency": {"vision_p50": sorted(lv)[len(lv) // 2] if lv else None, "turn_p50": sorted(lt)[len(lt) // 2] if lt else None},
            "openai": {**self.brain.usage, "usd": round(self.brain.cost_usd(), 4), "enabled": self.brain.enabled, "last_error": self.brain.last_error},
            "speko": {"enabled": self.voice_on, "stt_error": self.stt.last_error, "tts_error": self.tts.last_error, "stt_route": self.stt.route},
        }
