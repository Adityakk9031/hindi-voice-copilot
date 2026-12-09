# Deliverables – Hindi voice co-pilot (Kollected.ai trial)

Everything in one place. All footage is real (8–9 Dec 2026), except the two sessions marked SYNTHETIC
in `ALL_RECORDS.md`, which were used only for testing.

## Videos (`videos/` locally, full quality · in the repo: [`docs/videos/`](../docs/videos/), playable from the main [README](../README.md#demo-videos))

| file | length | what it is |
|---|---|---|
| `1_without_assistant.mp4` | 4:56 | Both WITHOUT-assistant recordings in full (57 s + 92 s), then replays of the camera problems nobody caught, and what the data is missing. The red bar comes from the pixel checks, which run in the background but say nothing. |
| `2_with_assistant.mp4` | 5:12 | Six unedited segments from 4 real WITH sessions: camera fix + opening questions; clothes kept apart → low confidence → question → follow-up; cloth dropped on the floor; half-folded cloth on the stack; camera fix + "ये क्या है?" ("what is this?"); barge-in. |
| `3_explanation.mp4` | 5:10 | Narrated explanation covering the problem, setup, behaviour, 3 real examples with the original sound, what gets saved, results, with vs without, testing, and honest limits. |

Every clip shows the head camera on the left and the wrist camera on the right, synced on the session clock. The sound is the wearer's own mic plus the assistant's voice as recorded. The captions show what each side said (Hindi + English) and what was saved. Each frame is stamped with its session id and session time, so any moment can be checked against the raw files.

## Records
- `ALL_RECORDS.md` – every session in one document: a summary table, then per session the task context, low-confidence moments (question, exact answer, verdict, right way), objects identified, camera requests, and the full conversation with times.
- `all_records.json` – the same, as data.
- `translations.json` – English for the wearer's Hindi lines (used in captions).

## Reports (`reports/`)
- `compare_without_vs_with.md` – metrics for 2 WITHOUT vs 3 WITH sessions (`tools/analyze.py`).
- `flow_test.md` – scripted flow test through the real dialogue code: 15/15 checks pass.
- `live_end_to_end_test.log` – fake phones stream recorded footage and Hindi speech through the real hub, Speko and OpenAI.

## Rebuild
```bash
uv run python tools/demo_video.py all
```
```bash
uv run python tools/collect_records.py
```
Raw session folders (videos, audio, `events.jsonl`, `quality.csv`) are in `sessions/<id>/`.
