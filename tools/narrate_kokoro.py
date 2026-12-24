"""Turn a JSON list of {"text", "out"} into WAV files with the Kokoro voice (free, open weights, runs on this Mac with MLX).

    python tools/narrate_kokoro.py jobs.json --voice af_heart

Run it with a Python that has mlx-audio, misaki[en] and a torch that spacy can import (torch 2.8 works; 2.16 does not). The model is read
from the local Hugging Face cache only, so nothing is sent anywhere."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from mlx_audio.tts.utils import load_model  # noqa: E402

RATE = 24000


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs", type=Path)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=0.95)
    a = ap.parse_args()
    model = load_model("mlx-community/Kokoro-82M-bf16")
    for job in json.loads(a.jobs.read_text()):
        out = Path(job["out"])
        if out.exists():
            continue
        parts = [np.array(r.audio, dtype=np.float32).reshape(-1) for r in model.generate(text=job["text"], voice=a.voice, speed=a.speed, lang_code="a")]
        sf.write(out, np.concatenate(parts), RATE)


if __name__ == "__main__":
    main()
