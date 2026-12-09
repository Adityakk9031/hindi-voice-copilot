"""Collect every session into one record: deliverables/ALL_RECORDS.md (readable) + all_records.json (data).

    uv run python tools/collect_records.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SESS = ROOT / "sessions"
OUT = ROOT / "deliverables"
TR = json.loads((OUT / "translations.json").read_text()) if (OUT / "translations.json").exists() else {}

NOTES = {
    "20261208-003713-with": "First real run: camera corrections only (no conversation yet).",
    "20261208-003835-with": "Started and stopped by mistake (2 s) – no content.",
    "20261208-013910-with": "Early run: corrections and first wearer replies.",
    "20261208-021557-with": "Conversation test: 'what is this?', 'what next?', barge-ins, wrist and head fixes.",
    "20261208-113643-without": "WITHOUT assistant #1 – cloth folding, assistant off.",
    "20261208-113813-with": "WITH assistant short run: wrist off-target fix, object questions, barge-ins.",
    "20261208-221120-with-live-test": "SYNTHETIC end-to-end test: fake phones replay recorded footage + recorded Hindi lines "
                                      "through the real hub, Speko and OpenAI. Not a real recording.",
    "20261208-221752-with-live-test": "SYNTHETIC end-to-end test (second run, after fixes). Not a real recording.",
    "20261208-225958-without": "WITHOUT assistant #2 – cloth folding with deliberate slips, assistant off.",
    "20261208-230520-with": "WITH: opening questions, hand fix, 'ये क्या है?'. Found: hand-detector nagging, thrown cloths not asked.",
    "20261208-232902-with": "WITH slips test: cloth dropped on the floor → asked → 'by mistake' → right way recorded.",
    "20261208-234433-with": "WITH – BROKEN: the head phone froze its camera and mic after ~30 s, so nothing was heard. "
                            "Led to the freeze watchdog + alarm.",
    "20261209-092319-with": "Started and stopped after 33 s (setup check) – no content.",
    "20261209-092430-with": "WITH stacking test: opening questions, clothes kept apart → asked + follow-up, half-folded cloth "
                            "on the stack → 'wrong' + right way, object question.",
}


def fmt(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def load(sid: str) -> dict:
    ev = [json.loads(l) for l in open(SESS / sid / "events.jsonl")]
    on = any(e["type"] == "session_start" and e.get("assistant_on") for e in ev)
    dur = next((e.get("t", 0) for e in ev if e["type"] == "session_end"), 0)
    conv, reviews, lowc, ctx, objs, fixes = [], [], [], [], [], []
    for e in sorted(ev, key=lambda x: x.get("t", 0)):
        ty, t = e["type"], e.get("t", 0)
        if ty == "assistant":
            conv.append({"t": t, "who": "assistant", "kind": e.get("kind"), "hi": e.get("text_hi"), "en": e.get("text_en")})
        elif ty == "wearer" and e.get("text_hi"):
            conv.append({"t": t, "who": "wearer", "intent": e.get("intent"), "hi": e["text_hi"],
                         "en": TR.get(e["text_hi"]) or e.get("text_en")})
        elif ty == "barge_in":
            conv.append({"t": t, "who": "event", "hi": "", "en": "barge-in: wearer talked → assistant stopped"})
        elif ty == "low_confidence":
            lowc.append({k: e.get(k) for k in ("t", "code", "what_en", "video_span", "step_confidence")})
        elif ty == "review":
            reviews.append({k: e.get(k) for k in ("t", "code", "doubt_en", "video_span", "asked_hi", "asked_en", "verdict",
                                                    "reason", "correct_way", "confidence", "statements")})
        elif ty == "task_context":
            ctx.append({"t": t, "key": e.get("key"), "value": e.get("value_en"), "said_hi": e.get("said_hi")})
        elif ty == "object_identified":
            objs.append({"t": t, "asked_hi": e.get("asked_hi"), "object": e.get("object")})
        elif ty in ("request_done", "request_failed"):
            fixes.append({"t": t, "code": e.get("code"), "kind": e.get("kind"), "outcome": ty.split("_")[1],
                          "seconds": e.get("seconds_to_outcome")})
    return {"session": sid, "assistant_on": on, "duration_s": round(dur, 1), "note": NOTES.get(sid, ""),
            "synthetic_test": "live-test" in sid, "conversation": conv, "low_confidence": lowc, "reviews": reviews,
            "task_context": ctx, "objects": objs, "requests": fixes}


def main():
    recs = [load(p.name) for p in sorted(SESS.iterdir()) if (p / "events.jsonl").exists()]
    OUT.mkdir(exist_ok=True)
    (OUT / "all_records.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1))
    L = ["# All recordings – one record", "",
         "Every session recorded for this prototype (8–9 Dec 2026), in order. Times are seconds from Start on the "
         "session clock (both cameras and both audio tracks share it). Videos: `videos/`. Raw files: `sessions/<id>/`.", "",
         "| session | assistant | length | low-conf. flagged | answered reviews | fixes done | what it shows |",
         "|---|---|---|---|---|---|---|"]
    for r in recs:
        L.append(f"| {r['session']} | {'ON' if r['assistant_on'] else 'off'} | {fmt(r['duration_s'])} | {len(r['low_confidence'])} | "
                 f"{sum(1 for v in r['reviews'] if v.get('statements'))} | "
                 f"{sum(1 for f in r['requests'] if f['outcome'] == 'done')} | {r['note']} |")
    for r in recs:
        L += ["", f"## {r['session']} – assistant {'ON' if r['assistant_on'] else 'OFF'} – {fmt(r['duration_s'])}", "", r["note"]]
        if r["task_context"]:
            L += ["", "**Task context (opening answers):**"] + [f"- {c['key']}: {c['value']}" for c in r["task_context"]]
        if r["low_confidence"] or r["reviews"]:
            L += ["", "**Low-confidence moments:**"]
            for v in r["reviews"]:
                said = " / ".join(s.get("said_hi", "") for s in v.get("statements") or [])
                L.append(f"- [{v['video_span'][0]:.1f}–{v['video_span'][1]:.1f} s] **{v['code']}**: {v.get('doubt_en')} → asked "
                         f"\"{v.get('asked_hi') or '–'}\" → verdict **{v.get('verdict') or 'not answered'}**; right way: "
                         f"{v.get('correct_way') or '–'}; said: \"{said or '–'}\" → {v.get('confidence')}")
        if r["objects"]:
            L += ["", "**Objects identified on request:**"] + [
                f"- {fmt(o['t'])} \"{o['asked_hi']}\" → {o['object'].get('name')} ({o['object'].get('colour')}, {o['object'].get('state')})"
                for o in r["objects"]]
        if r["requests"]:
            L += ["", "**Camera requests:** " + ", ".join(f"{f['code']} {f['outcome']} ({f['seconds']} s)" for f in r["requests"])]
        if r["conversation"]:
            L += ["", "**Conversation:**", "", "| time | who | Hindi | English |", "|---|---|---|---|"]
            for c in r["conversation"]:
                who = {"assistant": f"🤖 {c.get('kind')}", "wearer": f"👷 {c.get('intent')}", "event": "✋"}[c["who"]]
                L.append(f"| {fmt(c['t'])} | {who} | {c['hi'] or ''} | {c['en'] or ''} |")
    (OUT / "ALL_RECORDS.md").write_text("\n".join(L) + "\n")
    print(OUT / "ALL_RECORDS.md", len(recs), "sessions")


if __name__ == "__main__":
    main()
