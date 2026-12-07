"""Layer 1: fast per-frame checks (OpenCV + MediaPipe Hands) and the rolling monitor.

Each camera gets its own analyser thread that always works on the newest frame
(older ones are skipped, never queued), so analysis can never fall behind live.
"""
import math
import threading
import time
from collections import deque

import cv2
import numpy as np

from . import config

try:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision as mpv
except Exception:  # pragma: no cover
    mp = None


def _hand_landmarker():
    model = config.MODELS_DIR / "hand_landmarker.task"
    if mp is None or not model.exists():
        return None
    opts = mpv.HandLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(model)),
                                     running_mode=mpv.RunningMode.VIDEO, num_hands=2,
                                     min_hand_detection_confidence=0.4, min_hand_presence_confidence=0.4)
    return mpv.HandLandmarker.create_from_options(opts)


def frame_metrics(bgr: np.ndarray, prev_grey: np.ndarray | None):
    small = cv2.resize(bgr, (320, 240), interpolation=cv2.INTER_AREA)
    grey = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    mean, std = float(grey.mean()), float(grey.std())
    sharp = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    motion = float(cv2.absdiff(grey, prev_grey).mean()) if prev_grey is not None else 0.0
    m = {
        "mean": round(mean, 1), "std": round(std, 1), "sharp": round(sharp, 1), "motion": round(motion, 2),
        "dark": mean < config.DARK_MEAN, "bright": mean > config.BRIGHT_MEAN,
        "blocked": std < config.BLOCKED_STD,
    }
    m["blurry"] = (sharp < config.BLUR_LAPLACIAN) and not m["blocked"]
    return m, small, grey


class StreamAnalyzer:
    def __init__(self, role: str, on_result):
        self.role = role
        self.on_result = on_result
        self._slot = None
        self._cv = threading.Condition()
        self.hands = _hand_landmarker()
        self._prev = None
        self._last_ts = 0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def submit(self, jpeg: bytes, hub_ms: float):
        with self._cv:
            self._slot = (jpeg, hub_ms)
            self._cv.notify()

    def _run(self):
        while True:
            with self._cv:
                while self._slot is None:
                    self._cv.wait()
                jpeg, hub_ms = self._slot
                self._slot = None
            bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            if bgr is None:
                continue
            m, small, grey = frame_metrics(bgr, self._prev)
            self._prev = grey
            m["hands"] = self._detect_hands(small, hub_ms) if not m["blocked"] else []
            m["t_ms"] = hub_ms
            m["role"] = self.role
            self.on_result(self.role, m, bgr)

    def _detect_hands(self, small_bgr, hub_ms):
        if self.hands is None:
            return []
        ts = int(hub_ms)
        if ts <= self._last_ts:
            ts = self._last_ts + 1
        self._last_ts = ts
        rgb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2RGB)
        res = self.hands.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)
        out = []
        for lms, hd in zip(res.hand_landmarks, res.handedness):
            xs = [p.x for p in lms]
            ys = [p.y for p in lms]
            label = hd[0].category_name
            # MediaPipe assumes a mirrored selfie image; phone rear cameras are not mirrored.
            label = {"Left": "Right", "Right": "Left"}.get(label, label)
            out.append({"label": label, "score": round(hd[0].score, 2),
                        "wx": round(lms[0].x, 3), "wy": round(lms[0].y, 3),
                        "cx": round(sum(xs) / len(xs), 3), "cy": round(sum(ys) / len(ys), 3),
                        "size": round(max(max(xs) - min(xs), max(ys) - min(ys)), 3)})
        return out


class Monitor:
    """Rolling view of the last two minutes of metrics; answers 'is X a problem now?' and 'was request Y done?'."""

    HISTORY_S = 120

    def __init__(self):
        self.hist: dict[str, deque] = {}
        self.lock = threading.Lock()
        self.issue_since: dict[str, float] = {}
        self.usable_s = {"head": 0.0, "wrist": 0.0, "both": 0.0}
        self.total_s = 0.0
        self._sec_bucket: dict[str, list] = {}
        self._last_sec = None

    # ---------- intake ----------
    def add(self, role: str, m: dict):
        with self.lock:
            dq = self.hist.setdefault(role, deque())
            dq.append(m)
            cutoff = m["t_ms"] - self.HISTORY_S * 1000
            while dq and dq[0]["t_ms"] < cutoff:
                dq.popleft()

    def window(self, role: str, seconds: float, now_ms: float | None = None):
        now_ms = now_ms or time.time() * 1000
        with self.lock:
            return [m for m in self.hist.get(role, ()) if m["t_ms"] >= now_ms - seconds * 1000]

    def fps(self, role: str, seconds: float = 3) -> float:
        return len(self.window(role, seconds)) / seconds

    def frac(self, role: str, fn, seconds: float) -> float | None:
        w = self.window(role, seconds)
        return (sum(1 for m in w if fn(m)) / len(w)) if w else None

    # ---------- definitions ----------
    @staticmethod
    def usable(role: str, m: dict) -> bool:
        ok = not (m["dark"] or m["bright"] or m["blocked"] or m["blurry"])
        if role == "head":
            ok = ok and len(m["hands"]) > 0 and m["motion"] < config.SHAKE_MOTION
        return ok

    def hand_speed(self, seconds: float = 1.0) -> float:
        """Fastest wrist movement in the head view, in frame-widths per second."""
        w = [m for m in self.window("head", seconds) if m["hands"]]
        best = 0.0
        for a, b in zip(w, w[1:]):
            dt = (b["t_ms"] - a["t_ms"]) / 1000
            if dt <= 0:
                continue
            for ha in a["hands"]:
                for hb in b["hands"]:
                    if ha["label"] == hb["label"]:
                        best = max(best, math.hypot(hb["wx"] - ha["wx"], hb["wy"] - ha["wy"]) / dt)
        return best

    def hands_idle(self, seconds: float = 2.0) -> bool:
        """Hands calm (a natural pause) – a good moment to ask a question.
        Uses the median hand speed, so detector jitter or one quick twitch doesn't block it."""
        w = [m for m in self.window("head", seconds) if m["hands"]]
        speeds = []
        for a, b in zip(w, w[1:]):
            dt = (b["t_ms"] - a["t_ms"]) / 1000
            if dt <= 0:
                continue
            for ha in a["hands"]:
                for hb in b["hands"]:
                    if ha["label"] == hb["label"]:
                        speeds.append(math.hypot(hb["wx"] - ha["wx"], hb["wy"] - ha["wy"]) / dt)
        if not speeds:
            return True  # no hands moving in view
        speeds.sort()
        return speeds[len(speeds) // 2] < config.IDLE_HAND_SPEED

    # ---------- current problems ----------
    def raw_issues(self) -> dict[str, dict]:
        out = {}
        with self.lock:
            roles = [r for r in ("head", "wrist") if r in self.hist]  # only cameras used in this session
        for role in roles:
            if self.fps(role) < 3:
                out[f"{role}_stream_lost"] = {"role": role, "urgent": True}
                continue
            w = self.window(role, 2)
            if not w:
                continue
            f = lambda k: sum(1 for m in w if m[k]) / len(w)
            if f("blocked") > 0.7:
                out[f"{role}_blocked"] = {"role": role, "urgent": True}
            elif f("dark") > 0.7:
                out[f"{role}_dark"] = {"role": role, "urgent": True}
            elif f("bright") > 0.7:
                out[f"{role}_bright"] = {"role": role, "urgent": False}
            elif role == "head" and f("blurry") > 0.7:
                out[f"{role}_blurry"] = {"role": role, "urgent": False}
            elif role != "head":
                # a camera on a moving arm blurs whenever the arm moves – that is normal.
                # Only a blur that stays for 6 s (smudged lens, bad focus) is worth saying.
                w6 = self.window(role, 6)
                if len(w6) > 20 and sum(1 for m in w6 if m["blurry"]) / len(w6) > 0.85:
                    out[f"{role}_blurry"] = {"role": role, "urgent": False}
            if role == "head":
                hands = sum(1 for m in w if m["hands"]) / len(w)
                if hands < 0.2 and not f("blocked") > 0.7:
                    out["head_no_hands"] = {"role": role, "urgent": True}
                elif hands > 0.5:
                    ys = [h["cy"] for m in w for h in m["hands"]]
                    if ys and sum(ys) / len(ys) > 0.85:
                        out["head_hands_low"] = {"role": role, "urgent": False}
                if sum(m["motion"] for m in w) / len(w) > config.SHAKE_MOTION:
                    out["head_shaky"] = {"role": role, "urgent": False}
        if self.hand_speed(1.5) > config.FAST_HAND_SPEED:
            out["too_fast"] = {"role": "head", "urgent": False}
        return out

    def issues(self) -> dict[str, dict]:
        """Problems that have lasted at least ISSUE_PERSIST_S (ignores one-second glitches)."""
        now = time.time()
        raw = self.raw_issues()
        for k in list(self.issue_since):
            if k not in raw:
                del self.issue_since[k]
        out = {}
        for k, v in raw.items():
            since = self.issue_since.setdefault(k, now)
            if now - since >= config.ISSUE_PERSIST_S:
                out[k] = {**v, "since": since, "duration": now - since}
        return out

    # ---------- follow-through ----------
    def check(self, verify: str, since_ms: float) -> bool:
        """True when the condition named by `verify` has held for VERIFY_HOLD_S after the request."""
        hold = config.VERIFY_HOLD_S
        kind, _, arg = verify.partition(":")
        if kind == "stream_ok":
            return self.fps(arg, hold) >= 5
        w_role = arg if arg in ("head", "wrist") else "head"
        w = [m for m in self.window(w_role, hold) if m["t_ms"] >= since_ms]
        if len(w) < 3 or (w[-1]["t_ms"] - w[0]["t_ms"]) < hold * 800:
            return False
        frac = lambda fn: sum(1 for m in w if fn(m)) / len(w)
        if kind == "hands_visible":
            return frac(lambda m: m["hands"]) >= 0.7
        if kind == "hands_center":
            return frac(lambda m: any(0.15 < h["cy"] < 0.8 for h in m["hands"])) >= 0.7
        if kind == "clear":
            return frac(lambda m: not m["blocked"]) >= 0.9
        if kind == "light_ok":
            return frac(lambda m: not m["dark"] and not m["bright"]) >= 0.8
        if kind == "sharp":
            return frac(lambda m: not m["blurry"]) >= 0.7
        if kind == "steady":
            return sum(m["motion"] for m in w) / len(w) < config.SHAKE_MOTION * 0.8
        if kind == "slow":
            return self.hand_speed(hold) < config.FAST_HAND_SPEED * 0.7
        if kind == "hand":  # hand:Left / hand:Right – that hand is in use
            return frac(lambda m: any(h["label"] == arg for h in m["hands"])) >= 0.6
        if kind == "move":  # move:left|right|up|down – a wrist travelled that way since the request
            return self._moved(arg, since_ms)
        return False

    def _moved(self, direction: str, since_ms: float, dist: float = 0.15) -> bool:
        w = [m for m in self.window("head", 10) if m["t_ms"] >= since_ms and m["hands"]]
        tracks: dict[str, list] = {}
        for m in w:
            for h in m["hands"]:
                tracks.setdefault(h["label"], []).append((h["wx"], h["wy"]))
        for pts in tracks.values():
            if len(pts) < 3:
                continue
            x0, y0 = pts[0]
            for x, y in pts[1:]:
                dx, dy = x - x0, y - y0
                if ((direction == "left" and dx < -dist) or (direction == "right" and dx > dist)
                        or (direction == "up" and dy < -dist) or (direction == "down" and dy > dist)):
                    return True
        return False

    # ---------- per-second summary (quality.csv + session totals) ----------
    def second_rows(self, t_session: float) -> list[dict]:
        rows = []
        usable_now = {}
        for role in ("head", "wrist"):
            w = self.window(role, 1)
            u = (sum(1 for m in w if self.usable(role, m)) / len(w)) if w else 0.0
            usable_now[role] = u
            n = max(len(w), 1)
            rows.append({
                "t": round(t_session, 1), "role": role, "fps": len(w),
                "brightness": round(sum(m["mean"] for m in w) / n, 1),
                "sharpness": round(sum(m["sharp"] for m in w) / n, 1),
                "motion": round(sum(m["motion"] for m in w) / n, 2),
                "blocked": round(sum(m["blocked"] for m in w) / n, 2),
                "hands": round(sum(1 for m in w if m["hands"]) / n, 2),
                "usable": round(u, 2),
            })
        self.total_s += 1
        self.usable_s["head"] += usable_now["head"]
        self.usable_s["wrist"] += usable_now["wrist"]
        self.usable_s["both"] += min(usable_now["head"], usable_now["wrist"])
        return rows

    def summary(self) -> dict:
        t = max(self.total_s, 1)
        return {k: round(100 * v / t, 1) for k, v in self.usable_s.items()} | {"seconds": self.total_s}
