# Voice in the loop: Hindi voice AI for egocentric data collection

**A research prototype.** A person records household work for robot learning with two Android phones (head + wrist)
and a MacBook Air. An assistant talks to them **in Hindi while they work**. It fixes the camera, asks what the task is,
and when a step looks wrong, asks *"is this right?"* and *"what's the right way?"* Everything said is saved, with
timestamps, next to the video.

**Research question:** how much of what a recording *can't* show (intent, mistakes, the correct method) can a live
voice loop capture at the source, and what does it cost?

📄 **[Full research report](research/REPORT.md)** · 🧯 **[Failure log](research/FAILURES.md)** ·
📊 **[Data](research/data/)** · 🎥 **[Videos](https://adityakk9031.github.io/hindi-voice-copilot/)**

**Pictures or videos not loading?** See all [videos and charts on one page](https://adityakk9031.github.io/hindi-voice-copilot/).

> **Open source, credit required.** Code: [Apache-2.0](LICENSE) · research, data and videos: [CC BY 4.0](LICENSE-DATA.md).
> If you use any part of this project, credit **Aditya Kumar Singh** and link this repository. See [License and credit](#license-and-credit).

## What we found: the benefits

A video shows a robot **what** a person did. Talking to the person while they work adds **what they meant, what went
wrong, and the right way to do it**. These are the benefits we saw while recording a cloth-folding task:

1. **Mistakes stop looking like the method.** A cloth fell on the floor. The assistant asked about it, and the
   recording now says it fell by mistake and should go back on the shelf.
2. **The right way is saved next to the mistake.** In all 3 doubtful steps it asked about, the wearer explained the
   right way, and the answer is linked to that moment in the video.
3. **Labelling happens during the work.** The person doing the task explains it by speaking Hindi, with no typing and
   no annotation tool.
4. **The goal is recorded too.** Before starting, the assistant asks what the task is and where things go when it's done.
5. **Camera problems are caught on the spot.** 11 spoken corrections were fixed and checked, typically in about 10 seconds.
6. **It runs on everyday devices:** two Android phones and a MacBook Air, plus cloud AI services. The vision and
   language model cost about $0.17 per recorded hour (Hindi voice service not included).

**How this could help robotics teams:** cut mistakes out of training data or use them as "don't do this" examples, pair
each mistake with its correction, give models the goal along with the video, and leave less for annotators to guess.

**Not proven yet:** no robot has been trained on this data, and we haven't measured savings in labelling time. This was
one person, one task and about 20 minutes of recording. Overall camera quality didn't clearly improve.

## Key results

8 real sessions with the assistant (17.1 min) vs 2 without (2.5 min) · 1 wearer · folding and stacking clothes · 8–9 Dec 2026

| | Without voice | With voice |
|---|---:|---:|
| Distinct labels (9 usable answers, 3 explained doubtful steps, 2 objects named on request) | **0** | **14** |
| Labels per minute (3 sessions with the full pipeline) | 0 | **1.5** |
| Doubtful steps flagged → asked → answered → right way saved | 0 | **4 → 3 → 3 → 3** |
| Spoken camera corrections fixed and verified | 0 | **11** (3 failed) |
| Median time to fix after a spoken request | – | **10.1 s** |
| Hands visible in head camera (median % of seconds) | 23.5 % | 29.3 % (**no clear gain**) |
| End of speech → acknowledgement (median) | – | **1.1 s** |
| End of speech → Hindi transcript, Speko (median) | – | **1.1 s** |
| Wearer talked over the assistant and it stopped (barge-ins) | – | **19** |
| Vision/LLM cost | – | **≈ $0.17 per recorded hour** |

**The main finding:** the value of voice is in the **labels**, not the footage. Raw video can't tell a dropped cloth
from the method. With the voice loop, the same recording says *"it fell by mistake; pick it up and put it back on the
shelf"*, in the wearer's own words, with the exact video span. Camera quality didn't measurably improve. The report
explains why.

![labels per session](research/figures/fig1_labels_per_session.png)

![doubtful steps turned into ground truth](research/figures/fig2_low_confidence_funnel.png)

![one session timeline](research/figures/fig6_session_timeline.png)

More charts in the report: [camera quality](research/figures/fig3_camera_quality.png) ·
[time to fix](research/figures/fig5_time_to_fix.png) · [latency of each stage](research/figures/fig4_latency.png).

### Why this matters for data labelling

| Label | Post-hoc annotator (pixels only) | Voice loop (at the source) |
|---|---|---|
| Task and where things belong | guessed | wearer's words, before starting |
| Was this step a mistake? | can't tell a slip from the method | verdict from the person who did it |
| Why | invisible | "जल्दीबाज़ी में इधर रख दिया" ("I put it here in a hurry"), "गलती से गिर गया" ("it fell by mistake") |
| The right way | invisible | saved in the wearer's words + video span |
| Bad footage | found weeks later | spoken about in seconds, fix verified |

The person who knows the task labels it while doing it, by speaking Hindi, with no reading, typing or annotation tool.

### What went wrong (short version)

The full list is in **[FAILURES.md](research/FAILURES.md)**:
- The hand detector nagged about hands that were plainly visible (MediaPipe misses hands holding cloth).
- Thrown cloths weren't asked about.
- A flagged slip was never asked, because the session ended first.
- "उह" ("uh") was saved as an answer.
- "हाँ" ("yes") to a doubt question was parsed as *unsure*.
- A phone froze and the assistant talked to nobody.
- Hindi speech-to-text misheard everyday code-mixed speech.
- We claimed a 0.4 s reply that measures at 1.1 s.
- We first reported 32 labels. Counted properly, it is 14.

Each entry gives the evidence, the cause, the fix, and whether the fix is verified.

### Limits

- One wearer (the author), one task, about 20 minutes, and many slips staged on purpose.
- The WITHOUT condition is small.
- The system changed between sessions.
- Treat this as a working prototype with early measurements, not a controlled study. The next experiments are listed in the [report](research/REPORT.md#6-next-experiments).

### Reproduce the numbers

```bash
uv run python tools/research_metrics.py
```

This reads `sessions/*/` (events.jsonl, quality.csv, meta.json, mic.wav) and writes `research/data/` and
`research/figures/`. Raw sessions aren't in the repo because of size. The per-session numbers are in
[research/data/sessions.csv](research/data/sessions.csv), and every conversation is in
[deliverables/ALL_RECORDS.md](deliverables/ALL_RECORDS.md).

## Demo videos

All three are built from real recordings (8–9 Dec 2026): head camera on the left, wrist camera on the right, the
wearer's own mic and the assistant's voice as recorded, with Hindi + English captions of what each side said and
what was saved. Click a picture to play it in the browser (all three are on one [video page](https://adityakk9031.github.io/hindi-voice-copilot/)); the files are in [docs/videos/](docs/videos/).

### 1 · Without the assistant (4:56)
Both recordings made with the assistant off, in full, then replays of the camera problems nobody told the wearer about.

[![Without the assistant – play](docs/img/1_without_assistant.jpg)](https://adityakk9031.github.io/hindi-voice-copilot/#without)

**[▶ Play video: Without the assistant](https://adityakk9031.github.io/hindi-voice-copilot/#without)**

### 2 · With the assistant (5:12)
Camera fix + opening questions; folded clothes kept apart → low confidence → "is this right?" → "what is the right way?";
cloth dropped on the floor; half-folded cloth on the stack; "ये क्या है?" ("what is this?"); barge-in.

[![With the assistant – play](docs/img/2_with_assistant.jpg)](https://adityakk9031.github.io/hindi-voice-copilot/#with)

**[▶ Play video: With the assistant](https://adityakk9031.github.io/hindi-voice-copilot/#with)**

### 3 · Explanation (5:10)
Narrated: the problem, setup, how it behaves, three real examples with the original sound, what gets saved, results,
with vs without, testing, honest limits.

[![Explanation – play](docs/img/3_explanation.jpg)](https://adityakk9031.github.io/hindi-voice-copilot/#explain)

**[▶ Play video: Explanation](https://adityakk9031.github.io/hindi-voice-copilot/#explain)**

Every recording, conversation and low-confidence label in one place: [deliverables/ALL_RECORDS.md](deliverables/ALL_RECORDS.md) ·
reports: [deliverables/](deliverables/README.md).

# The system

Hindi speech-to-text and text-to-speech: **Speko** (streaming). Scene and reply understanding: OpenAI vision LLM.
Pixel checks: OpenCV + MediaPipe. Everything runs from a Python hub on a MacBook Air. Design notes: [PLAN.md](PLAN.md).

## How it fits together

```
Head phone (Chrome): camera + mic + wired earphones ─┐
Wrist phone (Chrome): camera ────────────────────────┤  WebSocket over the same Wi-Fi, frames timestamped on each phone
                                                     ▼
Mac hub  (python -m copilot)
  clock.py     per-phone clock sync → one session clock for all streams
  session.py   frames + timestamps, mic audio, quality.csv, events.jsonl, MP4s built at stop
  quality.py   layer 1: every frame – hands (MediaPipe), blur, darkness, blocked lens, shake, speed, dropped stream
  brain.py     layer 2/3: OpenAI gpt-6-luna – scene understanding every ~6 s; understanding the wearer's replies
  voice.py     VAD on the Mac (barge-in, end of turn) + Speko streaming STT/TTS in Hindi
  dialogue.py  what to say and when, one open request at a time, follow-through checks, logging
  server.py    HTTPS + WebSockets, dashboard API
```

## Setup (once)

Requirements: macOS, [uv](https://docs.astral.sh/uv/), ffmpeg (`brew install ffmpeg`), two Android phones with Chrome, wired earphones with a mic.

```bash
uv sync
```

```bash
mkdir -p models && curl -L -o models/hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
```

Create `.env` in the project folder:

```
OPENAI_API_KEY=sk-...
SPEKO_API_KEY=sk_speko_...
```

Without keys the hub still records and runs the fast checks. It logs what it would say, but nothing is spoken and nothing is sent to a vision model.

## Run

```bash
uv run python -m copilot
```

It prints two addresses:

1. **Dashboard** on the Mac: `https://localhost:8443/`
2. **Phones** (same Wi-Fi): `https://<mac-ip>:8443/phone`. Chrome warns about the self-signed certificate: tap *Advanced → Proceed*.

On each phone, tap **HEAD** or **WRIST** and allow the camera (and the mic on the head phone). Plug the earphones into the head phone. Keep both screens on; the page asks Chrome to stop them sleeping.

Mount the phones: the head phone on a head strap, tilted down so both hands are in view; the wrist phone on the forearm, looking at the fingers.

On the dashboard:
- **Start WITH assistant** or **Start WITHOUT assistant**. "Without" records and measures everything but never speaks, which gives the baseline for comparison.
- **Sync flash**: point both cameras at the Mac screen and press it. The three white flashes let `tools/analyze.py --sync` measure the real offset between the two feeds.
- **Stop**: saves everything to `sessions/<id>/` and builds the MP4s.

## What gets saved

| File | Contents |
|---|---|
| `head.mp4`, `wrist.mp4` | video with each frame at its recorded time (variable frame rate) |
| `frames/<role>/*.jpg`, `<role>_frames.csv` | every original frame, with session time, hub time and phone time |
| `mic.wav`, `mic_chunks.csv` | wearer's microphone |
| `assistant.wav` | what the assistant said in the earphone, at the moment it played, cut where the wearer interrupted |
| `proof.mp4`, `proof.srt` | made by `tools/proof_video.py`: head and wrist side by side, wearer and assistant audio, subtitles for every line said, heard, fixed or labelled |
| `quality.csv` | per second per camera: fps, brightness, sharpness, motion, blocked, hands visible, usable |
| `events.jsonl` | every assistant utterance (Hindi + English), every wearer utterance, barge-ins, requests done/failed, answers turned into labels with the video span they describe, problem start/end |
| `meta.json` | settings, clock offsets, final statistics |

## Low-confidence moments (was this step right?)

A recording shows what was done, but not whether it was the right way. When the scene model sees a step that looks
unusual for the task (for example, a salt box not put back, vegetables chopped in two places, a cloth dropped on the
floor or left half-folded), it:

1. Marks the moment as low confidence on the timeline (`low_confidence` event with the video span).
2. Waits until the step is over, then asks a neutral question in Hindi ("नमक का डिब्बा यहीं रखना है?", "should the salt box stay here?").
3. Records the wearer's exact words. If the answer is "no" or "I was in a hurry", it asks a follow-up: "तो सही तरीका क्या है?" ("then what is the right way?").
4. Saves a `review` record: what looked doubtful, the video span, the verdict (correct / wrong / hurry / unsure),
   the reason, the right way, the span where they demonstrate it, and every statement with its timestamps.
   Confidence becomes `confirmed_correct`, `confirmed_wrong_with_fix`, `confirmed_wrong`, or stays `low` if unanswered.

This works for any household task (cooking, chopping, cleaning, dishes, laundry): the categories are
`not_put_back`, `placed_apart`, `left_unfinished`, `different_method`, `order_changed`, `hygiene_safety` and `other`.
The scene model gets two older head frames (about 15 s and 35 s ago) and a running note of where things were taken from
and put down, so it can notice "taken from the shelf, not put back". It never tells the worker they did it wrong; it asks.

## Measuring ("Prove")

```bash
uv run python tools/analyze.py sessions/<without-session> sessions/<with-session>
```

```bash
uv run python tools/analyze.py --sync sessions/<id>
```

```bash
uv run python tools/proof_video.py sessions/<without-session> sessions/<with-session>
```

```bash
uv run python tools/bench_vision.py samples/head.jpg samples/wrist.jpg
```

1. The first command compares the two recordings: usable % per camera, time with problems, requests done, time to fix, labels gained. The report is saved in `reports/`.
2. `--sync` measures the true offset between the cameras, using the flashes.
3. `proof_video.py` makes one video per session you can watch: both cameras, both voices, subtitles (turn them on in VLC or QuickTime).
4. `bench_vision.py` compares OpenAI models on real frames: speed, tokens and cost.

## Flow test (the whole agreed conversation, no phones)

```bash
uv run python tools/flow_test.py
```

Runs the real dialogue logic for 320 s of session time (2x speed) against a scripted world and a scripted wearer:
opening questions (task, things used, where things go when done) → expectations built → wearer looks up →
correction + verified fix → cloth dropped → low confidence → "is this right?" → "no, it's wrong" → "then what's the
right way?" → right way saved → wrist covered → fix verified → cloth put apart on purpose → "that's right" → saved as
correct → "ये क्या है?" ("what is this?") → object answered → "बाद में" ("later") → silence. The Hindi answers are understood by the real model
(`--offline` uses rule-based stand-ins). It prints a pass/fail list and writes `reports/flow-test-*.md`.

## Testing without phones

```bash
uv run python tools/fake_phone.py head --seconds 30
```

```bash
uv run python tools/fake_phone.py wrist --seconds 30
```

Run each in its own terminal. Add `--video clip.mp4` to stream a real clip.

## Tuning

All thresholds and pacing live in `copilot/config.py`, and each can be overridden in `.env`. The main ones:
- Darkness, blur and blocked-lens limits.
- How long a problem must last before the assistant speaks (`ISSUE_PERSIST_S`).
- Gaps between prompts (`URGENT_GAP_S`, `NORMAL_GAP_S`).
- Barge-in sensitivity (`BARGE_IN_MS`, `VAD_AGGRESSIVENESS`).
- Speko provider, model and voice (`STT_PROVIDER`, `STT_MODEL`, `TTS_VOICE`).
- Vision model and interval (`VISION_MODEL`, `VISION_INTERVAL_S`).

## Adding a sensor

A new sensor is one more WebSocket client:
1. It sends `{"type":"hello","role":"<name>"}`.
2. It answers the hub's clock `ping`s.
3. It sends `[kind][float64 phone ms][payload]` packets.

The hub syncs its clock the same way and records it under its role. A check in `quality.py` can then subscribe to it. Nothing else changes.

## License and credit

Copyright 2026 **Aditya Kumar Singh**.

This project is open source, and **credit is required** for any use:

| Part | License | What you must do |
|---|---|---|
| Source code (`copilot/`, `tools/`, `static/`) | [Apache License 2.0](LICENSE) | keep the [LICENSE](LICENSE) and [NOTICE](NOTICE) files, and mark what you changed |
| Research report, figures, data, records, videos (`research/`, `deliverables/`, `docs/`, `PLAN.md`) | [CC BY 4.0](LICENSE-DATA.md) | credit the author, link this repo and the license, and say what you changed |

**How to credit:** "Based on *Voice in the loop* by Aditya Kumar Singh,
https://github.com/Adityakk9031/hindi-voice-copilot". For papers, use [CITATION.cff](CITATION.cff) (GitHub's
"Cite this repository" button).

Using the code, data or results without credit breaks these licenses. If you build on the design or the findings,
please cite the project as well.

