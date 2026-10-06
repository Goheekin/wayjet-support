"""Tone of a typed question: is the user frustrated?

Praise and complaints on their own ("thanks!", "this is useless") are comments, not questions; the
matcher recognises those from the examples in dataset/intents.py COMMENTS and the server replies to
the comment. This module covers the other case: a real question asked in frustration ("why was i
charged twice?? this is ridiculous"). It still gets its guide, with an apology above it.

Words, not the meaning model, decide it: the meaning of such a message is its topic, and a short
list of words that only frustration uses (NEGATIVE_WORDS) is predictable and easy to extend.
"""

from .matcher import normalize


class ToneCheck:
    def __init__(self, negative_words):
        words = [normalize(w) for w in negative_words]
        self.latin = {w for w in words if w.isascii()}
        self.cjk = [w for w in words if not w.isascii()]   # matched inside the text (no spaces)

    def frustrated(self, text):
        norm = normalize(text)
        return bool(self.latin & set(norm.split())) or any(w in norm for w in self.cjk)
