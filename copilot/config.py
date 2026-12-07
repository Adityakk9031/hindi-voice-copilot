"""All tunable settings in one place. Values can be overridden in .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _f(name, default):
    return float(os.getenv(name, default))


OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
SPEKO_API_KEY = os.getenv("SPEKO_API_KEY", "").strip()

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8443"))
SESSIONS_DIR = ROOT / "sessions"
MODELS_DIR = ROOT / "models"
CACHE_DIR = ROOT / ".cache"
CERT_DIR = ROOT / ".certs"

# --- Capture (phones) ---
CAPTURE_W = int(os.getenv("CAPTURE_W", "640"))
CAPTURE_H = int(os.getenv("CAPTURE_H", "480"))
CAPTURE_FPS = int(os.getenv("CAPTURE_FPS", "15"))
JPEG_QUALITY = _f("JPEG_QUALITY", 0.75)

# --- Vision model (OpenAI) ---
VISION_MODEL = os.getenv("VISION_MODEL", "gpt-6-luna")
TEXT_MODEL = os.getenv("TEXT_MODEL", "gpt-6-luna")
VISION_INTERVAL_S = _f("VISION_INTERVAL_S", 6)       # how often the scene model looks
VISION_EFFORT = os.getenv("VISION_EFFORT", "low")       # none | low | medium – reasoning before answering
VISION_IMAGE_W = int(os.getenv("VISION_IMAGE_W", "512"))
OPENAI_BASE = os.getenv("OPENAI_BASE", "https://api.openai.com/v1")

# --- Speko (Hindi voice) ---
SPEKO_ROUTER = os.getenv("SPEKO_ROUTER", "wss://router.speko.dev")
STT_LANGUAGE = os.getenv("STT_LANGUAGE", "hi")
TTS_LANGUAGE = os.getenv("TTS_LANGUAGE", "hi")
STT_PROVIDER = os.getenv("STT_PROVIDER", "soniox")   # best Hindi in our noise test (7 Dec); empty = auto
STT_MODEL = os.getenv("STT_MODEL", "stt-rt-v6")
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "cartesia")
TTS_MODEL = os.getenv("TTS_MODEL", "sonic-3.5")
TTS_VOICE = os.getenv("TTS_VOICE", "6b02ffe5-e3cb-48c0-a023-c72f85953375")  # Cartesia "Sneha"
TTS_RATE = 24000
MIC_RATE = 16000

# --- Voice activity / barge-in ---
VAD_AGGRESSIVENESS = int(os.getenv("VAD_AGGRESSIVENESS", "3"))   # 0-3, 3 = strictest (noisy room)
SPEECH_START_MS = int(os.getenv("SPEECH_START_MS", "200"))      # voiced audio needed to count as speech
SPEECH_END_MS = int(os.getenv("SPEECH_END_MS", "700"))          # silence that ends a turn
BARGE_IN_MS = int(os.getenv("BARGE_IN_MS", "250"))              # voiced audio that interrupts the assistant

# --- Quality thresholds (per frame, on 320x240 grey) ---
DARK_MEAN = _f("DARK_MEAN", 45)
BRIGHT_MEAN = _f("BRIGHT_MEAN", 225)
BLOCKED_STD = _f("BLOCKED_STD", 14)
BLUR_LAPLACIAN = _f("BLUR_LAPLACIAN", 60)
SHAKE_MOTION = _f("SHAKE_MOTION", 28)        # mean abs frame difference, head cam
FAST_HAND_SPEED = _f("FAST_HAND_SPEED", 1.6)  # normalised frame widths per second
QUESTION_GAP_S = _f("QUESTION_GAP_S", 25)  # min seconds between assistant-initiated prompts before a question
IDLE_HAND_SPEED = _f("IDLE_HAND_SPEED", 0.45)  # median hand speed below this = calm enough to ask a question

# --- Dialogue pacing ("stay out of the way") ---
ISSUE_PERSIST_S = _f("ISSUE_PERSIST_S", 3.0)       # a problem must last this long before we speak
URGENT_GAP_S = _f("URGENT_GAP_S", 12)              # min gap between urgent corrections
NORMAL_GAP_S = _f("NORMAL_GAP_S", 40)              # min gap between non-urgent prompts / questions
REQUEST_TIMEOUT_S = _f("REQUEST_TIMEOUT_S", 20)    # time allowed to carry out a correction
QUESTION_TIMEOUT_S = _f("QUESTION_TIMEOUT_S", 25)  # time allowed to answer a question
VERIFY_HOLD_S = _f("VERIFY_HOLD_S", 2.0)           # condition must hold this long to count as done
SNOOZE_S = _f("SNOOZE_S", 120)
