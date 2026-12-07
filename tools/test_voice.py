"""Check the Speko Hindi voice path end to end, without phones.

  uv run python tools/test_voice.py                       # TTS -> WAV, then STT on that audio, for each STT model
  uv run python tools/test_voice.py --noise 0.3           # same, with background noise mixed in (0..1)
  uv run python tools/test_voice.py --wav my_recording.wav

Prints latency (time to first audio, time to final transcript) and the transcripts.
"""
import argparse
import asyncio
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from copilot import config  # noqa: E402
from copilot.voice import SpekoSTT, SpekoTTS  # noqa: E402

OUT = config.ROOT / "reports" / "voice-test"
PHRASES = ["हाथ नहीं दिख रहे। सिर थोड़ा नीचे करो।", "ये कौन सा मसाला है?", "कलाई वाला कैमरा ढका है। खोल दो।"]
STT_MODELS = [("soniox", "stt-rt-v6"), ("azure", "MAI-Transcribe-2-Streaming"), ("elevenlabs", "scribe_v3_live")]


def write_wav(path, pcm, rate):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)


def to16k(pcm24: bytes) -> bytes:
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "-",
                        "-f", "s16le", "-ar", "16000", "-ac", "1", "-"], input=pcm24, capture_output=True)
    return p.stdout


def add_noise(pcm16: bytes, level: float) -> bytes:
    x = np.frombuffer(pcm16, np.int16).astype(np.float32)
    rng = np.random.default_rng(0)
    # babble-like noise: band-limited random + low hum, scaled relative to speech RMS
    n = rng.normal(0, 1, len(x)).astype(np.float32)
    n = np.convolve(n, np.ones(8) / 8, mode="same") + 0.5 * np.sin(np.arange(len(x)) * 2 * np.pi * 100 / 16000)
    rms = np.sqrt((x ** 2).mean()) + 1e-6
    y = x + n / (np.sqrt((n ** 2).mean()) + 1e-6) * rms * level * 2
    return np.clip(y, -32768, 32767).astype(np.int16).tobytes()


async def tts_test():
    first = {}

    async def on_audio(_):
        first.setdefault("t", time.time())

    tts = SpekoTTS(on_audio)
    clips = []
    for txt in PHRASES:
        t0 = time.time()
        first.clear()
        tts.active = True
        tts.collect = None
        buf = bytearray()

        async def grab(chunk, buf=buf):
            first.setdefault("t", time.time())
            buf.extend(chunk)
        tts.on_audio = grab
        await tts.speak(txt)
        ttfa = (first.get("t", time.time()) - t0) * 1000
        print(f"TTS  {len(buf) / 2 / config.TTS_RATE:4.1f}s audio  first audio {ttfa:5.0f} ms  {txt}"
              + (f"   ERROR {tts.last_error}" if not buf else ""))
        clips.append(bytes(buf))
    return clips, tts


async def stt_test(pcm16: bytes, provider: str, model: str):
    partials, finals = [], []
    t_first = {}

    async def on_partial(t):
        t_first.setdefault("p", time.time())
        partials.append(t)

    async def on_final(t):
        finals.append(t)

    config.STT_PROVIDER, config.STT_MODEL = provider, model
    stt = SpekoSTT(on_partial, on_final)
    t0 = time.time()
    for i in range(0, len(pcm16), 1280):            # 40 ms chunks, real time
        await stt.audio(pcm16[i:i + 1280])
        await asyncio.sleep(0.04)
    t_end = time.time()
    await stt.end_turn()
    t_final = time.time()
    if stt.ws:
        await stt.ws.close()
    first_partial = (t_first["p"] - t0) * 1000 if "p" in t_first else None
    return {"final": finals[0] if finals else "", "final_after_end_ms": (t_final - t_end) * 1000,
            "first_partial_ms": first_partial, "error": stt.last_error, "route": stt.route[:120]}


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noise", type=float, default=0.0)
    ap.add_argument("--wav")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.wav:
        p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", a.wav, "-f", "s16le", "-ar", "16000", "-ac", "1", "-"],
                           capture_output=True)
        tests = [("your file", p.stdout)]
    else:
        clips, tts = await tts_test()
        tests = []
        for i, (txt, c) in enumerate(zip(PHRASES, clips)):
            if c:
                write_wav(OUT / f"tts_{i}.wav", c, config.TTS_RATE)
                pcm = to16k(c)
                if a.noise:
                    pcm = add_noise(pcm, a.noise)
                    write_wav(OUT / f"tts_{i}_noisy.wav", pcm, 16000)
                # half a second of silence either side, like a real turn
                tests.append((txt, b"\x00\x00" * 8000 + pcm + b"\x00\x00" * 8000))
    for provider, model in STT_MODELS:
        print(f"\nSTT {provider}:{model}" + (f"  (noise {a.noise})" if a.noise else ""))
        for ref, pcm in tests:
            r = await stt_test(pcm, provider, model)
            fp = f"{r['first_partial_ms']:.0f}" if r["first_partial_ms"] else "–"
            print(f"  first partial {fp:>5} ms  final {r['final_after_end_ms']:5.0f} ms after speech end")
            print(f"    said : {ref}\n    heard: {r['final']}" + (f"\n    ERROR {r['error']}" if r["error"] else ""))
    print(f"\nAudio saved in {OUT}")


asyncio.run(main())
