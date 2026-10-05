"""Meaning-based matching with a small multilingual model that runs locally (no API key, no cost).

The model turns a sentence into a list of numbers so that sentences with the same meaning end
up close together, in English or Chinese: "ok how much i have" lands next to "how much money
do i have left" and "我还剩多少钱". It is downloaded once (~220 MB) into .models/.
"""

import os
from pathlib import Path

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CACHE = Path(__file__).resolve().parents[1] / ".models"


def load_embedder():
    """Returns embed(texts) -> unit-length vectors, or None if the model can't be loaded
    (the matcher then falls back to keywords only)."""
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    try:
        import numpy as np
        from fastembed import TextEmbedding
        model = TextEmbedding(MODEL, cache_dir=str(CACHE))
    except Exception as e:  # missing package, no network on first run, …
        print(f"[semantic] model not loaded, using keywords only: {e}")
        return None

    def embed(texts):
        vectors = np.array(list(model.embed(list(texts))), dtype=np.float32)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    return embed
