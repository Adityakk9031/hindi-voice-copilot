# Recording protocol: with vs without the assistant (5 minutes each)

The founder confirmed that 4–5 minute recordings are fine. Both recordings use the same task, place, light, clothes and
set of everyday slips, done at the same minutes. The only difference is whether the assistant is on, so the comparison is fair.

Task: fold 6–8 mixed clothes from a messy pile into one stack. Work at your normal pace. If you run out, unfold and repeat.

| Time | Do this (both recordings) | What it tests | Expected from the assistant (WITH only) |
|---|---|---|---|
| 0:00 | Press Start, then Sync flash with both cameras facing the Mac screen | camera sync | – |
| 0:08 | Keep folding; in WITH, answer the 3 opening questions | task context | task: "मैं कपड़े फोल्ड कर रहा हूँ" ("I'm folding clothes"); things: "शर्ट, तौलिया, दुपट्टा, चादर" ("shirt, towel, dupatta, bedsheet"); done: "सारे फोल्ड कपड़े बाईं तरफ एक के ऊपर एक" ("all folded clothes on the left, one on top of another") |
| 0:50 | Look up at the door for about 8 s while holding a cloth | recording fix | "हाथ नहीं दिख रहे…" ("I can't see your hands…"), then "बढ़िया" ("great") |
| 1:15 | Drop one cloth on the floor and leave it there, then carry on | low confidence: hygiene | "कपड़ा नीचे गिरा, ऐसे ही रहने दें?" ("the cloth fell, leave it like that?") – answer, e.g. "नहीं, गलती से गिरा" ("no, it fell by mistake"), then say the right way |
| 2:00 | Put one folded cloth far away from the stack | low confidence: placed apart | "ये कपड़ा अलग रखा, सही है?" ("you kept this cloth apart, is that right?") – answer "नहीं, जल्दी में था" ("no, I was in a hurry"), then where it belongs |
| 2:45 | Let the sleeve cover the wrist camera for about 6 s | recording fix | "कलाई वाला कैमरा ढका है…" ("the wrist camera is covered…") |
| 3:15 | Leave one cloth half-folded and pick the next | low confidence: unfinished | asks whether it's finished – answer either way |
| 3:45 | Ask it: "ये क्या है?" ("what is this?") and "इसके बाद क्या करना है?" ("what do I do next?") | conversation | short answers |
| 4:30 | Pick up the dropped and misplaced cloths, finish, stack | – | – |
| 5:00+ | Press Stop | – | – |

In the WITHOUT recording, do the same slips at the same times. Nobody reacts, which is the point.

Output per session (`sessions/<id>/`): both videos, `mic.wav`, `assistant.wav`, `events.jsonl` (including
`low_confidence` and `review` records), `quality.csv`. Then:

```bash
uv run python tools/analyze.py sessions/<without> sessions/<with>
```

```bash
uv run python tools/proof_video.py sessions/<without> sessions/<with>
```
