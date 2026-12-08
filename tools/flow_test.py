"""Flow test: runs the real assistant logic through the whole agreed conversation, without phones.

    uv run python tools/flow_test.py            # real OpenAI for understanding Hindi answers + planning
    uv run python tools/flow_test.py --offline  # no network at all (rule-based stand-ins)
    uv run python tools/flow_test.py --speed 3  # run 3x faster than real time (default 2)

What is real: the dialogue rules (copilot/dialogue.py): when to speak, priorities, gaps, follow-through, opening
questions, low-confidence reviews and follow-ups, snooze, labels. With network: the Hindi understanding and
the task plan come from the real model.
What is simulated: the cameras (a scripted "world": hands visible or not, wrist covered, cloth on the floor,
cloth put apart), the scene model's answers about that world, and the wearer, who answers like the agreed script.

The agreed flow it checks, in order:
  1. Opening: task → things used → where things go when done; answers saved; expectations (plan) built.
  2. Wearer looks up → "हाथ नहीं दिख रहे…" ("I can't see your hands…") → looks down → verified done + "बढ़िया" ("great").
  3. Cloth dropped on the floor → low confidence (score < 0.4) → "is this right?" → "no, it's wrong" →
     "तो सही तरीका क्या है?" ("then what's the right way?") → right way told + shown → review saved (wrong + fix).
  4. Wrist camera covered → correction → uncovered → verified.
  5. Cloth put apart on purpose → asked → "yes, that's right" → review saved as correct, no follow-up.
  6. Wearer asks "ये क्या है?" ("what is this?") → object identified and answered.
  7. Wearer says "बाद में" ("later") → snooze acknowledged → silence while snoozed, even when hands go out of view.
Writes reports/flow-test-<time>.md with the transcript and a pass/fail list.
"""
import argparse
import asyncio
import json
import sys
import time as _time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from copilot import config  # noqa: E402
from copilot import dialogue as D  # noqa: E402


# ---------------------------------------------------------------- virtual clock
class Clock:
    def __init__(self, speed: float):
        self.speed, self.r0 = speed, _time.time()
        self.v0 = self.r0

    def time(self) -> float:
        return self.v0 + (_time.time() - self.r0) * self.speed


class TimeShim:
    """Stands in for the `time` module inside copilot.dialogue so its timers run on the virtual clock."""
    def __init__(self, clock):
        self.clock = clock

    def time(self):
        return self.clock.time()

    def __getattr__(self, k):
        return getattr(_time, k)


# ---------------------------------------------------------------- simulated world (what the cameras see)
class World:
    def __init__(self, clock):
        self.clock = clock
        self.state = {"hands_visible": True, "wrist_covered": False, "cloth_on_floor": False, "cloth_apart": False}
        self.since = {k: 0.0 for k in self.state}

    def set(self, k, v):
        if self.state[k] != v:
            self.state[k], self.since[k] = v, self.clock.time()

    def held(self, k, v, secs):
        return self.state[k] == v and self.clock.time() - self.since[k] >= secs


class FakeMonitor:
    """Replaces the pixel checks: problems come from the world state, with the same 3 s persistence."""
    def __init__(self, world):
        self.w = world
        self.hist, self.issue_since, self.lock = {}, {}, __import__("threading").Lock()
        self.usable_s = {"head": 0.0, "wrist": 0.0, "both": 0.0}

    def issues(self):
        out, now = {}, self.w.clock.time()
        if not self.w.state["hands_visible"] and now - self.w.since["hands_visible"] >= config.ISSUE_PERSIST_S:
            out["head_no_hands"] = {"role": "head", "urgent": True, "duration": now - self.w.since["hands_visible"]}
        if self.w.state["wrist_covered"] and now - self.w.since["wrist_covered"] >= config.ISSUE_PERSIST_S:
            out["wrist_blocked"] = {"role": "wrist", "urgent": True, "duration": now - self.w.since["wrist_covered"]}
        return out

    def check(self, verify, since_ms):
        kind, _, arg = verify.partition(":")
        hold = config.VERIFY_HOLD_S
        if kind in ("hands_visible", "hands_center"):
            return self.w.held("hands_visible", True, hold) and self.w.since["hands_visible"] * 1000 >= since_ms - 1
        if kind == "clear":
            return self.w.held("wrist_covered", False, hold) and self.w.since["wrist_covered"] * 1000 >= since_ms - 1
        return False

    def hands_idle(self, *a):
        return True

    def window(self, *a):
        return []

    def second_rows(self, t):
        return []

    def summary(self):
        return {"head": 100.0, "wrist": 100.0, "both": 100.0, "seconds": 0}

    def fps(self, role, seconds=3):
        return 15.0


class FakeSession:
    def __init__(self, clock):
        self.clock, self.t0 = clock, clock.time()
        self.assistant_on = True
        self.events = []

    def t(self, hub_ms=None):
        return self.clock.time() - self.t0

    def event(self, ev):
        self.events.append(ev)

    def quality(self, row):
        pass

    def assistant_audio(self, pcm):
        pass

    def assistant_cut(self):
        pass


class FakeHub:
    def __init__(self, clock):
        self.session = FakeSession(clock)
        self.latest = {"head": b"jpeg", "wrist": b"jpeg"}

    def dash(self, m):
        pass

    async def to_head(self, m):
        pass

    async def to_head_audio(self, p):
        pass

    def best_frame(self, role, seconds=1.5):
        return b"jpeg"


# ---------------------------------------------------------------- scripted scene model
def scripted_look(world: World, copilot):
    async def look(head, wrist, ctx, earlier=None):
        await asyncio.sleep(1.2 / world.clock.speed)   # pretend latency
        st = world.state
        scene = {"task": "folding clothes", "task_step": "folding a cloth on the bed", "objects_in_hand": ["blue checked shirt"],
                 "objects_in_view": ["pile of clothes", "folded stack on the left"], "hands_visible_head": st["hands_visible"],
                 "grip_visible_wrist": not st["wrist_covered"], "where_things_are": "folded stack: left of bed",
                 "step_confidence": 0.85, "confidence_reason": None}
        res = {"scene": scene, "issue": None, "question": None, "doubt": None, "verify_answers": {}}
        if world.held("cloth_on_floor", True, 2):
            scene.update(step_confidence=0.3, confidence_reason="a cloth lies on the floor, not on the stack")
            res["doubt"] = {"code": "hygiene_safety", "what_en": "A cloth was dropped on the floor and left there",
                            "say_en": "A cloth fell on the floor. Should it stay there?",
                            "say_hi": "ये कपड़ा नीचे गिरा है, ऐसे ही रहने दें?", "since_s": 4}
        elif world.held("cloth_apart", True, 2):
            scene.update(step_confidence=0.35, confidence_reason="one folded cloth placed away from the stack")
            res["doubt"] = {"code": "placed_apart", "what_en": "One folded cloth was put far from the stack on the left",
                            "say_en": "You kept this cloth apart. Is that right?",
                            "say_hi": "ये कपड़ा अलग रखा, ये सही है?", "since_s": 4}
        if ctx.get("pending_verify"):
            rid = next(iter(ctx["pending_verify"]))
            res["verify_answers"] = {rid: not st["wrist_covered"] and st["hands_visible"]}
        return res, 1.2
    return look


async def scripted_object(text, ctx, head, wrist):
    await asyncio.sleep(0.5)
    return ({"intent": "question", "object": {"name": "blue checked cotton shirt", "kind": "shirt", "colour": "blue",
             "pattern_material": "checked cotton", "state": "half-folded", "which_hand": "right", "confidence": "high"},
             "answer_en": "A blue checked cotton shirt", "labels": {}, "reply_hi": "ये नीली चेक वाली सूती शर्ट है।",
             "reply_en": "This is a blue checked cotton shirt."}, 0.5)


# ---------------------------------------------------------------- offline stand-ins for the language model
async def offline_understand(text, ctx):
    r = (ctx.get("open_request") or {})
    labels = {}
    if r.get("kind") in ("review", "followup"):
        if "नहीं" in text or "गलत" in text:
            labels["verdict"] = "wrong"
        elif "सही" in text or "हाँ" in text:
            labels["verdict"] = "correct"
        if r.get("kind") == "followup" or "रखना है" in text:
            labels["correct_way"] = text
        labels["will_show"] = "दिखाता" in text
    intent = "question" if text.strip().endswith("?") and not r else "answer"
    return ({"intent": intent, "answer_en": text, "labels": labels, "reply_hi": None, "reply_en": None}, 0.2)


async def offline_plan(tc):
    return ({"task": tc.get("task"), "steps": ["fold", "stack"], "where_things_belong": [tc.get("done_state", "")],
             "done_right_looks_like": ["one neat stack"], "watch_for": ["cloth on the floor"]}, 0.2)


# ---------------------------------------------------------------- the wearer
class Wearer:
    """Answers like the agreed script, ~2 s after the assistant finishes a line."""
    def __init__(self, copilot, clock, world):
        self.c, self.clock, self.world = copilot, clock, world
        self.log = []

    async def say(self, text, delay=2.0):
        await asyncio.sleep(delay / self.clock.speed)
        self.c.speech_start_t = self.c.t()
        await asyncio.sleep(1.2 / self.clock.speed)               # time spent talking
        self.log.append((round(self.c.t(), 1), text))
        await self.c._stt_final(text)

    def react(self, kind, hi, en, code):
        e = en.lower()
        reply = None
        if code == "task":
            reply = "कपड़े फोल्ड कर रहा हूँ"
        elif code == "items":
            reply = "शर्ट, तौलिया, दुपट्टा और बेडशीट"
        elif code == "done_state":
            reply = "सारे फोल्ड कपड़े बाईं तरफ एक के ऊपर एक रखूँगा"
        elif kind == "review" and code == "hygiene_safety":
            reply = "नहीं, ये गलत है, गलती से गिर गया"
        elif kind == "followup":
            reply = "इसे उठा के बाईं तरफ स्टैक पे रखना है, मैं दिखाता हूँ"
            asyncio.get_event_loop().call_later(5 / self.clock.speed, self.world.set, "cloth_on_floor", False)
        elif kind == "review" and code == "placed_apart":
            reply = "हाँ ये सही है, ये दुपट्टा अलग धोने के लिए है"
            asyncio.get_event_loop().call_later(3 / self.clock.speed, self.world.set, "cloth_apart", False)
        elif kind == "question":
            reply = "ये अलमारी में रखने के लिए है"
        elif kind in ("correction", "reminder") and "hands" in e:
            asyncio.get_event_loop().call_later(2 / self.clock.speed, self.world.set, "hands_visible", True)
        elif kind in ("correction", "reminder") and "wrist" in e:
            asyncio.get_event_loop().call_later(2 / self.clock.speed, self.world.set, "wrist_covered", False)
        if reply:
            asyncio.create_task(self.say(reply))


# ---------------------------------------------------------------- run
async def main(args):
    clock = Clock(args.speed)
    D.time = TimeShim(clock)
    config.VISION_INTERVAL_S = config.VISION_INTERVAL_S / args.speed
    world = World(clock)
    hub = FakeHub(clock)
    c = D.Copilot(hub)
    c.voice_on = False
    c.monitor = FakeMonitor(world)
    c.reset()
    c.speaking = lambda: False
    c.brain.look = scripted_look(world, c)
    c.brain.look_and_answer = scripted_object
    if args.offline or not c.brain.enabled:
        c.brain.understand = offline_understand
        c.brain.plan_task = offline_plan
    wearer = Wearer(c, clock, world)
    said = []
    orig_say = c.say

    def say(hi, en, kind, code="", request_id="", extra=None):
        said.append((round(c.t(), 1), kind, code, hi, en))
        orig_say(hi, en, kind, code, request_id, extra)
        wearer.react(kind, hi, en, code)
    c.say = say

    timeline = [  # (virtual second, action)
        (55, lambda: world.set("hands_visible", False)),                 # looks up at the door
        (95, lambda: world.set("cloth_on_floor", True)),                 # drops a cloth and leaves it
        (165, lambda: world.set("wrist_covered", True)),                 # sleeve over the wrist camera
        (200, lambda: world.set("cloth_apart", True)),                   # puts one cloth apart, on purpose
        (250, lambda: asyncio.create_task(wearer.say("ये क्या है?", 0))),
        (275, lambda: asyncio.create_task(wearer.say("बाद में", 0))),
        (290, lambda: world.set("hands_visible", False)),                # looks away while snoozed
    ]
    end_t = 320
    loop_task = asyncio.create_task(c.run())
    done_steps = set()
    print(f"running {end_t} s of session time at {args.speed}x …")
    while c.t() < end_t:
        await asyncio.sleep(0.1)
        for i, (t, fn) in enumerate(timeline):
            if i not in done_steps and c.t() >= t:
                done_steps.add(i)
                fn()
    c.finish_session()
    loop_task.cancel()

    ev = hub.session.events
    checks = evaluate(ev, said)
    write_report(args, ev, said, wearer.log, checks)
    return all(ok for _, ok, _ in checks)


def evaluate(ev, said):
    def first(pred, after=-1):
        return next((i for i, e in enumerate(ev) if i > after and pred(e)), None)
    types = lambda t: [e for e in ev if e["type"] == t]
    checks = []

    def add(name, ok, info=""):
        checks.append((name, bool(ok), info))

    q = [s for s in said if s[1] == "question" and s[2] in ("task", "items", "done_state")]
    add("1a. Opening questions asked in order: task → items → done_state",
        [s[2] for s in q][:3] == ["task", "items", "done_state"], " → ".join(f"{s[0]}s {s[2]}" for s in q))
    tc = {e["key"]: e["value_en"] for e in types("task_context")}
    add("1b. All three opening answers saved as task context", len(tc) == 3, json.dumps(tc, ensure_ascii=False))
    add("1c. Expectations (task plan) built from the answers", types("task_plan"),
        json.dumps((types("task_plan") or [{}])[-1].get("plan", {}), ensure_ascii=False)[:200])
    other_before = [s for s in said if s[1] in ("question", "review") and s[2] not in ("task", "items", "done_state")
                    and q and s[0] < q[-1][0]]
    add("1d. Nothing else asked before the opening questions finished", not other_before, str(other_before))

    hn = [s for s in said if s[2] == "head_no_hands" and s[1] == "correction"]
    hd = [e for e in types("request_done") if e["code"] == "head_no_hands"]
    add("2a. Looked up → 'हाथ नहीं दिख रहे…' (I can't see your hands…)", hn, f"said at {[s[0] for s in hn]}")
    add("2b. Looked down → verified done + 'बढ़िया' (great)", hd and any(s[1] == "ack" and s[0] >= hd[0]["t"] - 0.5 for s in said),
        f"done after {hd[0]['seconds_to_outcome'] if hd else '-'} s")

    lc = [e for e in types("low_confidence") if e["code"] == "hygiene_safety"]
    add("3a. Cloth on the floor → low confidence flagged with score < 0.4",
        lc and (lc[0].get("step_confidence") or 0) < 0.4, f"{lc[0]['video_span'] if lc else '-'} score {lc[0].get('step_confidence') if lc else '-'}")
    rq = [s for s in said if s[1] == "review" and s[2] == "hygiene_safety"]
    fu = [s for s in said if s[1] == "followup"]
    add("3b. Asked whether it is right", rq, rq[0][3] if rq else "")
    add("3c. Answer 'no, it's wrong' → follow-up 'तो सही तरीका क्या है?' (then what's the right way?)", fu, fu[0][3] if fu else "")
    rv = [e for e in types("review") if e["code"] == "hygiene_safety"]
    r0 = rv[0] if rv else {}
    add("3d. Review saved: verdict wrong/hurry + right way + exact statements + span",
        r0.get("verdict") in ("wrong", "hurry") and r0.get("correct_way") and len(r0.get("statements", [])) >= 2 and r0.get("video_span"),
        f'verdict={r0.get("verdict")} right_way={r0.get("correct_way")} statements={len(r0.get("statements", []))} '
        f'confidence={r0.get("confidence")} show_span={r0.get("show_span")}')

    wb = [s for s in said if s[2] == "wrist_blocked" and s[1] == "correction"]
    wd = [e for e in types("request_done") if e["code"] == "wrist_blocked"]
    add("4. Wrist covered → correction → uncovered → verified done", wb and wd,
        f"said at {[s[0] for s in wb]}, done after {wd[0]['seconds_to_outcome'] if wd else '-'} s")

    pa = [e for e in types("review") if e["code"] == "placed_apart"]
    fu_after = [s for s in said if s[1] == "followup" and pa and s[0] > pa[0].get("flagged_at", 0)]
    add("5. Cloth put apart on purpose → asked → 'that's right' → saved as correct, no follow-up",
        pa and pa[0].get("verdict") == "correct" and not fu_after,
        f'verdict={pa[0].get("verdict") if pa else "-"} confidence={pa[0].get("confidence") if pa else "-"}')

    ob = types("object_identified")
    rep = [s for s in said if s[1] == "reply" and "शर्ट" in s[3]]
    add("6. 'ये क्या है?' (what is this?) → object identified and answered", ob and rep, rep[0][3] if rep else "")

    sn = [s for s in said if s[1] == "snooze_ack"]
    after = [s for s in said if sn and s[0] > sn[0][0] + 0.5]
    add("7. 'बाद में' (later) → snooze acknowledged, then silence (even with hands out of view)", sn and not after,
        f"snoozed at {sn[0][0] if sn else '-'}; spoken after: {after}")

    dup = {}
    for s in said:
        if s[1] in ("question", "review", "followup"):
            dup[s[3]] = dup.get(s[3], 0) + 1
    add("8. No question asked more than twice (no loops)", all(v <= 2 for v in dup.values()),
        json.dumps({k: v for k, v in dup.items() if v > 1}, ensure_ascii=False))
    return checks


def write_report(args, ev, said, wearer_log, checks):
    lines = [f"# Flow test – {_time.strftime('%Y-%m-%d %H:%M')}", "",
             f"Mode: {'offline stand-ins' if args.offline else 'real OpenAI for understanding + plan'}; speed {args.speed}x; "
             "cameras and scene model scripted.", "", "## Result", ""]
    for name, ok, info in checks:
        lines.append(f"- {'✅' if ok else '❌'} {name}" + (f"  \n  `{info}`" if info else ""))
    lines += ["", "## Conversation (session seconds)", ""]
    conv = [(s[0], f"🤖 [{s[1]}] {s[3]}  ({s[4]})") for s in said] + [(t, f"👷 {x}") for t, x in wearer_log]
    lines += [f"- {t:6.1f}  {x}" for t, x in sorted(conv, key=lambda c: c[0])]
    lines += ["", "## Saved labels", ""]
    for e in ev:
        if e["type"] in ("task_context", "task_plan", "low_confidence", "review", "object_identified", "annotation",
                         "request_done", "request_failed"):
            lines.append(f"- {e.get('t')}: `{json.dumps(e, ensure_ascii=False)[:400]}`")
    out = ROOT / "reports" / f"flow-test-{_time.strftime('%Y%m%d-%H%M%S')}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:len(checks) + 7]))
    print(f"\nFull transcript: {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--speed", type=float, default=2.0)
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    ok = asyncio.run(main(a))
    sys.exit(0 if ok else 1)
