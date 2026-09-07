"""Lightweight sentiment scoring for mood-journal text.

The mood_entries schema already has a `sentiment_score` field, but
nothing ever populated it - journal text was stored and never
analyzed. This module gives it a real value with a small, dependency-free
lexicon + negation/intensifier scorer, so it works without any model
download. It's intentionally simple (word-list based, not a trained
model) - good enough to show a trend line, not a research-grade tool.
"""

from __future__ import annotations

import re

_POSITIVE_WORDS = {
    "good", "great", "happy", "glad", "joy", "joyful", "calm", "relaxed",
    "content", "confident", "excited", "grateful", "thankful", "hopeful",
    "proud", "peaceful", "energized", "refreshed", "motivated", "love",
    "loved", "wonderful", "amazing", "awesome", "fantastic", "productive",
    "accomplished", "better", "great", "positive", "fine", "okay", "ok",
    "rested", "cheerful", "optimistic", "satisfied", "strong", "balanced",
}

_NEGATIVE_WORDS = {
    "bad", "sad", "angry", "anxious", "anxiety", "stressed", "stress",
    "worried", "worry", "tired", "exhausted", "depressed", "down",
    "upset", "frustrated", "overwhelmed", "lonely", "hopeless", "afraid",
    "scared", "nervous", "irritated", "annoyed", "hurt", "low", "awful",
    "terrible", "horrible", "miserable", "restless", "insomnia",
    "burned out", "burnout", "drained", "unmotivated", "panic", "guilty",
}

_NEGATIONS = {"not", "no", "never", "n't", "cant", "can't", "won't", "doesn't", "didn't", "isn't", "wasn't"}
_INTENSIFIERS = {"very": 1.5, "extremely": 1.8, "really": 1.3, "so": 1.3, "quite": 1.2, "slightly": 0.6, "a bit": 0.6}

_WORD_RE = re.compile(r"[a-zA-Z']+")


def analyze_sentiment(text: str | None) -> dict[str, float | int | None]:
    """Return a sentiment score in [-1, 1] plus supporting counts.

    Score is (weighted positive hits - weighted negative hits) normalized
    by the number of sentiment-bearing words found, so longer neutral
    passages don't get diluted toward zero just from length.
    """
    if not text or not text.strip():
        return {"sentiment_score": None, "positive_hits": 0, "negative_hits": 0, "word_count": 0}

    tokens = _WORD_RE.findall(text.lower())
    if not tokens:
        return {"sentiment_score": None, "positive_hits": 0, "negative_hits": 0, "word_count": 0}

    score = 0.0
    positive_hits = 0
    negative_hits = 0

    for idx, token in enumerate(tokens):
        polarity = 0
        if token in _POSITIVE_WORDS:
            polarity = 1
        elif token in _NEGATIVE_WORDS:
            polarity = -1
        if polarity == 0:
            continue

        weight = 1.0
        window = tokens[max(0, idx - 2): idx]
        if any(w in _NEGATIONS for w in window):
            polarity *= -1
        for w in window:
            if w in _INTENSIFIERS:
                weight *= _INTENSIFIERS[w]

        score += polarity * weight
        if polarity > 0:
            positive_hits += 1
        else:
            negative_hits += 1

    sentiment_hits = positive_hits + negative_hits
    if sentiment_hits == 0:
        return {
            "sentiment_score": 0.0,
            "positive_hits": 0,
            "negative_hits": 0,
            "word_count": len(tokens),
        }

    normalized = max(-1.0, min(1.0, score / sentiment_hits))
    return {
        "sentiment_score": round(normalized, 3),
        "positive_hits": positive_hits,
        "negative_hits": negative_hits,
        "word_count": len(tokens),
    }
