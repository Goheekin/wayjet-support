"""Which language a typed message is in. The bot replies in English and Chinese only.

A message is split into runs of one alphabet each (Unicode tells them apart, no library needed):
  - Chinese characters count as Chinese, unless the message also has Japanese kana;
  - Korean, Japanese kana, Thai, Cyrillic, Arabic… count as other languages;
  - Latin-alphabet words are English unless they are clearly another language (Malay, Spanish…).
    That is decided by lingua (an offline language detector) together with the English words the
    bot already knows from dataset/intents.py: lingua alone mislabels short English, such as
    "forgot password" as Malay. Without lingua installed, Latin words count as English.
Technical words (API, key, SDK, model names…) and numbers belong to no language, so
"API key 401" isn't "mostly another language".

The server uses the result to pick the reply language, to refuse a message written only in an
unsupported alphabet, and to say "English and 中文 only" when a mostly-foreign message gets no guide.
"""

import re
import unicodedata
from dataclasses import dataclass
from itertools import groupby

from .matcher import STOPWORDS

# Language-neutral words: product and technical terms people type in any language.
TECH_WORDS = {
    "api", "apis", "apikey", "key", "keys", "sdk", "sdks", "token", "tokens", "url", "json", "http", "https", "curl",
    "python", "javascript", "js", "node", "npm", "pip", "openai", "anthropic", "claude", "gpt", "gemini", "deepseek",
    "qwen", "kling", "llama", "wayjet", "playground", "byok", "otp", "2fa", "id", "ok", "okay", "top", "up", "topup",
    "email", "gmail", "app", "web", "error", "bug", "ui", "usd", "rm", "sgd", "visa", "mastercard", "paypal", "stripe",
}
# Alphabets written without spaces between words: about two characters make one word.
NO_SPACES = {"han", "kana", "thai", "lao", "khmer", "myanmar"}
# Language code logged for an alphabet used by one main language; others are logged by alphabet name.
SCRIPT_LANG = {"hangul": "ko", "kana": "ja", "thai": "th", "arabic": "ar", "devanagari": "hi", "hebrew": "he",
               "greek": "el", "khmer": "km", "lao": "lo", "myanmar": "my", "bengali": "bn", "tamil": "ta",
               "georgian": "ka", "armenian": "hy"}

# Latin-alphabet words are another language when lingua's top guess is that language with at least
# OTHER_AT confidence and fewer than KNOWN_AT of the words are English words the bot knows.
OTHER_AT = 0.3
KNOWN_AT = 0.5
MOSTLY_OTHER_AT = 0.5   # share of the message in other languages that counts as "mostly"
# Languages lingua chooses between: English plus the Latin-alphabet languages WayJet users are likely
# to write. A short list avoids rare languages winning on short English ("hello" → Sesotho).
LINGUA_LANGUAGES = ["ENGLISH", "MALAY", "INDONESIAN", "TAGALOG", "VIETNAMESE", "SPANISH", "PORTUGUESE", "FRENCH",
                    "GERMAN", "ITALIAN", "DUTCH", "TURKISH", "POLISH", "SWEDISH"]


def char_script(ch):
    if ch.isdigit():
        return "digit"
    if not ch.isalpha():
        return None
    try:
        first = unicodedata.name(ch).split()[0]
    except ValueError:
        return None
    if first == "LATIN":
        return "latin"
    if first in ("CJK", "IDEOGRAPHIC"):
        return "han"
    if first.startswith(("HIRAGANA", "KATAKANA")):
        return "kana"
    return first.lower()


def runs(text):
    """[(alphabet, text)] for every run of one alphabet, e.g. "API keyが動かない" →
    latin "API", latin "key", kana "が", han "動", kana "かない"."""
    out = []
    for word in re.findall(r"\w+", unicodedata.normalize("NFKC", text)):
        for script, chars in groupby(word, key=char_script):
            if script:
                out.append((script, "".join(chars)))
    return out


@dataclass
class LangInfo:
    mix: dict             # share of the message per language, e.g. {"en": 0.6, "ms": 0.4}; neutral words left out
    has_neutral: bool     # technical words or numbers
    foreign_script_only: bool   # only unsupported alphabets: no English, Chinese, Latin words or numbers

    @property
    def other_share(self):
        return sum(v for k, v in self.mix.items() if k not in ("en", "zh"))

    @property
    def mostly_other(self):
        return self.other_share >= MOSTLY_OTHER_AT

    def reply_lang(self, ui_lang):
        """Chinese or English when the message uses only that one; otherwise the user's EN/中文 setting."""
        if self.mostly_other:
            return ui_lang
        en, zh = self.mix.get("en", 0) > 0, self.mix.get("zh", 0) > 0
        if zh and not en:
            return "zh"
        if en and not zh:
            return "en"
        return ui_lang


class LanguageCheck:
    def __init__(self, english_words, detector: str | None = "lingua"):
        """english_words: Latin words the bot knows as English. detector: "lingua", or None to treat
        every Latin word as English."""
        self.english_words = set(english_words)
        self.detector = load_lingua() if detector == "lingua" else None

    def latin_language(self, words):
        """"en", or the language code of a clearly non-English group of words."""
        if not self.detector or len(words) < 2:
            return "en"
        known = sum(w in self.english_words for w in words) / len(words)
        if known >= KNOWN_AT:
            return "en"
        top = self.detector.compute_language_confidence_values(" ".join(words))[0]
        code = top.language.iso_code_639_1.name.lower()
        return code if code != "en" and top.value >= OTHER_AT else "en"

    def analyze(self, text):
        parts = runs(text)
        has_kana = any(s == "kana" for s, _ in parts)
        weights = {}
        latin_words = []
        has_neutral = False
        for script, chunk in parts:
            if script == "digit":
                has_neutral = True
                continue
            if script == "latin":
                word = chunk.lower()
                if word in TECH_WORDS:
                    has_neutral = True
                else:
                    latin_words.append(word)
                continue
            lang = ("ja" if has_kana else "zh") if script == "han" else SCRIPT_LANG.get(script, script)
            weight = len(chunk) / 2 if script in NO_SPACES else 1
            weights[lang] = weights.get(lang, 0) + weight
        if latin_words:
            lang = self.latin_language(latin_words)
            weights[lang] = weights.get(lang, 0) + len(latin_words)

        total = sum(weights.values())
        mix = {k: round(v / total, 2) for k, v in sorted(weights.items(), key=lambda kv: -kv[1])} if total else {}
        latin = any(s == "latin" for s, _ in parts)
        foreign_only = bool(mix) and not latin and not has_neutral and "zh" not in mix
        return LangInfo(mix, has_neutral, foreign_only)


def load_lingua():
    """The lingua detector, or None (Latin words then count as English) if it isn't installed."""
    try:
        from lingua import Language, LanguageDetectorBuilder
    except ImportError as e:
        print(f"[language] lingua not installed ({e}); Latin-alphabet messages count as English")
        return None
    languages = [getattr(Language, name) for name in LINGUA_LANGUAGES]
    return LanguageDetectorBuilder.from_languages(*languages).with_preloaded_language_models().build()


def build_language_check(intents, no_match, detector: str | None = "lingua"):
    """intents: dataset/intents.py INTENTS. The English words of every topic's chip label, typed
    phrasings and keywords, plus the vague phrases and the matcher's stopwords, count as known English."""
    words = set(STOPWORDS)
    for spec in intents.values():
        for text in [spec["label"]["en"], *spec["typed"], *spec.get("keywords", [])]:
            words |= set(re.findall(r"[a-z]+", text.lower()))
    for text in no_match.get("ambiguous", []):
        words |= set(re.findall(r"[a-z]+", text.lower()))
    return LanguageCheck(words, detector)
