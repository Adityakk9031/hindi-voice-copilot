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
If Context has `earlier_head` images, they are older head-camera frames (oldest first) sent BEFORE the two live ones,
so you can see where things were taken from and where they ended up.
Image 1 (live) = head camera on the forehead, looking down: it should show both hands and the work area.
Image 2 (live) = wrist camera strapped UNDER the right wrist, looking along the palm toward the fingers. It sees the hand and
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
- LOW-CONFIDENCE MOMENTS ("doubt"): the dataset must record not only what was done, but whether it was the right way.
  Watch for a step that looks unusual for this kind of household task, compared with how it is normally done and
  with how the wearer did it earlier (`last_steps`, `where_things_are`, earlier frames). Examples:
    cooking: a jar/box (salt, oil, spice) taken from its place and not put back; lid left open; flame left on;
             ingredient added in an unusual order or amount.
    chopping: vegetables cut in several places instead of on the board; cut pieces put on a bare surface;
             knife left at the edge; peel mixed with the cut pieces.
    cleaning / dishes: a dirty item put with clean ones; a spot skipped; water left running.
    laundry / folding: a cloth dropped on the floor; a folded cloth put away from the stack; folded differently
             from the others; a cloth left half-folded; inside-out or creased item stacked anyway.
    any task: a tool or object put somewhere other than where it came from; a step skipped or done out of order;
             something that could be a hygiene or safety problem.
  `task_expectations` (when present) is the plan made from the worker's own description: normal steps, where
  things belong, what a correct result looks like, and slips to watch for. Score the CURRENT moment against it:
  scene.step_confidence = 0.0–1.0, how sure you are that what you see now matches the correct way
  (0.8–1.0 on track – an unfinished step that is going normally counts as on track; 0.5–0.7 can't tell from these
  frames; below 0.4 only when something VISIBLE goes against the expectations, e.g. an item on the floor, put away
  from where it belongs, left half-done while moving on). Not knowing the cloth's name is not a reason to lower it.
  Give scene.confidence_reason in a few English words whenever step_confidence < 0.7.
  A doubt should usually come with step_confidence below 0.4.
  `task_context_from_wearer` is what the worker said at the start (task, things used, where things go when done):
  a step that goes against it (e.g. they said folded clothes go on the left, one is put on the right) is a doubt.
  STRONGEST SIGNALS – these are ALWAYS a doubt, whatever the task is called (even "gathering"/"collecting") and even if
  the plan does not mention them, unless the wearer said that is where the thing belongs:
    * a task item (cloth, utensil, food, tool, box) is now ON THE FLOOR, or was thrown/tossed/dropped, when it was in
      hand, on the lap, bed, table or pile before (compare `earlier_head` frames and `where_things_are`)
      -> code "hygiene_safety", step_confidence 0.2–0.3. Things already lying on the floor in the very first look as
      the pile being worked from do not count.
    * finished items (folded clothes, cut pieces, washed dishes) kept in two or more separate places instead of one
      stack/bowl/rack, or one put down away from the others -> code "placed_apart", step_confidence 0.3.
      This holds on the SAME surface too: two folded clothes lying in different spots of the bed/table (not on top of
      each other) are "placed apart". Count the folded items you see and where each one lies.
    * a cloth/item left half-done (half-folded, crumpled, partly cut) and put down or stacked while the wearer moves
      on to the next one -> code "left_unfinished", step_confidence 0.3.
      Look hard at EVERY cloth lying on a stack or put down, especially the TOP one. NEATLY FOLDED = flat rectangle,
      straight edges, layers lying evenly. NOT folded properly = lumpy, bunched or wrinkled heap, sleeves or corners
      sticking out, uneven loose layers, edges not lined up, bigger/odd shape than the others. If it is not clearly a
      neat rectangle, call it "not folded properly" in where_things_are and raise "left_unfinished" – do not call a
      loose heap "folded".
    * an item thrown or tossed (it jumped far between the earlier frames and now, landing crumpled or scattered
      rather than placed) -> "not_put_back" or "placed_apart".
  The big sheet covering the bed or floor under the work (e.g. a brown floral bedsheet, a blanket the wearer sits on) is
  the WORK SURFACE, not a task item: never count it as a cloth, never call it unfolded, dropped or apart.
  Write such items in `where_things_are` as e.g. "red cloth: ON FLOOR (dropped)" or "gray shirt: folded, APART from stack".
  `doubts_already_asked` lists doubts the assistant already asked about: do not raise the SAME item again,
  but a NEW item dropped or put apart is a new event – raise it.
  Raise a doubt only for something you actually see (not a guess), once per event, and NOT for camera problems.
  The worker may have had a good reason (hurry, a habit, a different method), so the question must be neutral and
  curious – never "you did it wrong". Hindi like: "नमक का डिब्बा यहीं रखना है?" / "ये कपड़ा अलग रखा, ये सही है?"
  `since_s` = about how many seconds ago the doubtful step happened (0–60).
- `where_things_are`: keep a short English note of where the main objects/tools were taken from and put down
  (e.g. "salt box: taken from top shelf, now on counter"), updated from the previous one in Context.
- Hindi: Devanagari, at most 8 simple everyday words, polite "आप" not needed – use simple "करो" form, no English words, no technical words.

Write all scene fields in English.
Reply ONLY with JSON:
{{"scene": {{"task": str, "task_step": str,
            "objects_in_hand": [str – specific: kind + colour + pattern/material + state, e.g. "blue checked cotton shirt, half-folded"],
            "objects_in_view": [str – the other main things in the work area, same detail], "hands_visible_head": bool, "grip_visible_wrist": bool,
            "where_things_are": str, "step_confidence": number, "confidence_reason": str|null}},
 "doubt": null | {{"code": one of ["not_put_back", "placed_apart", "left_unfinished", "different_method", "order_changed",
                                   "hygiene_safety", "other"],
                  "what_en": str, "say_en": str, "say_hi": str, "since_s": number}},
 "issue": null | {{"code": one of ["wrist_off_target", "action_out_of_frame", "object_hidden", "work_moved_away", "variation"], "say_en": str, "say_hi": str, "verify": one of [{VERIFY_VOCAB}]}},
 "question": null | {{"about": short_snake_case, "say_en": str, "say_hi": str}},
 "verify_answers": {{"<pending id>": true|false}}}}"""

TURN_SYSTEM = """You help a voice assistant that guides a worker recording first-person video for robot learning.
The worker just spoke (Hindi speech-to-text, may contain recognition errors). Understand it in context.
Intents: answer (answers the assistant's question), done (says they did what was asked), snooze (wants silence / later),
repeat (did not understand / asks to repeat), question (asks the assistant something), other.
Extract useful dataset labels from answers (object names, purpose, quantity, reason, next step) in English.
If open_request.kind is "review" (the assistant asked whether a doubtful step was right) or "followup"
(it asked what the right way is), put these in labels:
  "verdict": "correct" (it was fine / intended) | "wrong" (not the right way) | "hurry" (wrong, done because of hurry
             or a shortcut) | "unsure",
  "reason": why it was done that way (English) or null,
  "correct_way": what should be done / where it belongs (English) – ONLY if the worker said it in THIS reply;
                 never fill it from the doubt, the scene or common sense (then the assistant asks them). Else null,
  "will_show": true if they say they will show it ("मैं दिखाता हूँ", "यहाँ रखते हैं" while doing it), else false.
Use intent "answer" for these replies.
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


PLAN_SYSTEM = """A worker is about to record a household task (first-person video for teaching robots). At the start the
assistant asked them about it; their answers (English, may be partial) are in `task_context_from_wearer`.
Turn this into what a careful observer should expect to see, so later moments can be scored against it.
Use common knowledge of how this task is normally done well at home in India, plus what the worker said
(what they said wins). Keep every list short and concrete (max 6 items each, max 15 words per item), in English.
Reply ONLY with JSON:
{"task": str,
 "steps": [str],                      // the normal order of steps
 "where_things_belong": [str],        // where each main object should start / end up (e.g. "folded clothes: stacked on the left")
 "done_right_looks_like": [str],      // checkable signs of a correct result
 "watch_for": [str]}                  // likely slips worth asking about (not put back, dropped, left unfinished, unhygienic...)"""


EYES_SYSTEM = """You are the eyes and voice of an assistant guiding a worker who records first-person video for robot learning.
The worker just asked something about what they are holding or looking at (Hindi speech-to-text, may have errors).
Images, taken right now: 1 = head camera (forehead, looking down at both hands and the work area);
2 = wrist camera under the right wrist, looking along the palm – best close-up view of what the right hand holds.
"ये / यह / इस / इसका / वो" = the thing in their hands (or the one they look at / point to, if hands are empty).

Identify it as specifically as the images allow: what kind of thing (e.g. shirt, towel, dupatta, pillow cover, onion,
knife, steel bowl, salt box), colour, pattern, material, size, and state (folded, half-folded, wet, cut, open...).
Use both images; say what you are not sure about instead of guessing (confidence: high / medium / low).
Write every "object" field in English (for the dataset). Answer the worker in very short simple Hindi
(Devanagari, max 10 words, everyday words, no English) in reply_hi, plus English in reply_en.
If they asked something else about it (colour, where it goes, what next), answer that, still based on what you see.
Never tell them their work is wrong.
Reply ONLY with JSON:
{"intent": "question", "object": {"name": str, "kind": str, "colour": str, "pattern_material": str, "state": str,
 "which_hand": "left"|"right"|"both"|"none", "confidence": "high"|"medium"|"low"},
 "answer_en": str, "labels": {}, "reply_hi": str, "reply_en": str}"""


def _shrink_b64(jpeg: bytes, width: int | None = None) -> str:
    width = width or config.VISION_IMAGE_W
    img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if img is not None and img.shape[1] > width:
        h = int(img.shape[0] * width / img.shape[1])
        img = cv2.resize(img, (width, h), interpolation=cv2.INTER_AREA)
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

    async def look(self, head_jpeg: bytes | None, wrist_jpeg: bytes | None, context: dict,
                   earlier_head: list[tuple[float, bytes]] | None = None):
        if not self.enabled or not (head_jpeg or wrist_jpeg):
            return None, 0.0
        earlier_head = earlier_head or []
        if earlier_head:
            context = {**context, "earlier_head": [f"{round(ago)} s ago" for ago, _ in earlier_head]}
        content = [{"type": "text", "text": "Context: " + json.dumps(context, ensure_ascii=False)}]
        for jpg in [j for _, j in earlier_head] + [head_jpeg, wrist_jpeg]:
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

    async def plan_task(self, task_context: dict):
        """Opening answers -> expectations of the correct way, used to score every later moment."""
        if not self.enabled:
            return None, 0.0
        msg = json.dumps({"task_context_from_wearer": task_context}, ensure_ascii=False)
        return await self._chat(config.TEXT_MODEL, [{"role": "system", "content": PLAN_SYSTEM},
                                                    {"role": "user", "content": msg}], max_tokens=500)

    async def look_and_answer(self, utterance_hi: str, context: dict, head_jpeg: bytes | None,
                              wrist_jpeg: bytes | None):
        """The wearer asked about the thing in front of them: look again now, at full detail, and answer."""
        if not self.enabled or not (head_jpeg or wrist_jpeg):
            return None, 0.0
        content = [{"type": "text", "text": json.dumps({"worker_said": utterance_hi, **context}, ensure_ascii=False)}]
        for jpg in (head_jpeg, wrist_jpeg):
            if jpg:
                content.append({"type": "image_url", "image_url": {
                    "url": "data:image/jpeg;base64," + _shrink_b64(jpg, 1024), "detail": "high"}})
        return await self._chat(config.VISION_MODEL, [{"role": "system", "content": EYES_SYSTEM},
                                                      {"role": "user", "content": content}],
                                max_tokens=600, effort="low")

    def cost_usd(self) -> float:
        prices = {"gpt-6-luna": (0.10, 0.50), "gpt-5.6-luna": (0.20, 1.20), "gpt-5.4-mini": (0.75, 4.50)}
        pin, pout = prices.get(config.VISION_MODEL, (0.10, 0.50))
        return (self.usage["in"] * pin + self.usage["out"] * pout) / 1e6
