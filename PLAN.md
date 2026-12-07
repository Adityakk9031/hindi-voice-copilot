# Voice co-pilot for live data collection — build plan

Due: **Friday 11 Dec 2026, 5 pm**. Today: Mon 7 Dec.

## 1. Hindi support in Speko (checked 7 Dec)

**Speech-to-text (Hindi, streaming)** — from Speko's Hindi benchmark (n=50 clips, Nov 2026):

| Model | Hindi WER | First partial (p50) | Final after speech ends (p50) |
|---|---|---|---|
| Azure MAI-Transcribe-2 Streaming | 8.1% | 1.05 s | not published |
| Soniox stt-rt-v6 | 8.2% | 1.72 s | 0.99 s |
| Soniox stt-rt-v5 (retires 15 Dec) | 8.6% | 1.48 s | 0.88 s |
| OpenAI GPT Live Transcribe | 9.9% | 1.69 s | — |
| ElevenLabs Scribe v3 Live | 10.8% | 1.07 s | 1.60 s |
| Deepgram Nova-3 | 14.0% | 1.00 s | — |

The top five are statistically tied. These are clean-audio numbers: **no noisy-room or Hinglish results exist**, so we must measure that ourselves.

**Text-to-speech (Hindi)** — from Speko's public benchmark API (`language: hi`):

| Model | Naturalness (Elo) | Latency | Hindi voices |
|---|---|---|---|
| Cartesia sonic-3.5 | 1736 | 132 ms | Sneha (F), Kabir (M) |
| Speechify simba-3.5 | 1680 | 69 ms | Mihika (F, Indian) |
| ElevenLabs eleven_v3_conversational | 1490 | 215 ms | Palak M (F), Kartikayy (M) |
| MiniMax speech-2.8-hd | 1522 | 1346 ms (too slow) | News Anchor (F) |

**Verdict:** Hindi is supported both ways. Starting picks: **Soniox stt-rt-v6 or Azure** for STT, **Cartesia sonic-3.5 (Sneha/Kabir)** for TTS. Final pick after our own noisy-room test (step 0 below).

**Things Speko does NOT do (we build them on the Mac):**
- No voice-activity detection → Mac runs its own VAD (webrtcvad / Silero) for barge-in and end-of-turn.
- The API key must never go on a phone → all Speko calls go from the Mac.

Connections: `wss://router.speko.dev/v1/stt/stream` (send PCM16 16 kHz mono, get `transcript.delta` / `transcript.final`), `wss://router.speko.dev/v1/tts/stream` (send `input.append` text, get PCM audio; `input.cancel` to stop on barge-in). Provider can be pinned with `routing: {"mode":"explicit","provider":…,"model":…}`.

## 1b. Who does the "thinking" — three layers

Speko only converts speech ↔ text. Its LLM is **text-only** (docs: image parts are refused), so it cannot look at the camera. The reasoning is split by speed:

| Layer | Runs | Speed | Does |
|---|---|---|---|
| **1. Fast checks** — OpenCV + MediaPipe on the Mac | every frame | ~10–30 ms | hands visible, blur, shake, darkness, camera blocked, hand direction/speed, frame drops. Triggers corrections and verifies most requests. No AI API, never late. |
| **2. Scene understanding** — vision-language model | every ~3–5 s on 2 keyframes (head+wrist) + on demand | ~1–2 s | what task/step is happening, which object is held, did the step succeed, what is unclear and worth asking, verify requests the fast checks can't ("lifted the cup to the left?"). Returns JSON. |
| **3. Conversation brain** — text LLM | per wearer turn | ~1 s (reasoning off) | picks what to say from layer 1+2 findings, phrases it in short Hindi, understands the wearer's answer and turns it into labels. |

Speko STT/TTS wrap around layer 3 (ears and mouth).

**Model choice for layer 2 (needs its own API key, not Speko):**
- Recommended: **Claude Haiku 5.5** — vision, fast, reliable JSON; can also do layer 3 so one model handles all reasoning.
- Alternatives: Gemini Flash, OpenAI mini models (both vision-capable).
- Bonus later: a small local vision model (Qwen-VL class) via Ollama/MLX on the M-series Mac.

Layer 3 can be Speko's LLM (same key) or the same vision model. Fewer moving parts → use the vision model for both unless Speko's is clearly faster.

**AssemblyAI option (checked 7 Dec, from its public `/v1/models`):**
- AssemblyAI LLM Gateway is OpenAI-compatible, 65 models, and describes itself as **text-to-text** → no camera/vision through it.
- Its Qwen models are text-only:
  - `qwen3.5-4b-32k-fast`: first token 0.11 s, quality 74
  - `qwen3-32B`: 0.57 s, quality 82
  - `qwen3-next-80b-a3b`: 0.60 s, quality 87
- Strong fast alternatives: `gemma-4-31b` (0.51 s, quality 93), `claude-haiku-5-5` (1.49 s, quality 92).
- → Good fit for **layer 3** (conversation brain). Not for layer 2.
- AssemblyAI's own Hindi STT (Universal-3.5 Pro) scores 17.4% WER vs 8.2% for Soniox → keep STT on Speko.

**Qwen for vision = run it locally:** Qwen-VL (e.g. Qwen3-VL 4B/8B, 4-bit) via MLX or Ollama on the 16 GB Mac.
- Only needs to answer every 3–5 s in English JSON. Hindi is not needed here.
- Doubles as the "local models" bonus.
- Must measure latency and accuracy first. If it's too slow or wrong, fall back to a cloud vision model (Claude Haiku 5.5 / Gemini Flash).

**Chosen setup, no new keys or purchases:**
| Job | Runs on |
|---|---|
| Hindi ears + mouth | Speko STT + TTS (key we have) |
| Conversation brain (text) | Speko LLM, same key, `reasoning_effort: none` |
| Vision | local Qwen-VL on the Mac (free download) |
| Fast checks | OpenCV + MediaPipe on the Mac |

**Why not Claude Code as the live brain:**
- It's an interactive coding tool, not a real-time API: about 5–20 s per call, plus usage limits.
- A 15-minute session at one call every 4 s is about 225 calls. Two sessions, testing and a live demo multiply that.
- Judges must be able to run the system without our personal login.
- **Good use:** offline, after a session — review the recording, write the analysis for the "Prove" part, and help build the system.

**UPDATE 7 Dec — OpenAI key ($5 credit) for the vision layer.** From OpenAI's official pricing and model pages:

| Model | Images? | $ in / out per 1M | Status |
|---|---|---|---|
| **gpt-6-luna** ← pick | yes | 0.10 / 0.50 | current, cheapest |
| gpt-5.6-luna (backup) | yes | 0.20 / 1.20 | current |
| gpt-5.4-mini (if luna is too weak) | yes | 0.75 / 4.50 | current |
| gpt-5-nano, gpt-5-mini | yes | 0.05/0.40, 0.25/2.00 | **shut down 11 Dec = our deadline. Do not use.** |

**Budget estimate for gpt-6-luna** (two frames shrunk to 512×384, ≈800 tokens in and 100 out per look):
- ≈ $0.00013 per look
- ≈ $0.02 per 15-minute session at one look every 5 s
- ≈ $1 for 10 hours of testing, recordings and demo
- **$5 is enough.** Conversation (layer 3) can also run on gpt-6-luna text, which costs pennies.

Caveat: OpenAI doesn't publish image-token counts for gpt-6-luna yet → measure real usage with `tools/bench_vision.py`.

**Audio stays on Speko.**
- OpenAI names Hindi only for text-to-speech, and says its voices are "optimized for English".
- Its text-to-speech models shut down 6 Jan 2027.
- No OpenAI speech-to-text page names Hindi.
- Speko has measured Hindi results: STT 8.2% WER, and native Hindi voices.
- Backup STT: OpenAI `gpt-transcribe` ($0.0045/min, streaming).
- Skip OpenAI's realtime voice models: audio costs $10–20 per 1M tokens, and Hindi isn't confirmed.

**Flow from image to Hindi speech (agreed 7 Dec):**
```
frames ─► gpt-6-luna ─► JSON {issue, say_en, say_hi, verify} ─► Speko TTS (say_hi) ─► earphones
                                     └──────────────► events.jsonl (en + hi + issue + video time)
```
1. **No separate translation step.** The same gpt-6-luna call writes the short Hindi sentence (Devanagari) *and* the English one. One call means less delay, less cost and fewer errors. English is kept for the dataset and the write-up.
2. **Common corrections use fixed Hindi sentences**, pre-recorded once with Speko TTS and cached as audio files. Examples: hands out of view, camera blocked, too dark, too fast. They play instantly, sound the same every time, and cost no model call. Model-written Hindi is used only for things a template can't cover (questions about the scene, follow-ups).
3. **Correct the recording, not the worker's craft.**
   - The worker knows their job better than the model. "You're doing it wrong" disrupts them, and natural variation (and even mistakes) is valuable robot data.
   - So the assistant says what to change for the *camera* ("हाथ कैमरे में रखो", keep your hands in the camera's view).
   - It *asks* about what it can't see or understand ("ये किस लिए?", what is this for?).
   - Only if the task itself fails (something drops or spills) does it ask what happened, without judging.
4. Every message carries a `verify` condition, so the follow-through checker knows when the request was done.
5. **Wearer's reply:** Speko STT (Hindi text) → gpt-6-luna → English labels attached to that moment in the video.

Real-time rule: **layer 1 alone must keep the assistant useful**; layers 2–3 add understanding but never block a correction.

## 2. Architecture

```
 Head phone (Chrome)            Wrist phone (Chrome)
 camera + mic + earphones       camera only
        │  WebSocket: JPEG frames + PCM audio, each with phone-clock timestamp
        ▼                                ▼
 ┌──────────────────────── Mac hub (Python, FastAPI) ────────────────────────┐
 │ Clock sync (NTP-style ping per phone) → every frame on one session clock │
 │ Recorder: per-camera MP4 + frames.csv timestamps, audio WAV              │
 │ Quality monitor: OpenCV + MediaPipe Hands, per frame + session totals    │
 │ Dialogue manager: decides what/when to say, tracks open requests         │
 │ Follow-through checker: verifies each request from the video             │
 │ Voice: VAD → Speko STT (Hindi) → LLM → Speko TTS (Hindi) → earphones     │
 │ Event log: events.jsonl, everything timestamped and linked to video      │
 │ Dashboard (browser on Mac): both feeds, live metrics, conversation       │
 └──────────────────────────────────────────────────────────────────────────┘
```

**New sensors later** (IMU, depth, a third camera): each is just another stream client with a `sensor_id`, its own clock-sync handshake, and a writer. The quality monitor subscribes to the streams it understands. Nothing else changes.

**Sync proof:** at session start, the Mac screen flashes / wearer claps once; both cameras see it, and we measure the real offset between the feeds and report it.

## 3. What the assistant looks for ("Notice") and why

Rule for choosing checks: *would someone teaching a robot from this video, who was never in the room, lose information?*

**Moment checks (every frame, cheap, on the Mac)**
| Check | How | Why it matters |
|---|---|---|
| Hands out of head-cam view | MediaPipe Hands | Robot learns from hands; no hands = useless frames |
| Hands at frame edge / head tilted up | hand position in frame | Usually the camera is aimed too high; one quick fix |
| Wrist cam blocked or not seeing the grip | dark/uniform frame, no hand-object in view | The grip is the most valuable detail and only the wrist cam has it |
| Motion blur / fast head turns | Laplacian sharpness + optical-flow magnitude | Blurry frames can't be labelled |
| Too dark / backlit / overexposed | brightness histogram | Same |
| Stream dropped / frames lost / clocks drifting | frame gaps, sync offset | Data silently lost |

**Session checks (rolling over minutes)**
| Check | Why |
|---|---|
| % usable time per camera | Overall value of the recording |
| Long idle stretches | Wasted footage |
| Same motion repeated the same way | Robots need variation (other hand, other direction, other grip) |
| Steps whose purpose can't be seen | Intent, object names, weight/force, "why" — only the wearer knows → ask them |

## 4. Talking ("Talk") and staying out of the way

- Hindi only, short sentences (≤ 8 words), no technical words. Example: "सिर थोड़ा नीचे करो, हाथ नहीं दिख रहे।" ("Lower your head a little, your hands aren't visible.")
- **Barge-in:** while the assistant is speaking, the Mac VAD listens to the mic; when the wearer speaks it sends `input.cancel` and stops the audio at once.
- **Noise:** wired earphones with an inline mic (Bluetooth adds delay and degrades the mic in Chrome), browser noise suppression on, VAD threshold tuned in the real room.
- **Not disrupting:**
  - one open request at a time
  - at least ~45 s between non-urgent prompts
  - questions only during pauses (hands still)
  - urgent issues (camera blocked) can interrupt
  - the wearer can say "बाद में" (later) or "चुप" (quiet) to snooze
  - the assistant's voice goes only to the earphones, so it is not in the recording.
- Two kinds of turns: **corrections** (fix the camera/pace) and **questions** (what the camera can't see: "ये कौन सा मसाला है?" — "Which spice is this?").

## 5. Follow-through

Every request is a record with a checkable condition and a deadline:

| Request | Verified when |
|---|---|
| "Lower your head" | hands visible in the centre of the head cam ≥ 80% of the next 5 s |
| "Go slower" | hand speed drops below the threshold |
| "Lift the cup to the left" | cup detected (MediaPipe object detector) and wrist moves left while holding it |
| "Do it with the other hand" | left/right hand label flips |
| A question | an answer was transcribed and parsed |

Done → logged, never asked again. Not done by the deadline → asked once more, differently, then dropped and logged as failed.

## 6. Memory / dataset ("Remember")

`sessions/<id>/`
- `head.mp4`, `wrist.mp4`, `*_frames.csv` (per-frame session timestamps), `mic.wav`
- `quality.csv` — per-second metrics
- `events.jsonl` — every utterance from both sides:
  `{t_start, t_end, speaker, text_hi, text_en, kind, request_id, trigger, video_span:[t0,t1], parsed:{...}, outcome}`
- `annotations.json` — the wearer's answers turned into labels on the video timeline (e.g. `{t: 312.4–318.0, object: "जीरा / cumin", reason: "tadka"}`)

## 7. Proof ("Prove")

Same task, same wearer, two ≥ 15-minute recordings: **A = without assistant, B = with assistant.** Same offline analyzer runs on both:
1. % usable seconds (hands visible + sharp + exposed) per camera.
2. % time both cameras usable at once.
3. Number of steps with a known purpose / object name (from the wearer's answers vs. none).
4. Request success rate and time-to-fix in B.
5. Blind check: give each recording to someone who wasn't there; count how many questions about the task they can answer.

Honest limits to state: one wearer, order effect (B was recorded second), the assistant's own thresholds define "usable".

## 8. Schedule

| Day | Goal |
|---|---|
| **Mon 7** | Speko key test (Hindi STT/TTS in noise). Hub + both phones streaming, synced, recording. |
| **Tue 8** | Quality monitor + dashboard. Voice loop with barge-in. |
| **Wed 9** | Follow-through, event log, answer parsing. First full dry run, fix what breaks. |
| **Thu 10** | Record A and B (15+ min each). Run analysis. Record the 5–8 min demo video. |
| **Fri 11** | Write-up (≤ 3 pages), README, final commit, submit before 5 pm. Bonus (local models) only if time is left. |

## 9. To figure out right now

1. **Speko key** → put `SPEKO_API_KEY=...` in `.env`. Then: run 20 Hindi phrases through the top STT models with kitchen/fan noise; measure WER, latency, Devanagari vs. romanised output, Hinglish handling.
2. **Vision model key** — Speko can't see images. Need a key for Claude (recommended), Gemini or OpenAI for layer 2 (and layer 3). Local model later as the bonus.
3. **Phone capture** — browser page first (recommended), native APK only if testing shows problems.
4. **Mounts** — buy a phone head strap + forearm/wrist mount (≤ Rs 1,000 reimbursed, keep bills). Wired earphones with mic.
5. **Task for the two recordings** — needs hands + objects for 15+ min (making tea/dal, sorting/folding clothes, assembling something). Checks must stay task-agnostic because the judges will bring their own task.
6. **Wearer** — you, or a second person (closer to the real test).
7. **Questions to send Kollected:**
   - What makes footage valuable to them: target robot, resolution/fps, which labels?
   - May the recordings include the wearer's voice?
   - What format do they want the recordings and exchanges in?
