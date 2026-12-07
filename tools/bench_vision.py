"""Compare OpenAI models for the vision layer: does it take images, how fast, how much it costs.

Usage:
  python3 tools/bench_vision.py --list                 # list models your key can use
  python3 tools/bench_vision.py head.jpg wrist.jpg     # test candidate models on two frames
  python3 tools/bench_vision.py --models gpt-6.2-sol a.jpg b.jpg

Reads OPENAI_API_KEY from .env. No extra packages needed.
"""
import argparse, base64, json, os, re, statistics, sys, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# USD per 1M tokens (input, output), Standard tier, from developers.openai.com/api/docs/pricing (7 Dec 2026).
PRICES = {
    "gpt-6-luna": (0.10, 0.50),      # cheapest current model with image input
    "gpt-5.6-luna": (0.20, 1.20),
    "gpt-5.4-mini": (0.75, 4.50),
    "gpt-6.2-sol": (2.00, 10.00),
    "gpt-6.1-sol": (2.00, 10.00),
}
# Shut down on Dec 11 2026 (our deadline) - never use: gpt-5-nano, gpt-5-mini, gpt-5.
DEFAULT_MODELS = ["gpt-6-luna", "gpt-5.6-luna", "gpt-5.4-mini"]

PROMPT = (
    "You check first-person video recorded to teach robots. Image 1 = head camera, image 2 = wrist camera. "
    "Reply ONLY with JSON: {\"task_step\": str, \"objects_in_hand\": [str], "
    "\"hands_visible_head\": bool, \"grip_visible_wrist\": bool, "
    "\"problem\": null | \"hands_out_of_view\" | \"camera_blocked\" | \"too_dark\" | \"blurry\" | \"other\", "
    "\"ask_wearer\": null | str}  (ask_wearer: one short question about what the camera cannot see)"
)


def load_key():
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("OPENAI_API_KEY="):
            k = line.split("=", 1)[1].strip()
            if k:
                return k
    sys.exit("OPENAI_API_KEY is empty in .env")


def call(path, key, body=None, timeout=60):
    req = urllib.request.Request(
        "https://api.openai.com/v1/" + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST" if body else "GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def img_part(p):
    b64 = base64.b64encode(Path(p).read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "low"}}


def default_candidates(ids):
    # cheap-looking chat models first; skip audio/realtime/embedding/image-gen/tts/search
    skip = re.compile(r"audio|realtime|embed|tts|whisper|transcribe|dall|image|moderation|search|codex|instruct|davinci|babbage")
    cands = [m for m in ids if m.startswith(("gpt-", "o")) and not skip.search(m) and not re.search(r"\d{4}-\d{2}-\d{2}", m)]
    rank = lambda m: (0 if "nano" in m else 1 if "mini" in m or "luna" in m else 2 if "sol" in m else 3, m)
    return sorted(cands, key=rank)


def run(model, key, images, reps):
    content = [{"type": "text", "text": PROMPT}] + [img_part(p) for p in images]
    body = {"model": model, "messages": [{"role": "user", "content": content}], "max_completion_tokens": 300}
    lat, usage, out = [], None, ""
    for _ in range(reps):
        t = time.time()
        try:
            r = call("chat/completions", key, body)
        except urllib.error.HTTPError as e:
            return {"model": model, "error": f"{e.code}: {e.read().decode()[:160]}"}
        lat.append(time.time() - t)
        usage, out = r["usage"], r["choices"][0]["message"]["content"]
    pin, pout = PRICES.get(model, (None, None))
    cost = (usage["prompt_tokens"] * pin + usage["completion_tokens"] * pout) / 1e6 if pin else None
    return {"model": model, "lat_p50": statistics.median(lat), "lat_max": max(lat),
            "in": usage["prompt_tokens"], "out": usage["completion_tokens"], "cost": cost, "answer": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    key = load_key()
    ids = sorted(m["id"] for m in call("models", key)["data"])
    if a.list or not a.images:
        print("\n".join(default_candidates(ids)))
        return
    models = a.models or [m for m in DEFAULT_MODELS if m in ids]
    print(f"{'model':28} {'p50 s':>6} {'max s':>6} {'in tok':>7} {'out tok':>7} {'$/call':>9} {'$/15min@5s':>10}")
    for m in models:
        r = run(m, key, a.images, a.reps)
        if "error" in r:
            print(f"{m:28} ERROR {r['error']}")
            continue
        c = f"{r['cost']:.5f}" if r["cost"] is not None else "?"
        s = f"{r['cost']*180:.3f}" if r["cost"] is not None else "?"
        print(f"{m:28} {r['lat_p50']:6.2f} {r['lat_max']:6.2f} {r['in']:7} {r['out']:7} {c:>9} {s:>10}")
        print("   ->", r["answer"].replace("\n", " ")[:220])


if __name__ == "__main__":
    main()
