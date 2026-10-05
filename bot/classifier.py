"""Optional trained topic classifier (made by notebooks/train_classifier.ipynb).

Used only when ROUTING is "classifier" or "both" (see bot/server.py). PyTorch and SetFit are
imported only then, so the default bot doesn't need them installed.
"""

import json
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "intent-classifier"


class Classifier:
    def __init__(self, model, labels, confident_at):
        self.model = model
        self.labels = labels
        self.confident_at = confident_at

    def probabilities(self, text):
        """{label: probability} for one question. Labels are the topic ids plus __clarify__ and __none__."""
        p = self.model.predict_proba([text], as_numpy=True)[0]
        return {label: float(v) for label, v in zip(self.labels, p, strict=True)}

    def decide(self, text):
        """Same contract as Matcher.decide: (kind, intent, suggestions, confidence)."""
        probs = self.probabilities(text)
        ranked = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)
        label, conf = ranked[0]
        if label == "__none__":
            return "fallback", None, [], conf
        if label == "__clarify__":
            return "clarify", None, [], conf
        if conf >= self.confident_at:
            return "answer", label, [], conf
        topics = [i for i, _ in ranked if not i.startswith("__")][:3]
        return "suggest", None, topics, conf


def load_classifier(model_dir=MODEL_DIR):
    """Returns a Classifier, or None (with the reason printed) if it can't be used."""
    if not (model_dir / "model.safetensors").exists():
        print(f"[classifier] no trained model in {model_dir}: unzip models/intent-classifier.zip "
              "or run notebooks/train_classifier.ipynb")
        return None
    try:
        import torch
        from setfit import SetFitModel
    except ImportError as e:
        print(f"[classifier] PyTorch/SetFit not installed ({e}); see notebooks/use_classifier.ipynb")
        return None
    info = json.loads((model_dir / "training_info.json").read_text(encoding="utf-8"))
    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    model = SetFitModel.from_pretrained(str(model_dir), device=device)
    print(f"[classifier] loaded on {device}, trained {info['trained_at']}")
    return Classifier(model, info["labels"], info.get("confident_at", 0.5))
