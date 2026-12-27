# Voice in the loop: what a live Hindi voice assistant adds to egocentric data collection

Research report · prototype built and tested 8–9 Dec 2026 · one wearer, one task (folding and stacking clothes)

All numbers here are computed by [`tools/research_metrics.py`](../tools/research_metrics.py) from the raw session
logs. Per-session values are in [`data/sessions.csv`](data/sessions.csv), aggregates in
[`data/summary.json`](data/summary.json), and every low-confidence review with the wearer's exact words in
[`data/reviews.json`](data/reviews.json).

---

## 1. Question

Robots learn household work from first-person recordings. A recording shows **what** happened. It doesn't show
**what was meant**, and it can't separate a slip from the method. A cloth dropped on the floor looks like part of the
task.

Usually that gap is closed later: an annotator watches the footage and guesses. We asked a different question:

> **If a voice assistant talks to the person *while* they record, in their own language, how much of that missing
> information can be captured at the source, and what does it cost in latency, interruptions and errors?**

We split this into four sub-questions:

| | Question | Measured by |
|---|---|---|
| RQ1 | Does a live voice loop add labels that pixels can't give? | labels per session, with vs without |
| RQ2 | Can a doubtful step be turned into ground truth by asking? | low-confidence flags → asked → answered → right way |
| RQ3 | Does spoken feedback improve the footage itself? | camera checks per second, time to fix after a spoken request |
| RQ4 | Is the loop fast and natural enough to talk to while working? | latency of each stage, barge-ins, unanswered questions |

## 2. Setup

| Part | What we used |
|---|---|
| Head camera + mic + earphones | Android phone in Chrome (no app), on a head strap |
| Wrist camera | second Android phone, strapped under the right wrist |
| Hub | MacBook Air M4, Python (FastAPI), clocks synced per phone (≈3 ms uncertainty) |
| Hindi speech | **Speko**: streaming speech-to-text and text-to-speech |
| Turn-taking | WebRTC VAD on the Mac: 200 ms to start a turn, 700 ms of silence to end it, 250 ms to barge in |
| Pixel checks (every frame) | OpenCV + MediaPipe: hands visible, blur, darkness, blocked lens, dropped stream |
| Scene understanding (every ~6 s) | vision LLM on both cameras: task step, objects, where things are, step confidence 0–1 |
| Reply understanding | LLM turns the wearer's Hindi into labels: intent, verdict, reason, right way |

**Conversation design** (one open request at a time):

1. **Opening questions:** what's the task, what will you use, where do things go when done. These answers are turned into a short plan with expectations.
2. **Camera corrections:** these are spoken only after a problem has lasted a few seconds. The pixel layer then checks that the fix actually happened.
3. **Low-confidence steps:** when the vision model scores a step ≤ 0.4 against the plan, it marks the video span. Once the step is over, it asks a neutral "is this right?" If the answer is no, it asks "then what's the right way?"
4. **Wearer-led questions:** the wearer can ask at any time, e.g. "ये क्या है?" ("what is this?").
5. **Snooze:** "बाद में" ("later") turns the assistant quiet. Talking over it stops it at once.

**Study set:** 8 real sessions with the assistant (17.1 min) and 2 without it (2.5 min). We excluded 2 empty starts and
2 synthetic end-to-end tests. One session (`20261208-234433`) is kept even though the head phone froze 30 s in. It's a
real failure and is reported as one.

## 3. Results

### RQ1 · Labels beyond pixels

![labels per session](figures/fig1_labels_per_session.png)

| | Without assistant | With assistant |
|---|---:|---:|
| Distinct labels | **0** | **14** |
| …usable answers from the wearer (task, items, where things go, other questions) | 0 | 9 |
| …doubtful steps the wearer explained | 0 | 3 |
| …objects named by the vision model when the wearer asked | 0 | 2 |
| Labels per minute (all 8 sessions) | 0 | 0.8 |
| Labels per minute (3 sessions with the full pipeline) | 0 | **1.5** |

Each question counts once, and answers made only of filler ("उह", "ओके") don't count. An earlier version of this
report said 32 labels (see failure F13). The WITHOUT value is 0 by design, because nobody asks anything there.

Every label is stored with its video span and the wearer's Hindi words as transcribed. Early sessions show 0 because the
labelling pipeline didn't exist yet. Those sessions only tested camera corrections and talking.

### RQ2 · Doubtful steps → ground truth

![low confidence funnel](figures/fig2_low_confidence_funnel.png)

| Session | What looked wrong | Asked | Wearer said | Saved as |
|---|---|---|---|---|
| 8 Dec 23:29 | pink cloth on the floor | "गुलाबी कपड़ा यहीं रखना है?" ("should the pink cloth stay here?") | "नहीं, वो गलती से गिर गया।" ("no, it fell by mistake") | wrong · *pick it up and put it back on the shelf* |
| 8 Dec 23:29 | folded cloth kept apart | – (session ended first) | – | stays **low** confidence |
| 9 Dec 09:24 | folded clothes in two places | "ये कपड़े एक जगह रखने हैं?" ("should these clothes be kept in one place?") | "हाँ।" ("yes") … "इन्हें इस पैक में एक जगह…" ("in this pack, in one place…") | **unsure** (see failure F6) · *put the folded clothes together* |
| 9 Dec 09:24 | half-folded cloth on the stack | "ये कपड़ा अभी ऐसे छोड़ना ठीक है?" ("is it okay to leave this cloth like this for now?") | "नहीं, नहीं… गलती से… इसे फोल्ड करके रखना।" ("no, no… by mistake… fold it before putting it down") | wrong · *fold it before putting it away* |

3 of the 4 flagged moments were asked about, and all 3 were answered. For each of them, the wearer's right way was saved
in their own words, next to the exact video span of the slip. A post-hoc annotator watching the same footage sees a
cloth on the floor. They can't know it was an accident, and they can't know what should have happened instead.

![session timeline](figures/fig6_session_timeline.png)

### RQ3 · Does it improve the footage? Mostly no

![camera quality](figures/fig3_camera_quality.png)

| % of seconds (median per session) | Without (2) | With (5, both phones live) |
|---|---:|---:|
| hands visible in head cam | 23.5 | 29.3 |
| head cam usable | 22.5 | 27.7 |
| wrist cam usable | 43.4 | 48.9 |
| both cams usable | 10.9 | 12.9 |

The medians are slightly higher with the assistant, and the ranges overlap almost completely. With 2 vs 5 short
sessions this is **no measurable improvement**. That's a real finding, not a rounding issue. Individual corrections
work, as the next chart shows. They don't change the overall framing percentage much, because the main cause
(MediaPipe missing hands that hold cloth) isn't something the wearer can fix.

![time to fix](figures/fig5_time_to_fix.png)

Spoken camera corrections: **11 fixed and verified**, 3 abandoned after two tries, 2 still open when the session ended.
Median time from the spoken request to the check passing: **10.1 s** (p90 14.4 s).

### RQ4 · Is the voice loop usable?

![latency](figures/fig4_latency.png)

| Stage | Median | p90 | n |
|---|---:|---:|---:|
| End of the wearer's speech → Hindi transcript (Speko, incl. 0.7 s end-of-turn silence) | 1.08 s | – | 28 |
| End of speech → short acknowledgement ("ठीक है, समझ गया", "okay, got it") | 1.10 s | – | 12 |
| End of speech → any assistant reply | 2.33 s | 4.26 s | 28 |
| Understanding the reply (LLM) | 1.75 s | 2.25 s | 48 |
| Vision look at both cameras | 4.21 s | 6.17 s | 94 |

End of speech is measured from the energy in `mic.wav`, not from the log, because the log only knows when the
transcript arrived. About 0.7 s of the 1.1 s is the silence we wait for before deciding the wearer has finished. The
rest is Speko finalizing the Hindi transcript.

| Conversation | Count |
|---|---:|
| Assistant utterances | 80 |
| Wearer turns understood | 51 |
| Questions asked / answered / unanswered | 19 / 16 / 3 |
| Barge-ins (wearer talked over the assistant, it stopped) | 19 |
| "उह…" ("uh…") hesitations that kept a question open instead of being saved as an answer | 2 |

**Cost:** 159 vision/LLM calls, $0.048 in total, about **$0.17 per recorded hour** for the OpenAI part. Speko usage
isn't included.

## 4. What this means for data labelling

| Label | From pixels after the fact | From the voice loop, at the source |
|---|---|---|
| What the task is and where things belong | guessed by the annotator | the wearer's own words, before they start |
| Was this step a mistake? | can't tell a slip from the method | verdict from the person who did it |
| Why it happened | invisible | "जल्दीबाज़ी में इधर रख दिया" ("I put it here in a hurry"), "गलती से गिर गया" ("it fell by mistake") |
| What the right way is | invisible | saved in the wearer's words, with the video span |
| What is this object? | annotator's guess | asked and answered during the recording |
| Bad footage | found weeks later | spoken about within seconds, fix verified |

The person who knows the task best does the labelling while they're still holding the cloth, in Hindi. They don't need
to read, type or learn an annotation tool. For data collection in India this matters: most of the people doing the work
are more comfortable speaking Hindi than writing English labels.

## 5. Threats to validity

- **One wearer, one task, about 20 minutes in total.** The wearer is also the author and knew the system. Many slips were staged on purpose.
- **Unequal comparison.** The WITHOUT condition is 2 sessions (2.5 min) against 8 WITH sessions (17.1 min). The camera comparison uses only the 5 WITH sessions where both phones were live.
- **The system changed between sessions.** Prompts and rules were fixed in between, so early and late WITH sessions aren't the same system.
- **"Hands visible" comes from MediaPipe,** which misses hands that are holding cloth. The camera-quality numbers understate the real framing.
- **The vision model isn't deterministic,** so the same slip may or may not be flagged on a re-run.
- **No ground-truth audit of label correctness yet.** We count labels, but we haven't had a second person check every one.

## 6. Next experiments

1. **More people and more tasks:** 5+ wearers, 3 tasks (laundry, kitchen, cleaning), with the order of with/without counterbalanced.
2. **Label accuracy:** have two annotators label the same footage without the voice record, then compare against the voice labels.
3. **Recall of slips:** stage a known list of slips and measure how many get flagged and asked. Right now it looks every ~6 s and misses some.
4. **Turn-taking:** lower the 0.7 s end-of-turn silence and measure the cost in cut-off answers.
5. **On-device:** replace the cloud parts with small local models and compare latency and accuracy:
   - Hindi STT: IndicConformer / whisper-small-hi;
   - TTS: Kokoro / IndicF5;
   - vision + language: Gemma-class E2B/E4B.

What went wrong along the way, in detail: [FAILURES.md](FAILURES.md).
