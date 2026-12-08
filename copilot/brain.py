"""Layers 2 and 3: the OpenAI model that looks at the scene and understands the wearer.

One call returns both English (for the dataset) and short Hindi (for Speko to speak),
so there is no separate translation step.
"""
import base64
import json
import time

import cv2
import httpx
import numpy as np

from . import config

VERIFY_VOCAB = (
    "hands_visible:head | hands_center:head | clear:wrist | clear:head | light_ok:head | light_ok:wrist | "
    "sharp:head | sharp:wrist | steady:head | slow | hand:Left | hand:Right | "
    "move:left | move:right | move:up | move:down | vision:<a yes/no question about the next frames, in English>"
)

VISION_SYSTEM = f"""You watch a live first-person recording made to teach robots manual work.
Image 1 = head camera on the forehead, looking down: it should show both hands and the work area.
Image 2 = wrist camera strapped UNDER the right wrist, looking along the palm toward the fingers. It sees the hand and
the held object from below/close up, so a partial, tilted, close or moving view of fingers, palm and cloth is NORMAL and fine.
Only call the wrist camera off-target (wrist_off_target) if it shows no hand and no object at all – e.g. only ceiling,
floor or the body – in this frame AND the head camera shows the right hand actively holding something.
Cloth or the held object filling the wrist view is GOOD (that is the grip), never an issue.
The wearer is a worker with little schooling who speaks Hindi.

Your job: make this recording more useful to someone who was never in the room.
- Fast pixel checks already handle darkness, blur, blocked lenses, shaking and "no hands in the head view" – do NOT raise those.
  Raise only what needs understanding: the wrist camera clearly off-target (see above), the important action or object
  is out of frame or hidden behind the hand, the work moved somewhere the cameras can't see.
- Ask about what the camera cannot show: identity/purpose/amount of objects, why a step is done, what comes next.
- NEVER tell the worker they are doing the task wrong. They know their job. Only fix how it is RECORDED,
  and ASK about what the camera cannot see (which object, what for, how much, why, what next).
- Occasionally (only if the same action has repeated many times the same way) ask for natural variation:
  other hand, a different direction, a different grip.
- Most of the time nothing needs saying: return issue=null and question=null.
- Do not repeat anything in `already_said` or `done`. Never ask about something already in `asked_about`
  or `wearer_told_us` (same object/purpose in other words counts as the same question).
- Hindi: Devanagari, at most 8 simple everyday words, polite "आप" not needed – use simple "करो" form, no English words, no technical words.

Write all scene fields in English.
Reply ONLY with JSON:
{{"scene": {{"task_step": str, "objects_in_hand": [str], "hands_visible_head": bool, "grip_visible_wrist": bool}},
 "issue": null | {{"code": one of ["wrist_off_target", "action_out_of_frame", "object_hidden", "work_moved_away", "variation"], "say_en": str, "say_hi": str, "verify": one of [{VERIFY_VOCAB}]}},
 "question": null | {{"about": short_snake_case, "say_en": str, "say_hi": str}},
 "verify_answers": {{"<pending id>": true|false}}}}"""

TURN_SYSTEM = """You help a voice assistant that guides a worker recording first-person video for robot learning.
The worker just spoke (Hindi speech-to-text, may contain recognition errors). Understand it in context.
Intents: answer (answers the assistant's question), done (says they did what was asked), snooze (wants silence / later),
repeat (did not understand / asks to repeat), question (asks the assistant something), other.
Extract useful dataset labels from answers (object names, purpose, quantity, reason, next step) in English.
Reply (reply_hi/reply_en) only when the worker asked something or clearly expects an answer; for "ok", "yes",
"हाँ", "ठीक है" and other acknowledgements set reply_hi to null.
"ये क्या है?" / "what is this?" means the object in their hands or in view (use scene.objects_in_hand / task_step),
not the assistant's instruction – unless they clearly ask what the assistant meant.
A reply must ANSWER them as a statement, using the scene: never echo their question back, never answer with a question.
If they ask what to do next, suggest the natural next step you can see (e.g. fold the next cloth) – they decide.
If they ask "is this okay?", answer about the recording (hands/cloth visible or not), not about their skill.
Write replies as very short simple Hindi (Devanagari, max 8 words) plus English.
Reply ONLY with JSON:
{"intent": str, "answer_en": str|null, "labels": {}, "reply_hi": str|null, "reply_en": str|null}"""


def _shrink_b64(jpeg: bytes) -> str:
    img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if img is not None and img.shape[1] > config.VISION_IMAGE_W:
        h = int(img.shape[0] * config.VISION_IMAGE_W / img.shape[1])
        img = cv2.resize(img, (config.VISION_IMAGE_W, h), interpolation=cv2.INTER_AREA)
        jpeg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
    return base64.b64encode(jpeg).decode()


class Brain:
    def __init__(self):
        self.enabled = bool(config.OPENAI_API_KEY)
        self.client = httpx.AsyncClient(base_url=config.OPENAI_BASE, timeout=20,
                                        headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"})
        self.usage = {"calls": 0, "in": 0, "out": 0, "errors": 0}
        self.last_error = ""

    async def _chat(self, model: str, messages: list, max_tokens: int = 350,
                    effort: str = "none") -> tuple[dict | None, float]:
        t = time.time()
        try:
            r = await self.client.post("/chat/completions", json={
                "model": model, "messages": messages, "max_completion_tokens": max_tokens,
                "response_format": {"type": "json_object"},
                # Hidden reasoning ate the whole output budget (empty replies) and added ~0.7 s per call (7 Dec test).
                "reasoning_effort": effort})
            r.raise_for_status()
            d = r.json()
            u = d.get("usage", {})
            self.usage["calls"] += 1
            self.usage["in"] += u.get("prompt_tokens", 0)
            self.usage["out"] += u.get("completion_tokens", 0)
            return json.loads(d["choices"][0]["message"]["content"]), time.time() - t
        except Exception as e:  # network, quota, bad JSON – the fast layer keeps working regardless
            self.usage["errors"] += 1
            self.last_error = f"{type(e).__name__}: {str(e)[:200]}"
            return None, time.time() - t

    async def look(self, head_jpeg: bytes | None, wrist_jpeg: bytes | None, context: dict):
        if not self.enabled or not (head_jpeg or wrist_jpeg):
            return None, 0.0
        content = [{"type": "text", "text": "Context: " + json.dumps(context, ensure_ascii=False)}]
        for jpg in (head_jpeg, wrist_jpeg):
            if jpg:
                content.append({"type": "image_url", "image_url": {
                    "url": "data:image/jpeg;base64," + _shrink_b64(jpg), "detail": "low"}})
        return await self._chat(config.VISION_MODEL, [{"role": "system", "content": VISION_SYSTEM},
                                                      {"role": "user", "content": content}],
                                max_tokens=700, effort=config.VISION_EFFORT)

    async def understand(self, utterance_hi: str, context: dict):
        if not self.enabled:
            return None, 0.0
        msg = json.dumps({"worker_said": utterance_hi, **context}, ensure_ascii=False)
        return await self._chat(config.TEXT_MODEL, [{"role": "system", "content": TURN_SYSTEM},
                                                    {"role": "user", "content": msg}], max_tokens=250)

    def cost_usd(self) -> float:
        prices = {"gpt-6-luna": (0.10, 0.50), "gpt-5.6-luna": (0.20, 1.20), "gpt-5.4-mini": (0.75, 4.50)}
        pin, pout = prices.get(config.VISION_MODEL, (0.10, 0.50))
        return (self.usage["in"] * pin + self.usage["out"] * pout) / 1e6
