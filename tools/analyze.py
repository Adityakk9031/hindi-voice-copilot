"""Compare recordings: with vs without the assistant ("Prove").

  uv run python tools/analyze.py sessions/<without> sessions/<with>      -> reports/compare-<time>.md
  uv run python tools/analyze.py --sync sessions/<id>                     -> measured offset between the cameras

The same analyser runs on both recordings, using only what was saved to disk.
"""
import argparse
import csv
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(sdir: Path):
    q = list(csv.DictReader(open(sdir / "quality.csv"))) if (sdir / "quality.csv").exists() else []
    ev = [json.loads(l) for l in open(sdir / "events.jsonl", encoding="utf-8")] if (sdir / "events.jsonl").exists() else []
    meta = json.loads((sdir / "meta.json").read_text()) if (sdir / "meta.json").exists() else {}
    return q, ev, meta


def quality_stats(q):
    by = defaultdict(list)
    for r in q:
        by[r["role"]].append(r)
    out = {}
    for role, rows in by.items():
        n = len(rows)
        live = [r for r in rows if int(r["fps"]) > 0]
        out[role] = {
            "seconds": n,
            "usable_pct": 100 * sum(float(r["usable"]) for r in rows) / max(n, 1),
            "hands_pct": 100 * sum(float(r["hands"]) for r in rows) / max(n, 1),
            "blocked_pct": 100 * sum(float(r["blocked"]) for r in rows) / max(n, 1),
            "no_signal_pct": 100 * (n - len(live)) / max(n, 1),
            "mean_fps": statistics.mean(int(r["fps"]) for r in rows) if rows else 0,
        }
    h = {r["t"]: float(r["usable"]) for r in by.get("head", [])}
    w = {r["t"]: float(r["usable"]) for r in by.get("wrist", [])}
    both = [min(h[t], w[t]) for t in h if t in w]
    out["both_usable_pct"] = 100 * sum(both) / max(len(both), 1)
    # longest stretch without usable head footage – the kind of gap found "weeks later"
    longest = cur = 0
    for r in by.get("head", []):
        cur = cur + 1 if float(r["usable"]) < 0.5 else 0
        longest = max(longest, cur)
    out["longest_bad_head_stretch_s"] = longest
    return out


def _merge_reviews(ev):
    reviews = [dict(e) for e in ev if e["type"] == "review"]
    for more in (e for e in ev if e["type"] == "review_more"):   # right way given just after the review closed
        for r in reviews:
            if r.get("request_id") == more["request_id"]:
                r["statements"] = r.get("statements", []) + [{"t": [more["t"], more["t_end"]], "said_hi": more["said_hi"],
                                                              "said_en": more.get("said_en")}]
                r["correct_way"] = r.get("correct_way") or more.get("correct_way")
                r["show_span"] = r.get("show_span") or more.get("show_span")
                if r.get("verdict") in ("wrong", "hurry") and r["correct_way"]:
                    r["confidence"] = "confirmed_wrong_with_fix"
    return reviews


def event_stats(ev):
    c = Counter(e["type"] for e in ev)
    issue_secs = Counter()
    for e in ev:
        if e["type"] == "issue_end":
            a, b = e["video_span"]
            issue_secs[e["code"]] += b - a
    fix_times = [e["seconds_to_outcome"] for e in ev if e["type"] == "request_done"]
    vis = [e["latency_s"] for e in ev if e["type"] == "vision"]
    turn = [e["understand_latency_s"] for e in ev if e["type"] == "wearer" and e.get("understand_latency_s")]
    labels = [dict(e) for e in ev if e["type"] == "annotation"]
    for more in (e for e in ev if e["type"] == "annotation_more"):  # rest of an answer given after a pause
        for a in labels:
            if a["request_id"] == more["request_id"]:
                a["answer_hi"] = f'{a.get("answer_hi", "")} {more.get("answer_hi", "")}'.strip()
                a["answer_en"] = more.get("answer_en") or a.get("answer_en")
    return {
        "problems_started": c["issue_start"], "problem_seconds": dict(issue_secs.most_common()),
        "problem_seconds_total": sum(issue_secs.values()),
        "assistant_utterances": c["assistant"], "wearer_utterances": c["wearer"],
        "requests_done": c["request_done"], "requests_failed": c["request_failed"],
        "questions_answered": c["request_answered"], "questions_unanswered": c["request_unanswered"],
        "barge_ins": c["barge_in"], "annotations": len(labels),
        "median_seconds_to_fix": statistics.median(fix_times) if fix_times else None,
        "vision_latency_p50": statistics.median(vis) if vis else None,
        "turn_latency_p50": statistics.median(turn) if turn else None,
        "annotation_examples": [f'{a["video_span"]}: {a.get("about")} → {a.get("answer_en") or a.get("answer_hi")}' for a in labels[:8]],
        "low_confidence": c["low_confidence"],
        "objects_identified": c["object_identified"],
        "task_context": {e["key"]: e["value_en"] for e in ev if e["type"] == "task_context"},
        "task_plan": next((e["plan"] for e in reversed(ev) if e["type"] == "task_plan"), None),
        "confidence": [(e["t"], (e.get("scene") or {}).get("step_confidence")) for e in ev
                       if e["type"] == "vision" and isinstance((e.get("scene") or {}).get("step_confidence"), (int, float))],
        "phone_dropouts": c["phone_disconnected"],
        "reviews": _merge_reviews(ev),
    }


def sync_check(sdir: Path, window_s: float = 180):
    """Find the 3 dashboard white flashes in both cameras; their time difference is the true sync error."""
    import cv2
    peaks, lat = {}, {}
    marks = []
    ev_path = sdir / "events.jsonl"
    if ev_path.exists():
        for l in open(ev_path, encoding="utf-8"):
            e = json.loads(l)
            if e["type"] == "sync_flash":
                marks += e.get("flash_t", [])
    if marks:
        window_s = max(window_s, max(marks) + 5)
    for role in ("head", "wrist"):
        rows = [r for r in csv.DictReader(open(sdir / f"{role}_frames.csv")) if float(r["t"]) < window_s]
        series = []
        for r in rows:
            img = cv2.imread(str(sdir / "frames" / role / f"{int(r['idx']):06d}.jpg"), cv2.IMREAD_GRAYSCALE)
            if img is not None:
                series.append((float(r["t"]), float(img.mean())))
        series.sort()
        rises = [(b[0], b[1] - a[1]) for a, b in zip(series, series[1:]) if b[1] - a[1] > 25]
        if marks:
            # the dashboard logged when each flash went on: take the biggest brightness jump just after each one
            picked = []
            for ft in marks:
                near = [(t, d) for t, d in rises if ft - 0.2 <= t <= ft + 0.8]
                if near:
                    picked.append(max(near, key=lambda x: x[1])[0])
            peaks[role] = picked
            lat[role] = [round((p - ft) * 1000) for p, ft in zip(picked, marks)] if len(picked) == len(marks) else None
        else:
            peaks[role] = [t for t, _ in rises]
    pairs = []
    for th in peaks.get("head", []):
        near = min(peaks.get("wrist", []), key=lambda tw: abs(tw - th), default=None)
        if near is not None and abs(near - th) < 0.5:
            pairs.append((th - near) * 1000)
    return {"flash_marks": len(marks), "camera_delay_ms (flash on screen -> seen in frame)": lat,
            "flashes_head": len(peaks.get("head", [])), "flashes_wrist": len(peaks.get("wrist", [])),
            "offsets_ms": [round(p, 1) for p in pairs],
            "median_offset_ms": round(statistics.median(pairs), 1) if pairs else None}


def fmt(v):
    if isinstance(v, float):
        return f"{v:.1f}"
    return "–" if v is None else str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sessions", nargs="+")
    ap.add_argument("--sync", action="store_true")
    a = ap.parse_args()
    if a.sync:
        for s in a.sessions:
            print(s, json.dumps(sync_check(Path(s)), indent=1))
        return
    cols = []
    for s in a.sessions:
        q, ev, meta = load(Path(s))
        cols.append((Path(s).name, meta, quality_stats(q), event_stats(ev)))
    lines = ["# Recording comparison", "", f"Generated {time.strftime('%Y-%m-%d %H:%M')}", "",
             "| metric | " + " | ".join(n for n, *_ in cols) + " |", "|---|" + "---|" * len(cols)]
    def row(name, fn):
        lines.append(f"| {name} | " + " | ".join(fmt(fn(m, qs, es)) for _, m, qs, es in cols) + " |")
    row("assistant on", lambda m, q, e: m.get("assistant_on"))
    row("duration (min)", lambda m, q, e: (m.get("duration_s") or 0) / 60)
    row("head usable %", lambda m, q, e: q.get("head", {}).get("usable_pct"))
    row("wrist usable %", lambda m, q, e: q.get("wrist", {}).get("usable_pct"))
    row("both cameras usable %", lambda m, q, e: q.get("both_usable_pct"))
    row("hands visible in head cam %", lambda m, q, e: q.get("head", {}).get("hands_pct"))
    row("wrist blocked %", lambda m, q, e: q.get("wrist", {}).get("blocked_pct"))
    row("longest bad head stretch (s)", lambda m, q, e: q.get("longest_bad_head_stretch_s"))
    row("problems started", lambda m, q, e: e["problems_started"])
    row("seconds with a problem", lambda m, q, e: e["problem_seconds_total"])
    row("requests done / failed", lambda m, q, e: f'{e["requests_done"]} / {e["requests_failed"]}')
    row("median seconds to fix", lambda m, q, e: e["median_seconds_to_fix"])
    row("questions answered / not", lambda m, q, e: f'{e["questions_answered"]} / {e["questions_unanswered"]}')
    row("labels from wearer (annotations)", lambda m, q, e: e["annotations"])
    row("low-confidence moments flagged", lambda m, q, e: e["low_confidence"])
    row("…resolved by the wearer (verdict given)", lambda m, q, e: sum(1 for r in e["reviews"] if r.get("verdict")))
    row("…with the right way recorded", lambda m, q, e: sum(1 for r in e["reviews"] if r.get("correct_way")))
    row("average step confidence (0–1)", lambda m, q, e: round(statistics.mean(c for _, c in e["confidence"]), 2) if e["confidence"] else None)
    row("moments scored below 0.4", lambda m, q, e: sum(1 for _, c in e["confidence"] if c < 0.4) if e["confidence"] else None)
    row("objects identified on request", lambda m, q, e: e["objects_identified"])
    row("phone drop-outs", lambda m, q, e: e["phone_dropouts"])
    row("barge-ins handled", lambda m, q, e: e["barge_ins"])
    row("vision latency p50 (s)", lambda m, q, e: e["vision_latency_p50"])
    row("understanding latency p50 (s)", lambda m, q, e: e["turn_latency_p50"])
    for n, m, q, e in cols:
        lines += ["", f"## {n}", "", "Problem seconds by type: " + json.dumps({k: round(v) for k, v in e["problem_seconds"].items()})]
        if e["annotation_examples"]:
            lines += ["", "Labels gained from the wearer:"] + [f"- {x}" for x in e["annotation_examples"]]
        if e["task_context"]:
            lines += ["", "Task context from the wearer (opening questions):"] + [f"- {k}: {v}" for k, v in e["task_context"].items()]
        if e["task_plan"]:
            p = e["task_plan"]
            lines += ["", "Expectations the assistant built from those answers:"]
            for k in ("steps", "where_things_belong", "done_right_looks_like", "watch_for"):
                if p.get(k):
                    lines.append(f"- {k.replace('_', ' ')}: " + "; ".join(p[k]))
        if e["confidence"]:
            lines += ["", "Step confidence over time (t s: score): " +
                      ", ".join(f"{round(t)}: {c}" for t, c in e["confidence"])]
        if e["reviews"]:
            lines += ["", "Low-confidence moments and what the wearer said:"]
            for r in e["reviews"]:
                said = " / ".join(st["said_hi"] for st in r.get("statements", []))
                lines.append(f'- {r["video_span"]} {r["code"]}: {r["doubt_en"]} → **{r.get("verdict")}**'
                             f'{"; reason: " + r["reason"] if r.get("reason") else ""}'
                             f'{"; right way: " + r["correct_way"] if r.get("correct_way") else ""}'
                             f' (said: "{said}") → {r.get("confidence")}')
    out = ROOT / "reports" / f"compare-{time.strftime('%Y%m%d-%H%M%S')}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nSaved {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
