"""Rebuild the dataset, train a new topic classifier, and keep it only if it beats the current one.

    python -m tools.retrain            # train, compare, replace if better
    python -m tools.retrain --force    # replace even if not better
    python -m tools.retrain --zip      # also refresh models/intent-classifier.zip for sharing

Both models are scored on the same questions: the held-out phrases in dataset/out/router_eval.jsonl
and the reworded questions in tests/paraphrases.py. The split is rebuilt each time, so the current
model may have trained on a few of today's held-out phrases; that only makes replacing it harder.
The replaced model is kept in models/intent-classifier.prev/. Restart the bot's server afterwards.
Uses the same settings as notebooks/train_classifier.ipynb (step 3).
"""

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dataset" / "out"
MODELS = ROOT / "models"
CURRENT = MODELS / "intent-classifier"
NEW = MODELS / "intent-classifier.new"
PREVIOUS = MODELS / "intent-classifier.prev"
BASE_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SEED = 42
CONFIDENT = 0.5


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def label_of(row):
    if row["intent"]:
        return row["intent"]
    return "__clarify__" if row.get("no_match") == "ambiguous" else "__none__"


def test_sets():
    sys.path.insert(0, str(ROOT / "tests"))
    from paraphrases import PARAPHRASES, UNRELATED
    held_out = [(r["text"], label_of(r)) for r in read_jsonl(OUT / "router_eval.jsonl")]
    reworded = [*PARAPHRASES, *((t, "__none__") for t in UNRELATED)]
    return {"held-out": held_out, "reworded": reworded}


def score(model, labels, cases):
    """Questions sent straight to the right place (same rule as the bot's classifier routing)."""
    probs = model.predict_proba([t for t, _ in cases], as_numpy=True)
    right = 0
    for (_, want), p in zip(cases, probs, strict=True):
        best = int(p.argmax())
        got, conf = labels[best], float(p[best])
        right += got == want and (conf >= CONFIDENT or got.startswith("__"))
    return right


def train(train_rows):
    from datasets import Dataset
    from setfit import SetFitModel, Trainer, TrainingArguments
    from transformers import set_seed

    set_seed(SEED)
    labels = sorted({r["label"] for r in train_rows})
    ids = {label: i for i, label in enumerate(labels)}
    ds = Dataset.from_list([{"text": r["text"], "label": ids[r["label"]]} for r in train_rows])
    model = SetFitModel.from_pretrained(BASE_MODEL, labels=labels)
    with tempfile.TemporaryDirectory() as scratch:  # SetFit wants an output folder even when saving nothing
        args = TrainingArguments(batch_size=32, num_epochs=1, seed=SEED, report_to="none", output_dir=scratch,
                                 logging_strategy="no", show_progress_bar=False, save_strategy="no")
        with contextlib.redirect_stdout(io.StringIO()):  # SetFit prints training stats; keep the summary clean
            Trainer(model=model, args=args, train_dataset=ds).train()
    return model, labels


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="replace the current model even if not better")
    ap.add_argument("--zip", action="store_true", help="refresh models/intent-classifier.zip")
    args = ap.parse_args()
    warnings.filterwarnings("ignore")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

    subprocess.run([sys.executable, str(ROOT / "dataset" / "build_dataset.py")], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    train_rows = [{"text": r["text"], "label": label_of(r)} for r in read_jsonl(OUT / "router_train.jsonl")]
    old_info = json.loads((CURRENT / "training_info.json").read_text(encoding="utf-8")) if CURRENT.exists() else None
    added = len(train_rows) - old_info["train_examples"] if old_info else len(train_rows)
    print(f"Rebuilt data: {len(train_rows)} training phrases ({added:+d} since the current model)")

    print("Training classifier...", end=" ", flush=True)
    start = time.time()
    model, labels = train(train_rows)
    print(f"done in {time.time() - start:.0f}s\n")

    from setfit import SetFitModel
    sets = test_sets()
    new_scores = {name: score(model, labels, cases) for name, cases in sets.items()}
    old_scores = None
    if old_info:
        old = SetFitModel.from_pretrained(str(CURRENT))
        old_scores = {name: score(old, old_info["labels"], cases) for name, cases in sets.items()}

    print(f"{'':12} {'current model':>14} {'new model':>10}")
    for name, cases in sets.items():
        n = len(cases)
        old_txt = f"{old_scores[name] / n:.0%}" if old_scores else "—"
        arrow = "" if not old_scores else " ▲" if new_scores[name] > old_scores[name] else (
            " ▼" if new_scores[name] < old_scores[name] else " =")
        print(f"{name:12} {old_txt:>14} {new_scores[name] / n:>9.0%}{arrow}")
    print()

    better = old_scores is None or sum(new_scores.values()) > sum(old_scores.values())
    if not (better or args.force):
        print("New model is not better → keeping the current one.")
        return

    if NEW.exists():
        shutil.rmtree(NEW)
    model.save_pretrained(str(NEW))
    info = {
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "base_model": BASE_MODEL,
        "labels": labels,
        "train_examples": len(train_rows),
        "confident_at": CONFIDENT,
        "trained_by": "tools/retrain.py",
        "results": {name: {"n": len(cases), "classifier": [new_scores[name]]} for name, cases in sets.items()},
    }
    (NEW / "training_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    try:
        if CURRENT.exists():
            if PREVIOUS.exists():
                shutil.rmtree(PREVIOUS)
            CURRENT.rename(PREVIOUS)
        NEW.rename(CURRENT)
    except OSError as e:
        # On Windows a running bot server (ROUTING=classifier or both) keeps the model files open.
        print(f"Couldn't swap the model folders ({e.strerror}). Stop the bot's server, then move "
              "models/intent-classifier.new/ to models/intent-classifier/ (or run this again).")
        return
    reason = "forced" if not better else "better"
    print(f"New model is {reason} → saved to models/intent-classifier/ (previous one in intent-classifier.prev/)")
    if args.zip:
        archive = shutil.make_archive(str(MODELS / "intent-classifier"), "zip", MODELS, "intent-classifier")
        print(f"Zip refreshed: {Path(archive).relative_to(ROOT)}")
    print("Restart the bot's server to use it.")


if __name__ == "__main__":
    main()
