"""Match a typed question to a guide topic. No chatbot model and no API: every reply is a fixed guide.

Each topic has example phrases (its chip labels plus the typed phrasings in
dataset/intents.py) and keywords. A question gets two scores per topic, and the stronger counts:

Meaning: a small local model (bot/semantic.py) compares the question with every example by
meaning, so "ok how much i have" matches "how much money do i have left".

Keywords, which also cover the case where the model isn't available. Scored against every example by:
  - word overlap: how many of the question's words appear in the example, counting
    near-misses so typos like "ballance" still match. Words used by many topics
    ("api", "key", "charged") count for less than words only one topic uses ("video");
  - character trigrams: overall spelling similarity;
then a bonus for each of the topic's keywords found in the question.
Chinese has no spaces, so it is compared in two-character pieces instead of words.
"""

import math
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

CJK = "一-鿿"
CJK_CHARS = re.compile(rf"[{CJK}]")
STOPWORDS = {
    "a", "an", "the", "i", "im", "i'm", "me", "my", "you", "your", "we", "it", "its", "is", "are", "am", "was",
    "be", "do", "does", "did", "to", "of", "for", "on", "in", "at", "and", "or", "can", "could", "how", "what",
    "whats", "why", "y", "where", "when", "which", "this", "that", "with", "pls", "please", "plz", "s", "t",
    "will", "would", "should", "there", "get", "getting", "keep", "just", "so", "any", "some", "have", "has",
    "about", "need", "want", "help", "hi", "hello", "hey",
}
# Two-character Chinese pieces that carry no topic ("how", "what", "can I").
CJK_STOPWORDS = {"怎么", "么办", "什么", "么是", "为什", "如何", "可以", "一下", "我的", "你们", "是什", "了怎",
                 "吗"}

ANSWER_AT = 0.55    # confident enough to show the guide
SUGGEST_AT = 0.45   # unsure: offer the closest topics as chips
KEYWORD_BONUS = 0.35
MAX_KEYWORD_BONUS = 0.5
# Meaning similarity (only when the local model is loaded): cosine at or below SEM_FLOOR counts as
# unrelated, SEM_FULL or above as the same question.
SEM_FLOOR = 0.45
SEM_FULL = 0.75
AGREE_BONUS = 0.1
# "both" routing: how much the trained classifier's probability adds to each topic's score.
# 0.25 was the best of the weights tried on 2026-10-06 (see README, Training notebook).
CLASSIFIER_WEIGHT = 0.25


def normalize(text):
    """Lowercase, and punctuation to spaces. Letters of every alphabet are kept ("crédit", 잔액), so
    the meaning model still sees questions that aren't in English or Chinese."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"\W+", " ", text)
    return " ".join(text.split())


def features(text):
    """Content words, with two-character pieces for Chinese."""
    out = set()
    for run in re.findall(rf"[{CJK}]+|[^\W{CJK}]+", text):
        if not CJK_CHARS.match(run[0]):
            if run not in STOPWORDS:
                out.add(run)
        elif len(run) == 1:
            out.add(run)
        else:
            out.update(run[i:i + 2] for i in range(len(run) - 1))
    return out - CJK_STOPWORDS


def trigrams(text):
    padded = f"  {text} "
    return {padded[i:i + 3] for i in range(len(padded) - 2)}


def dice(a, b):
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def similar_word(word, words):
    if word in words:
        return True
    if len(word) < 4 or not word.isascii():
        return False
    return any(len(w) >= 4 and SequenceMatcher(None, word, w).ratio() >= 0.8 for w in words)


def word_overlap(query, example, weight):
    total = sum(weight(w) for w in query)
    if not total:
        return 0.0
    return sum(weight(w) for w in query if similar_word(w, example)) / total


@dataclass
class Example:
    words: set
    grams: set


@dataclass
class Match:
    intent: str | None
    score: float
    ranked: list  # [(intent, score)], best first


def combine(similarity, keywords, cosine):
    """similarity: word/spelling overlap with the best example. keywords: bonus for the topic's keywords
    found in the question. cosine: meaning similarity (roughly 0.1 unrelated → 0.9 same meaning).
    Takes the stronger of spelling and meaning, plus a little when both agree, then adds the keyword
    bonus on top so a clear keyword ("twice", "colleague") can outweigh a topic that merely sounds alike."""
    if cosine is None:
        return similarity + keywords
    meaning = max(0.0, (cosine - SEM_FLOOR) / (SEM_FULL - SEM_FLOOR))
    # No cap at 1.0, so an exact match still ranks above a merely close one.
    return max(similarity, meaning) + AGREE_BONUS * min(similarity, meaning) + keywords


# Comments rather than questions (dataset/intents.py COMMENTS): matched like topics, answered as comments.
COMMENT_TOPICS = {"__positive__": "positive", "__negative__": "negative"}
# A comment must beat the best real topic by this much, or the message is treated as a question. On a
# short word with no spelling clue ("残高", "help me") the two are a coin flip (leads of 0.1-0.15);
# real comments lead by 0.5 or more.
COMMENT_LEAD = 0.3

# An HTTP error code in the question decides the topic outright.
ERROR_CODES = {"402": "out_of_balance_error", "429": "rate_limit_error",
               "400": "api_errors", "401": "api_errors", "403": "api_errors", "404": "api_errors",
               "500": "api_errors"}


def error_code_topic(text):
    """text is the raw question, so amounts like "$500" or "1,500" can be told apart from codes."""
    text = unicodedata.normalize("NFKC", text)
    found = {ERROR_CODES[c] for c in re.findall(r"(?<![\d$.,])(4\d\d|500)(?![\d.,])", text) if c in ERROR_CODES}
    return found.pop() if len(found) == 1 else None


class Matcher:
    def __init__(self, topics, clarify_phrases=(), embed=None, comments=None):
        """topics: {intent: {"examples": [...], "keywords": [...]}}.
        clarify_phrases: vague messages ("it's not working") that should get a clarifying question.
        comments: {"positive": [...], "negative": [...]}, praise and complaints that get a reply to the
        comment instead of a guide (see comment()).
        embed: optional texts → unit vectors (bot/semantic.py). Without it, matching is keywords only."""
        self.topics = {}
        raw = {}
        for intent, spec in topics.items():
            raw[intent] = list(spec["examples"])
            self.topics[intent] = {
                "examples": [self._example(t) for t in spec["examples"]],
                # "top-up" and "top up" normalize the same; count each keyword once.
                "keywords": list(dict.fromkeys(normalize(k) for k in spec.get("keywords", []))),
            }
        if clarify_phrases:
            raw["__clarify__"] = list(clarify_phrases)
            self.topics["__clarify__"] = {"examples": [self._example(t) for t in clarify_phrases], "keywords": []}
        for topic, kind in COMMENT_TOPICS.items():
            phrases = list((comments or {}).get(kind, []))
            if phrases:
                raw[topic] = phrases
                self.topics[topic] = {"examples": [self._example(t) for t in phrases], "keywords": []}

        self.embed = embed
        if embed:
            for intent, texts in raw.items():
                self.topics[intent]["vectors"] = embed(texts)

        # Rarity weight per word: in how many topics does it appear? Unknown words get the top weight.
        vocab = [set().union(*(ex.words for ex in t["examples"]), *(features(k) for k in t["keywords"]))
                 for t in self.topics.values()]
        n = len(vocab)
        df = {}
        for words in vocab:
            for w in words:
                df[w] = df.get(w, 0) + 1
        self.idf = {w: math.log((n + 1) / (d + 1)) + 1 for w, d in df.items()}
        self.max_idf = math.log(n + 1) + 1

    def weight(self, word):
        return self.idf.get(word, self.max_idf)

    @staticmethod
    def _example(text):
        norm = normalize(text)
        return Example(features(norm), trigrams(norm))

    def components(self, text):
        """Per topic: (spelling similarity, keyword bonus, best cosine similarity or None)."""
        norm = normalize(text)
        words, grams = features(norm), trigrams(norm)
        tokens = set(norm.split())
        query = self.embed([text])[0] if self.embed and norm else None
        out = {}
        for intent, topic in self.topics.items():
            best = max((0.6 * word_overlap(words, ex.words, self.weight) + 0.4 * dice(grams, ex.grams)
                        for ex in topic["examples"]), default=0.0)
            hits = sum(1 for k in topic["keywords"]
                       if (k in tokens if " " not in k and k.isascii() else k in norm))
            bonus = min(MAX_KEYWORD_BONUS, KEYWORD_BONUS * hits)
            cosine = float((topic["vectors"] @ query).max()) if query is not None else None
            out[intent] = (best, bonus, cosine)
        return norm, out

    def score(self, text):
        norm, parts = self.components(text)
        return norm, {intent: combine(*p) for intent, p in parts.items()}

    def match(self, text, boost=None):
        """boost: optional {intent: extra score}, e.g. the trained classifier's probabilities."""
        norm, scores = self.score(text)
        if boost:
            scores = {i: s + boost.get(i, 0.0) for i, s in scores.items()}
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        if not norm or not ranked:
            return Match(None, 0.0, [])
        intent, top = ranked[0]
        return Match(intent, top, ranked)

    def decide(self, text, classifier_probs=None):
        """Returns (kind, intent, suggestions). kind: answer | suggest | clarify | fallback, or positive |
        negative for praise and complaints (comments, not questions).
        classifier_probs: optional {label: probability} from bot/classifier.py ("both" routing). They are
        added to the scores with weight CLASSIFIER_WEIGHT, and a confident "__none__" overrides a weak match."""
        code_topic = error_code_topic(text)
        if code_topic in self.topics:
            return "answer", code_topic, []
        boost = None
        if classifier_probs:
            boost = {i: CLASSIFIER_WEIGHT * p for i, p in classifier_probs.items()}
            if classifier_probs.get("__none__", 0.0) > 0.5 and self.match(text).score < ANSWER_AT:
                return "fallback", None, []
        m = self.match(text, boost)
        if m.intent in COMMENT_TOPICS:
            best_topic = next((s for i, s in m.ranked if not i.startswith("__")), 0.0)
            if m.score - best_topic >= COMMENT_LEAD:
                return COMMENT_TOPICS[m.intent], None, []
            # Not clearly a comment: decide among the rest as if the comment topics weren't there.
            ranked = [(i, s) for i, s in m.ranked if i not in COMMENT_TOPICS]
            m = Match(ranked[0][0], ranked[0][1], ranked) if ranked else Match(None, 0.0, [])
        if m.intent is None or m.score < SUGGEST_AT:
            return "fallback", None, []
        if m.intent == "__clarify__":
            return "clarify", None, []
        topics = [(i, s) for i, s in m.ranked if not i.startswith("__")]
        runner_up = topics[1][1] if len(topics) > 1 else 0.0
        clear_lead = m.score - runner_up >= 0.08 or m.score >= 0.85
        only_candidate = runner_up < SUGGEST_AT * 0.8
        if (m.score >= ANSWER_AT and clear_lead) or only_candidate:
            return "answer", m.intent, []
        return "suggest", None, [i for i, s in topics[:3] if s >= SUGGEST_AT * 0.8]


def comment_kind(matcher, text):
    """"positive" or "negative" when the message is praise or a complaint rather than a question, else
    None. The server asks this before routing, so every ROUTING mode answers comments the same way."""
    kind = matcher.decide(text)[0]
    return kind if kind in COMMENT_TOPICS.values() else None


def build_matcher(intents, no_match, typed_phrases=None, embed=None, comments=None):
    """intents: dataset/intents.py INTENTS. typed_phrases: {intent: [...]} to use instead of each
    intent's `typed` list (the tests pass only the training phrases, so the held-out ones stay unseen).
    embed: optional meaning model from bot/semantic.py."""
    topics = {}
    for intent, spec in intents.items():
        typed = spec["typed"] if typed_phrases is None else typed_phrases.get(intent, [])
        topics[intent] = {"examples": [*spec["label"].values(), *typed], "keywords": spec.get("keywords", [])}
    return Matcher(topics, clarify_phrases=no_match.get("ambiguous", []), embed=embed, comments=comments)
