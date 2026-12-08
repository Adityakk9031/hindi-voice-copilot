"""Run the hub:  uv run python -m copilot"""
import logging
import os
import shutil
import subprocess

import uvicorn

from . import config
from .certs import ensure_cert


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    cert, key, ip = ensure_cert()
    if shutil.which("caffeinate"):
        # keep the Mac (and the dashboard screen) awake while the hub runs: a sleeping Mac stops the recording
        subprocess.Popen(["caffeinate", "-dims", "-w", str(os.getpid())])
    print("\n" + "=" * 64)
    print(f"  Dashboard (this Mac):   https://localhost:{config.PORT}/")
    print(f"  Phones (same Wi-Fi):    https://{ip}:{config.PORT}/phone")
    print(f"  OpenAI vision: {'on, ' + config.VISION_MODEL if config.OPENAI_API_KEY else 'OFF (no OPENAI_API_KEY)'}")
    print(f"  Speko voice:   {'on' if config.SPEKO_API_KEY else 'OFF (no SPEKO_API_KEY)'}")
    print("  Mac kept awake while this runs (caffeinate). Keep the charger in.")
    print("=" * 64 + "\n")
    uvicorn.run("copilot.server:app", host=config.HOST, port=config.PORT, ssl_certfile=cert, ssl_keyfile=key,
                log_level="warning", ws_max_size=8 * 1024 * 1024)


if __name__ == "__main__":
    main()
