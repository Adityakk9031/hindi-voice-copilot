"""Check the OpenAI layer: scene JSON from two frames, and understanding Hindi replies.

  uv run python tools/test_brain.py                          # synthetic frames
  uv run python tools/test_brain.py samples/head.jpg samples/wrist.jpg
"""
import asyncio, json, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from copilot.brain import Brain  # noqa: E402


def synth(dark=False):
    f = np.full((480, 640, 3), (60, 90, 120), np.uint8)
    cv2.rectangle(f, (0, 300), (640, 480), (40, 70, 110), -1)
    cv2.rectangle(f, (380, 220), (450, 320), (230, 230, 230), -1)
    cv2.ellipse(f, (260, 330), (70, 45), 20, 0, 360, (120, 160, 215), -1)
    if dark:
        f = (f * 0.15).astype(np.uint8)
    return cv2.imencode(".jpg", f)[1].tobytes()


async def main():
    b = Brain()
    if len(sys.argv) == 3:
        pairs = [("your photos", Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes())]
    else:
        pairs = [("synthetic", synth(), synth()), ("synthetic, wrist dark", synth(), synth(dark=True))]
    ctx = {"session_minute": 1, "already_said": [], "done": [], "asked_about": [], "pending_verify": {}}
    for name, h, w in pairs:
        for _ in range(2):
            res, dt = await b.look(h, w, ctx)
            print(f"VISION [{name}] {dt:.2f}s ->", json.dumps(res, ensure_ascii=False)[:500], b.last_error[:150])
    q = {"assistant_last_said": "Which spice is this?", "open_request": {"kind": "question", "asked": "Which spice is this?"}}
    for said in ["ये जीरा है, तड़का लगाने के लिए", "अभी नहीं, बाद में बात करना", "हाँ कर दिया", "क्या बोला?"]:
        res, dt = await b.understand(said, q)
        print(f"UNDERSTAND {dt:.2f}s '{said}' ->", json.dumps(res, ensure_ascii=False)[:300])
    print("usage", b.usage, "cost $%.5f" % b.cost_usd())

asyncio.run(main())
