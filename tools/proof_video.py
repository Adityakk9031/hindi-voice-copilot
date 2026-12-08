"""Build one watchable video of a session: head | wrist side by side, wearer + assistant audio, subtitles.

    uv run python tools/proof_video.py sessions/<id> [more sessions...]

Writes sessions/<id>/proof.mp4 (subtitles as a selectable track, shown by VLC / QuickTime / browsers)
and sessions/<id>/proof.srt. Everything is placed on the session clock, so what you see, what the wearer
said and what the assistant said line up exactly as they happened.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path


def srt_time(t: float) -> str:
    t = max(0.0, t)
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(s % 1 * 1000):03d}"


def first_t(path: Path, col: str = "t") -> float | None:
    if not path.exists():
        return None
    rows = list(csv.DictReader(open(path)))
    return min(float(r[col]) for r in rows) if rows else None


def build_srt(sdir: Path) -> Path:
    events = [json.loads(l) for l in open(sdir / "events.jsonl", encoding="utf-8")]
    cues = []
    for e in events:
        t, typ = e.get("t", 0), e["type"]
        if typ == "assistant":
            cues.append([t, 4.5, f"🤖 {e['text_hi']}\n{e.get('text_en') or ''}"])
        elif typ == "wearer":
            en = f"\n{e['text_en']}" if e.get("text_en") else ""
            cues.append([t, max(2.5, e.get("t_end", t) - t + 1.5), f"👷 {e['text_hi']}{en}"])
        elif typ in ("request_done", "request_failed"):
            mark = "✅ fixed" if typ == "request_done" else "❌ not fixed"
            cues.append([t, 2.5, f"{mark}: {e.get('code')} ({e.get('seconds_to_outcome')} s)"])
        elif typ == "barge_in":
            cues.append([t, 1.5, "✋ wearer interrupted – assistant stops"])
        elif typ == "issue_start":
            cues.append([t, 2.0, f"⚠ {e.get('code')}"])
        elif typ == "task_plan":
            pl = e.get("plan") or {}
            cues.append([t, 4.0, "🧠 expecting: " + "; ".join((pl.get("where_things_belong") or [])[:2])])
        elif typ == "vision" and isinstance((e.get("scene") or {}).get("step_confidence"), (int, float)) \
                and e["scene"]["step_confidence"] < 0.4:
            cues.append([t, 2.5, f"📉 confidence {e['scene']['step_confidence']}: {e['scene'].get('confidence_reason') or ''}"])
        elif typ == "task_context":
            cues.append([t, 3.5, f"📋 {e.get('key')}: {e.get('value_en')}"])
        elif typ == "object_identified":
            o = e.get("object") or {}
            cues.append([t, 3.0, f"👁 {o.get('name')} – {o.get('colour')}, {o.get('state')} ({o.get('confidence')})"])
        elif typ == "low_confidence":
            cues.append([t, 3.0, f"🔍 low confidence ({e.get('step_confidence')}): {e.get('what_en')}"])
        elif typ == "review_more":
            cues.append([t, 4.0, f"🧾 right way: {e.get('correct_way')}"])
        elif typ == "review":
            cues.append([t, 4.5, f"🧾 {e.get('verdict')}: {e.get('reason') or ''}\nright way: {e.get('correct_way') or '-'}"])
        elif typ == "annotation":
            cues.append([t, 3.0, f"📝 label: {e.get('answer_en') or e.get('answer_hi')}"])
    cues.sort(key=lambda c: c[0])
    for a, b in zip(cues, cues[1:]):          # never overlap: one caption at a time
        a[1] = min(a[1], max(0.6, b[0] - a[0]))
    out = sdir / "proof.srt"
    with open(out, "w", encoding="utf-8") as f:
        for i, (t, d, text) in enumerate(cues, 1):
            f.write(f"{i}\n{srt_time(t)} --> {srt_time(t + d)}\n{text}\n\n")
    return out


def build(sdir: Path):
    meta = json.loads((sdir / "meta.json").read_text())
    srt = build_srt(sdir)
    inputs, vlabels, filters = [], [], []
    for role in ("head", "wrist"):
        mp4 = sdir / f"{role}.mp4"
        if mp4.exists():
            off = first_t(sdir / f"{role}_frames.csv") or 0.0
            inputs += ["-i", str(mp4)]
            i = len(vlabels)
            # the video file starts at its first frame; shift it onto the session clock
            shift = (f"tpad=start_mode=clone:start_duration={off:.3f}" if off >= 0
                     else f"trim=start={-off:.3f},setpts=PTS-STARTPTS")
            filters.append(f"[{i}:v]fps=15,scale=640:480:force_original_aspect_ratio=decrease,"
                           f"pad=640:480:(ow-iw)/2:(oh-ih)/2,{shift}[v{i}]")
            vlabels.append(f"[v{i}]")
    if not vlabels:
        print(sdir, "no video"); return
    filters.append(("".join(vlabels) + f"hstack=inputs={len(vlabels)}[v]") if len(vlabels) > 1 else f"{vlabels[0]}null[v]")
    alabels = []
    mic_off = first_t(sdir / "mic_chunks.csv")
    if (sdir / "mic.wav").exists() and mic_off is not None:
        inputs += ["-i", str(sdir / "mic.wav")]
        n = len(vlabels) + len(alabels)
        shift = f"adelay={int(mic_off * 1000)}:all=1" if mic_off >= 0 else f"atrim=start={-mic_off:.3f},asetpts=PTS-STARTPTS"
        filters.append(f"[{n}:a]aresample=24000,{shift}[a{n}]")
        alabels.append(f"[a{n}]")
    if (sdir / "assistant.wav").exists():
        inputs += ["-i", str(sdir / "assistant.wav")]
        n = len(vlabels) + len(alabels)
        filters.append(f"[{n}:a]volume=1.6[a{n}]")
        alabels.append(f"[a{n}]")
    amap = []
    if alabels:
        filters.append("".join(alabels) + f"amix=inputs={len(alabels)}:duration=longest:normalize=0[a]")
        amap = ["-map", "[a]", "-c:a", "aac", "-b:a", "96k"]
    sub_i = len(vlabels) + len(alabels)
    inputs += ["-i", str(srt)]
    out = sdir / "proof.mp4"
    cmd = ["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(filters),
           "-map", "[v]", *amap, "-map", f"{sub_i}:s", "-c:s", "mov_text", "-metadata:s:s:0", "language=hin",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
           "-t", f"{meta.get('duration_s', 0):.2f}", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(out if r.returncode == 0 else f"{sdir}: ffmpeg failed\n{r.stderr[-800:]}")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        build(Path(a))
