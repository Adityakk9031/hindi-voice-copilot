# Failure log

Every real failure found while building and testing the system, in the order they happened. Each entry gives the
evidence from the session logs, the cause we found, what was changed, and whether the change has been verified on a
real recording. Sessions are folder names under `sessions/` (not in the repo, because of size). The quotes come from
their `events.jsonl`.

| # | What broke | Where it showed up | Fixed? |
|---|---|---|---|
| F1 | The assistant kept saying "can't see your hands" while the hands were plainly in view | 8 Dec 23:05 | ✅ verified 9 Dec |
| F2 | Thrown and set-apart cloths got no question at all | 8 Dec 23:05 | ✅ verified 8 Dec 23:29, 9 Dec |
| F3 | A slip was flagged but never asked about | 8 Dec 23:29 | ✅ verified 9 Dec |
| F4 | A half-folded cloth on the stack was described as "folded" | 8 Dec, late tests | ✅ verified 9 Dec |
| F5 | "उह," ("uh,") was saved as an answer | 8 Dec 23:05 | ✅ verified 9 Dec |
| F6 | "हाँ" ("yes") to a question about a doubtful step was parsed as *unsure* | 9 Dec 09:24 | ❌ open |
| F7 | The head phone froze, so the assistant talked to nobody | 8 Dec 23:44 | ⚠️ fix written, not yet seen on a real freeze |
| F8 | A one-word "और।" ("and.") was saved as "the right way" | 9 Dec 09:24 | ✅ (display) / ⚠️ (log still keeps it) |
| F9 | The brown bedsheet under the work was treated as a cloth to judge | 9 Dec | ✅ |
| F10 | Hindi speech-to-text mishears casual, code-mixed speech | several | ❌ open |
| F11 | We claimed a "0.4 s" reply. Measured, it is 1.1 s | analysis, 11 Dec | ✅ corrected in the report |
| F12 | Camera quality didn't measurably improve | analysis | ❌ open: a research finding |
| F13 | We reported 32 labels. The correct count is 14 | analysis, 28 Dec | ✅ corrected in the report and script |
| F14 | "ओके। ठीक है।" ("okay, all right") was saved as the task | 9 Dec 09:24 | ❌ open (left out of the count) |

---

### F1 · The hand-detector nag
**Seen:** In 8 Dec 23:05 the assistant kept repeating "हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो।" ("I can't see your hands. Lower your head a little.") while the wearer was folding in full view.
**Cause:** MediaPipe's hand detector misses hands that are holding cloth. The fingers are hidden in the fabric. Its "no hands" was trusted on its own.
**Change:**
- `head_no_hands` is ignored for 15 s after the vision model has seen hands.
- The wrist camera's "off target" warning needs two vision looks in a row, not one.

**Still true:** In the numbers, "hands visible" stays at 18–32 % of seconds even in good sessions (see F12).

### F2 · Slips that were never asked about
**Seen:** In 8 Dec 23:05 the wearer deliberately threw cloths and kept some apart. Nothing was flagged. The wearer's comment in that session: "जो चीज़ गिरा है उसके बारे में तो पूछ" ("at least ask about the thing that fell").
**Cause:** The vision prompt treated a messy bed as normal for folding.
**Change:** The prompt got a "strongest signals" section, where these are *always* a doubt:
- an item on the floor or thrown (`hygiene_safety`, score 0.2–0.3);
- finished items in two places (`placed_apart`, 0.3);
- a half-done item put down (`left_unfinished`, 0.3).

**Verified:**
- 8 Dec 23:29: the floor drop was flagged, asked and answered.
- 9 Dec 09:24: the set-apart cloth and the half-folded cloth were flagged, asked and answered.

### F3 · Flagged but never asked
**Seen:** In 8 Dec 23:29 a set-apart pink cloth was flagged at 152–162 s. The question waited for a 20 s quiet gap, and the session ended first. It stays as `low` confidence with no answer.
**Change:** Flagged doubts go into a queue (max 3). They're asked within about 6 s once the hands go idle. Anything still queued at the end is saved as an unanswered review, so it isn't lost.

### F4 · "Half-folded" read as "folded"
**Seen:** A lumpy, half-folded cloth on top of a neat stack was described as folded.
**Change:** The prompt now defines a neat fold (a flat rectangle) against a bad one (lumpy, bunched, hanging edges), and says to check the TOP item of a stack.
**Verified:** 9 Dec 09:24 at 141–150 s. It was flagged at 0.3, the wearer said "नहीं, नहीं… इसे फोल्ड करके रखना।" ("no, no… fold it before putting it down."), and it was saved as wrong with the fix.

### F5 · Hesitation saved as an answer
**Seen:** In 8 Dec 23:05 the answer to "which things will you use?" was saved as `items → "उह,"` ("uh,").
**Change:** A reply made only of hesitation words (`उह`, `उम`, `अं`, `हम्म`, …) keeps the question open.
**Verified:** On 9 Dec this happened twice, and both times the real answer that followed was saved.

### F6 · "Yes" to a negatively framed doubt
**Seen:** On 9 Dec at 96.8 s the question was "ये कपड़े एक जगह रखने हैं?" ("should these clothes be kept in one place?"). The wearer said "हाँ।" ("yes."). That means *yes, they should be together, so leaving them apart was wrong*. The model saved `verdict: unsure`.
**Cause:** The question asks about the *right* state, not the *observed* one. A bare "yes" is then ambiguous to the model.
**Next:** Phrase every review about the observed state ("ये कपड़ा अलग रखना ठीक है?", "is it okay to keep this cloth apart?"). Or pass the question's polarity to the reply parser.

### F7 · The frozen phone
**Seen:** In 8 Dec 23:44 Android froze the head phone's camera and mic about 30 s in. The page stayed open and kept sending the same frame. The numbers for that session:
- head usable 2.8 %;
- the longest stretch with no usable head video: 106 s.

The assistant kept talking into earphones that weren't playing. While testing, we first blamed the wrong cause (the phone lying on the bed). Only frame-by-frame checking found the freeze.
**Change:**
- The phone page now runs a watchdog that restarts a frozen camera or muted mic, and asks for a tap if audio is paused.
- The dashboard alarms when a phone stops sending video.
- The assistant doesn't speak while the head stream is lost.

**Not yet verified:** the watchdog on a real freeze.

### F8 · Junk "right way"
**Seen:** On 9 Dec the wearer said "और।" ("and.") right after a review closed. It was attached as a follow-up statement, and the first version showed it as the right way.
**Change:** Follow-ups are shown only when they have 3+ words. The raw statement stays in the log, and filtering it there is still to do.

### F9 · The bedsheet
**Seen:** The brown bedsheet covering the bed was sometimes judged as a cloth left unfolded.
**Change:** The prompt now says the large sheet under the work is the work surface, not a task item.

### F10 · Speech-to-text on everyday Hindi
**Seen:**
- "मैंने। उह, चपोतरा।" (garbled; nothing like this was said)
- "आज मैं कपड़े चकोत रहा हूँ।" ("today I am chakot-ing the clothes"; probably "समेट", gathering, misheard)

The LLM then "understood" the first one as *"I am folding the clothes"*. That's right this time, but it's partly a guess.
**Why it matters:** A wrong transcript followed by a confident interpretation is the worst case for labels: the result looks clean but isn't.
**Next:** Save the transcript confidence. Mark labels whose transcript has low confidence. Test on a set of code-mixed household Hindi. Try Hindi-tuned models (IndicConformer, whisper-small-hi).

### F11 · Our own latency claim
We had said the assistant acknowledges a reply in "about 0.4 s". The logs can't show that, because `t_end` is when the transcript *arrived*. Measured from the audio:
- end of speech → acknowledgement: **1.10 s median** (n = 12);
- 0.7 s of that is the end-of-turn silence we wait for.

The 0.4 s was the time *after the transcript*, not after the person stopped talking.

### F12 · No measurable improvement in camera quality
With the assistant, the median hands-visible share was 29 %, against 24 % without. The ranges overlap, and with this little data that's no measurable change. Individual corrections work (11 fixed and verified, median 10 s). But the biggest cause, the detector itself, isn't something the wearer can fix by moving. The value of the voice loop so far is in **labels**, not in **footage**.

### F13 · Our own label count
We first reported 32 labels and 3.4 per minute. The script counted each opening answer twice, because the log stores it as both `annotation` and `task_context`. It also counted late parts of an answer separately, answers that were only filler, and a doubtful step that was never asked about.
**Change:** `tools/research_metrics.py` now counts each question once and ignores filler-only answers. The result is **14 distinct labels**, or 1.5 per minute in the 3 sessions with the full pipeline.

### F14 · "Okay" saved as the task
**Seen:** On 9 Dec the wearer said "ओके। ठीक है।" ("okay, all right") just as the assistant asked what the task was. It was saved as the answer, and the question wasn't asked again.
**Next:** Treat acknowledgement-only replies like hesitations, so the question stays open.
