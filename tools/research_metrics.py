"""Research metrics: what does a live Hindi voice loop add to egocentric data collection?

  uv run python tools/research_metrics.py        -> research/data/*.json|csv, research/figures/*.png

Reads only what the hub saved in sessions/<id>/ (events.jsonl, quality.csv, meta.json, mic.wav).
Synthetic end-to-end tests and empty starts are excluded from the study set and listed separately.
"""
import csv
import json
import shutil
import statistics
import sys
import wave
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from analyze import event_stats, load, quality_stats  # noqa: E402

OUT = ROOT / "research"
DATA, FIG = OUT / "data", OUT / "figures"
PAGES_FIG = ROOT / "docs" / "img" / "charts"

EXCLUDED = {
    "20261208-003835-with": "started and stopped by mistake (2 s)",
    "20261209-092319-with": "setup check, no task (33 s)",
    "20261208-221120-with-live-test": "synthetic end-to-end test (fake phones)",
    "20261208-221752-with-live-test": "synthetic end-to-end test (fake phones)",
}
BROKEN = {"20261208-234433-with": "head phone froze camera + mic after ~30 s"}


def speech_end_gaps(sdir: Path, ev: list) -> list:
    """Seconds from the wearer's real end of speech (energy in mic.wav) to the assistant's next reply.

    t_end in the log is when the transcript arrived, so it can't be used for this; the audio can."""
    p = sdir / "mic.wav"
    if not p.exists():
        return []
    w = wave.open(str(p))
    sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    hop = int(sr * 0.02)
    n = len(a) // hop
    rms = np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    floor = np.percentile(rms, 20)
    loud = rms > max(floor * 4, 300)
    gaps = []
    by_t = sorted(ev, key=lambda e: e.get("t", 0))
    for i, e in enumerate(by_t):
        if e["type"] != "wearer" or e.get("intent") == "hesitation":
            continue
        nxt = next((x for x in by_t[i + 1:] if x["type"] == "assistant" and x["t"] >= e["t_end"] - 0.05), None)
        if not nxt or nxt["t"] - e["t_end"] > 6:
            continue
        a0, a1 = int(e["t"] / 0.02), min(int(nxt["t"] / 0.02), n)
        idx = np.nonzero(loud[a0:a1])[0]
        if not len(idx):
            continue
        end = (a0 + idx[-1] + 1) * 0.02
        if e["t_end"] - end < 0:   # loud audio after the transcript: overlapping speech or leaked earphone sound
            continue
        gaps.append({"t": round(end, 2), "gap_s": round(nxt["t"] - end, 2), "reply_kind": nxt["kind"],
                     "transcript_wait_s": round(e["t_end"] - end, 2)})
    return gaps


FILLER = {"उह", "उम", "अं", "हम्म", "ओके", "ठीक", "है", "हाँ", "और"}


def usable_answers(ev: list) -> int:
    """Distinct questions the wearer answered with real content.

    Opening answers are logged both as annotation and task_context, and late parts as annotation_more, so they are
    grouped by request id and counted once. Answers made only of filler ("उह", "ओके। ठीक है।") are not labels."""
    said = {}
    for e in ev:
        if e["type"] in ("annotation", "annotation_more"):
            words = (w.strip(" ?।.!,") for w in (e.get("answer_hi") or "").split())
            said.setdefault(e["request_id"], []).extend(w for w in words if w and w not in FILLER)
    return sum(1 for words in said.values() if words)


def session_row(sid: str):
    sdir = ROOT / "sessions" / sid
    q, ev, meta = load(sdir)
    qs, es = quality_stats(q), event_stats(ev)
    fs = (meta.get("final_status") or {})
    c = Counter(e["type"] for e in ev)
    reviews = es["reviews"]
    asked = [e for e in ev if e["type"] == "assistant" and e.get("kind") in ("question", "review", "followup")]
    answers = usable_answers(ev)
    reviews_answered = sum(1 for r in reviews if r.get("statements"))
    labels = answers + reviews_answered + c["object_identified"]
    dur = meta.get("duration_s") or fs.get("t") or 0
    return {
        "session": sid, "assistant_on": bool(meta.get("assistant_on")), "minutes": round(dur / 60, 2),
        "broken": sid in BROKEN,
        "head_usable_pct": round(qs.get("head", {}).get("usable_pct", 0), 1),
        "wrist_usable_pct": round(qs.get("wrist", {}).get("usable_pct", 0), 1),
        "both_usable_pct": round(qs.get("both_usable_pct", 0), 1),
        "head_hands_pct": round(qs.get("head", {}).get("hands_pct", 0), 1),
        "longest_bad_head_s": qs.get("longest_bad_head_stretch_s", 0),
        "problems_started": es["problems_started"],
        "problem_seconds": round(es["problem_seconds_total"], 1),
        "assistant_utterances": es["assistant_utterances"], "wearer_utterances": es["wearer_utterances"],
        "corrections_done": es["requests_done"], "corrections_failed": es["requests_failed"],
        "corrections_open_at_end": c["request_open_at_end"],
        "questions_asked": len(asked), "questions_answered": es["questions_answered"],
        "questions_unanswered": es["questions_unanswered"],
        "hesitations_kept_open": sum(1 for e in ev if e["type"] == "wearer" and e.get("intent") == "hesitation"),
        "barge_ins": es["barge_ins"],
        "usable_answers": answers,
        "low_confidence_flagged": es["low_confidence"], "reviews_asked": sum(1 for r in reviews if r.get("asked_hi")),
        "reviews_answered": reviews_answered,
        "reviews_with_verdict": sum(1 for r in reviews if r.get("verdict") in ("correct", "wrong", "hurry")),
        "reviews_with_right_way": sum(1 for r in reviews if r.get("correct_way")),
        "objects_identified": es["objects_identified"],
        "semantic_labels": labels,
        "labels_per_min": round(labels / (dur / 60), 2) if dur else 0,
        "openai_calls": (fs.get("openai") or {}).get("calls", 0),
        "openai_usd": (fs.get("openai") or {}).get("usd", 0),
        "_fix_times": [(e["seconds_to_outcome"], e["type"].split("_")[1], e["code"]) for e in ev
                       if e["type"] in ("request_done", "request_failed") and e.get("kind") == "correction"],
        "_vision_lat": [e["latency_s"] for e in ev if e["type"] == "vision" and e.get("latency_s")],
        "_understand_lat": [e["understand_latency_s"] for e in ev if e["type"] == "wearer" and e.get("understand_latency_s")],
        "_reply_gaps": speech_end_gaps(sdir, ev) if meta.get("assistant_on") else [],
        "_confidence": es["confidence"],
        "_reviews": reviews,
        "_ev": ev,
    }


def pct(xs, p):
    return round(float(np.percentile(xs, p)), 2) if xs else None


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    sids = sorted(p.name for p in (ROOT / "sessions").iterdir() if (p / "events.jsonl").exists())
    rows = [session_row(s) for s in sids if s not in EXCLUDED]
    with_ = [r for r in rows if r["assistant_on"]]
    without = [r for r in rows if not r["assistant_on"]]

    pub = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    with open(DATA / "sessions.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(pub[0]))
        wr.writeheader()
        wr.writerows(pub)

    fixes = [{"session": r["session"], "seconds": s, "outcome": o, "code": c} for r in with_ for s, o, c in r["_fix_times"]]
    vis = [x for r in with_ for x in r["_vision_lat"]]
    und = [x for r in with_ for x in r["_understand_lat"]]
    gaps = [dict(g, session=r["session"]) for r in with_ for g in r["_reply_gaps"]]
    reviews = [{"session": r["session"], **{k: rv.get(k) for k in (
        "code", "doubt_en", "video_span", "asked_hi", "asked_en", "verdict", "reason", "correct_way", "confidence")},
        "statements": rv.get("statements")} for r in with_ for rv in r["_reviews"]]
    for name, data in (("fix_times", fixes), ("reply_gaps", gaps)):
        if data:
            with open(DATA / f"{name}.csv", "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=list(data[0]))
                wr.writeheader()
                wr.writerows(data)
    (DATA / "reviews.json").write_text(json.dumps(reviews, ensure_ascii=False, indent=1))

    def tot(rs, k):
        return sum(r[k] for r in rs)

    # camera comparison only where both phones streamed the whole time (early runs had one phone; one froze)
    cmp_with = [r for r in with_ if r["head_usable_pct"] > 0 and r["wrist_usable_pct"] > 0 and not r["broken"]]
    for r in rows:
        r["camera_comparable"] = (not r["assistant_on"]) or r in cmp_with
    done = [f["seconds"] for f in fixes if f["outcome"] == "done"]
    summary = {
        "study_set": {"with_sessions": len(with_), "without_sessions": len(without),
                      "with_minutes": round(tot(with_, "minutes"), 1), "without_minutes": round(tot(without, "minutes"), 1),
                      "excluded": EXCLUDED, "broken_but_kept": BROKEN, "participants": 1,
                      "task": "folding / stacking clothes on a bed", "dates": "8–9 Dec 2026"},
        "voice_loop": {
            "assistant_utterances": tot(with_, "assistant_utterances"),
            "wearer_utterances_understood": tot(with_, "wearer_utterances"),
            "barge_ins_handled": tot(with_, "barge_ins"),
            "hesitations_kept_question_open": tot(with_, "hesitations_kept_open"),
            "questions_asked": tot(with_, "questions_asked"),
            "questions_answered": tot(with_, "questions_answered"),
            "questions_unanswered": tot(with_, "questions_unanswered"),
        },
        "labels": {
            "semantic_labels_with": tot(with_, "semantic_labels"),
            "semantic_labels_without": tot(without, "semantic_labels"),
            "labels_per_min_with": round(tot(with_, "semantic_labels") / tot(with_, "minutes"), 2),
            "usable_answers": tot(with_, "usable_answers"),
            "doubtful_steps_answered": tot(with_, "reviews_answered"),
            "objects_identified": tot(with_, "objects_identified"),
        },
        "low_confidence": {
            "flagged": tot(with_, "low_confidence_flagged"), "asked": tot(with_, "reviews_asked"),
            "answered": tot(with_, "reviews_answered"),
            "verdict_given": tot(with_, "reviews_with_verdict"), "right_way_recorded": tot(with_, "reviews_with_right_way"),
        },
        "camera_corrections": {
            "done": len(done), "failed": sum(1 for f in fixes if f["outcome"] == "failed"),
            "open_at_end": tot(with_, "corrections_open_at_end"),
            "seconds_to_fix_p50": pct(done, 50), "seconds_to_fix_p90": pct(done, 90),
        },
        "camera_quality": {k: {"with_median": round(statistics.median(r[k] for r in cmp_with), 1),
                               "without_median": round(statistics.median(r[k] for r in without), 1),
                               "with_range": [min(r[k] for r in cmp_with), max(r[k] for r in cmp_with)],
                               "without_range": [min(r[k] for r in without), max(r[k] for r in without)],
                               "with_sessions": len(cmp_with), "without_sessions": len(without)}
                           for k in ("head_hands_pct", "head_usable_pct", "wrist_usable_pct", "both_usable_pct")},
        "latency_s": {
            "vision_p50": pct(vis, 50), "vision_p90": pct(vis, 90), "vision_n": len(vis),
            "understand_p50": pct(und, 50), "understand_p90": pct(und, 90), "understand_n": len(und),
            "speech_end_to_reply_p50": pct([g["gap_s"] for g in gaps], 50),
            "speech_end_to_reply_p90": pct([g["gap_s"] for g in gaps], 90),
            "speech_end_to_ack_p50": pct([g["gap_s"] for g in gaps if g["reply_kind"] == "ack"], 50),
            "speech_end_to_ack_n": sum(1 for g in gaps if g["reply_kind"] == "ack"),
            "end_of_turn_silence_s": 0.7,
            "speech_end_to_transcript_p50": pct([g["transcript_wait_s"] for g in gaps], 50),
            "speech_end_to_reply_n": len(gaps),
        },
        "cost": {"openai_calls": tot(with_, "openai_calls"), "openai_usd": round(tot(with_, "openai_usd"), 4),
                 "openai_usd_per_min": round(tot(with_, "openai_usd") / tot(with_, "minutes"), 4)},
    }
    (DATA / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    figures(rows, with_, without, fixes, vis, und, gaps, summary)


# ---------- figures (reference palette: slot 1 blue = with assistant, neutral gray = without) ----------
BLUE, ORANGE, GRAY, INK, INK2, GRID, RED = "#257de0", "#f47230", "#9a9a9a", "#191919", "#666666", "#e6e6e6", "#ec4647"


def _style(ax, title, sub=None):
    import matplotlib.pyplot as plt  # noqa: F401
    ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="bold", pad=18 if sub else 8)
    if sub:
        ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9, color=INK2)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="x" if ax.get_ylabel() == "" else "y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _save(fig, name):
    fig.savefig(FIG / name, dpi=200, bbox_inches="tight", facecolor="white")
    PAGES_FIG.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIG / name, PAGES_FIG / name)   # GitHub Pages can only serve files under docs/


def figures(rows, with_, without, fixes, vis, und, gaps, s):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": ["Helvetica Neue", "DejaVu Sans"], "font.size": 9})

    def short(r):
        return r["session"][4:8] + "·" + r["session"][9:13]

    # 1 · what each recording carries beyond pixels: semantic labels per session
    order = without + with_
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    y = np.arange(len(order))
    vals = [r["semantic_labels"] for r in order]
    ax.barh(y, vals, height=0.62, color=[GRAY if not r["assistant_on"] else BLUE for r in order])
    for yi, r in zip(y, order):
        ax.text(r["semantic_labels"] + 0.25, yi, f'{r["semantic_labels"]}  ({r["minutes"]:.1f} min)', va="center",
                fontsize=8.5, color=INK)
    ax.set_yticks(y, [("WITHOUT  " if not r["assistant_on"] else "with  ") + short(r) + ("  (phone froze)" if r["broken"] else "")
                      for r in order])
    ax.invert_yaxis()
    ax.set_xlim(0, max(vals) * 1.35)
    ax.set_xlabel("distinct labels (usable answers, explained doubtful steps, objects named on request)", color=INK2)
    _style(ax, "Labels the recording carries beyond pixels, per session",
           f'with assistant: {s["labels"]["semantic_labels_with"]} labels in {s["study_set"]["with_minutes"]} min · '
           f'without: {s["labels"]["semantic_labels_without"]} · 1 wearer, clothes task, 8–9 Dec 2026')
    _save(fig, "fig1_labels_per_session.png")
    plt.close(fig)

    # 2 · low-confidence funnel
    lc = s["low_confidence"]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    stages = [("steps flagged low confidence (score ≤ 0.4)", lc["flagged"]), ("asked \"is this right?\"", lc["asked"]),
              ("wearer answered", lc["answered"]), ("answer parsed as a clear verdict", lc["verdict_given"]), ("\"right way\" recorded in their words", lc["right_way_recorded"])]
    for i, (lab, v) in enumerate(stages):
        ax.barh(i, v, height=0.6, color=BLUE)
        ax.text(v + 0.06, i, str(v), va="center", fontsize=10, color=INK, fontweight="bold")
    ax.set_yticks(range(len(stages)), [a for a, _ in stages])
    ax.invert_yaxis()
    ax.set_xlim(0, max(v for _, v in stages) * 1.25)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    _style(ax, "Doubtful steps turned into ground truth", "real WITH sessions; without the assistant every bar is 0")
    ax.grid(False)
    _save(fig, "fig2_low_confidence_funnel.png")
    plt.close(fig)

    # 3 · camera quality with vs without (honest null result)
    metrics = [("head_hands_pct", "hands visible in head cam"), ("head_usable_pct", "head cam usable"),
               ("wrist_usable_pct", "wrist cam usable"), ("both_usable_pct", "both cams usable")]
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    for i, (k, lab) in enumerate(metrics):
        for r in rows:
            if not r["camera_comparable"]:
                continue
            off = 0.14 if r["assistant_on"] else -0.14
            ax.scatter(r[k], i + off, s=46, color=BLUE if r["assistant_on"] else GRAY, edgecolor="white", linewidth=1.2, zorder=3)
    ax.set_yticks(range(len(metrics)), [b for _, b in metrics])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("% of seconds (pixel checks: MediaPipe hands, blur, darkness, blocked lens)", color=INK2)
    ax.scatter([], [], color=GRAY, s=46, label="without assistant (2)")
    ax.scatter([], [], color=BLUE, s=46, label=f'with assistant ({s["camera_quality"]["head_hands_pct"]["with_sessions"]} sessions with both phones live)')
    ax.legend(loc="lower right", frameon=False, fontsize=8.5)
    _style(ax, "Camera quality per session: no clear gain", "voice corrections were followed, but overall framing % barely moved")
    _save(fig, "fig3_camera_quality.png")
    plt.close(fig)

    # 4 · latency distributions
    fig, ax = plt.subplots(figsize=(7.2, 3.5))
    series = [("speech end → assistant reply", [g["gap_s"] for g in gaps], ORANGE),
              ("speech end → Hindi transcript (Speko)", [g["transcript_wait_s"] for g in gaps], ORANGE),
              ("understanding a reply (LLM)", und, BLUE),
              ("vision look at both cameras", vis, BLUE)]
    rng = np.random.default_rng(1)
    for i, (lab, xs, col) in enumerate(series):
        if not xs:
            continue
        ax.scatter(xs, i + rng.uniform(-0.16, 0.16, len(xs)), s=12, color=col, alpha=0.55, edgecolor="none", zorder=3)
        m = float(np.median(xs))
        ax.plot([m, m], [i - 0.3, i + 0.3], color=INK, linewidth=2, zorder=4)
        ax.text(m + 0.15, i - 0.22, f"median {m:.1f} s (n={len(xs)})", fontsize=8, color=INK, ha="left")
    ax.set_yticks(range(len(series)), [a for a, _, _ in series])
    ax.invert_yaxis()
    ax.set_xlim(0, max(max(vis or [1]), 10) + 0.6)
    ax.set_xlabel("seconds", color=INK2)
    _style(ax, "How long each part of the voice loop takes", "each dot is one event from the WITH sessions")
    _save(fig, "fig4_latency.png")
    plt.close(fig)

    # 5 · time to fix camera problems after a spoken correction
    fig, ax = plt.subplots(figsize=(7.2, 2.4))
    codes = sorted({f["code"] for f in fixes})
    for i, c in enumerate(codes):
        for f in (f for f in fixes if f["code"] == c):
            ax.scatter(f["seconds"], i, s=60, color=BLUE if f["outcome"] == "done" else RED, edgecolor="white", linewidth=1.2, zorder=3,
                       marker="o" if f["outcome"] == "done" else "X")
    ax.set_yticks(range(len(codes)), codes)
    ax.invert_yaxis()
    ax.set_ylim(len(codes) - 0.5, -0.5)
    ax.set_xlabel("seconds from the spoken request to the camera check passing", color=INK2)
    ax.scatter([], [], color=BLUE, s=50, label=f'fixed and verified ({s["camera_corrections"]["done"]})')
    ax.scatter([], [], color=RED, marker="X", s=50, label=f'gave up after 2 tries ({s["camera_corrections"]["failed"]}, two overlap at ~40 s)')
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=2, frameon=False, fontsize=8.5)
    _style(ax, "Spoken camera corrections: time to fix",
           f'median {s["camera_corrections"]["seconds_to_fix_p50"]:.1f} s · each fix checked by the pixel layer, not assumed')
    _save(fig, "fig5_time_to_fix.png")
    plt.close(fig)

    # 6 · one session as a timeline: step confidence, doubts, questions, answers
    r = next(r for r in with_ if r["session"] == "20261209-092430-with")
    ev = r["_ev"]
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    ts = [t for t, v in r["_confidence"]]
    vs = [v for t, v in r["_confidence"]]
    ax.axhspan(0, 0.4, color="#fde8e8", zorder=0)
    ax.text(2, 0.05, "low confidence (≤ 0.4)", fontsize=8, color=RED)
    ax.plot(ts, vs, color=BLUE, linewidth=2, zorder=3)
    ax.scatter(ts, vs, color=BLUE, s=14, zorder=4)
    for e in ev:
        if e["type"] == "low_confidence":
            a, b = e["video_span"]
            ax.axvspan(a, b, color=RED, alpha=0.18, zorder=1)
        if e["type"] == "assistant" and e.get("kind") in ("question", "review", "followup", "correction"):
            col = {"question": INK2, "review": RED, "followup": RED, "correction": ORANGE}[e["kind"]]
            ax.scatter(e["t"], 1.08, marker="v", s=40, color=col, zorder=5, clip_on=False)
        if e["type"] == "wearer" and e.get("intent") == "answer":
            ax.scatter(e["t_end"], 1.16, marker="^", s=34, color=INK, zorder=5, clip_on=False)
    labels_txt = [(82, "clothes kept apart\n→ asked → right way"), (141, "half-folded on the stack\n→ \"wrong, fold it\"")]
    for x, t in labels_txt:
        ax.text(x + (10 if x < 100 else 0), 0.14 if x < 100 else 0.16, t, fontsize=7.8, color=INK)
    ax.set_ylim(0, 1.2)
    ax.set_xlim(0, r["minutes"] * 60)
    ax.set_yticks([0, 0.4, 0.8, 1.0])
    ax.set_xlabel("session time (s)", color=INK2)
    ax.set_ylabel("step confidence (vision model)", color=INK2)
    for m, c, lab in (("v", ORANGE, "camera correction"), ("v", INK2, "question"), ("v", RED, "\"is this right?\" / follow-up"),
                      ("^", INK, "wearer answer")):
        ax.scatter([], [], marker=m, color=c, s=36, label=lab)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=4, frameon=False, fontsize=8)
    _style(ax, "One session (9 Dec, 3 min): what the assistant saw, asked and saved", "red bands = video spans flagged low confidence")
    _save(fig, "fig6_session_timeline.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
