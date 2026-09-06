import unittest

from app.sentiment import analyze_sentiment


class SentimentTests(unittest.TestCase):
    def test_empty_text_returns_none_score(self):
        result = analyze_sentiment("")
        self.assertIsNone(result["sentiment_score"])
        result = analyze_sentiment(None)
        self.assertIsNone(result["sentiment_score"])

    def test_positive_text_scores_positive(self):
        result = analyze_sentiment("I feel great and very motivated today, had a wonderful day.")
        self.assertGreater(result["sentiment_score"], 0)
        self.assertGreater(result["positive_hits"], 0)

    def test_negative_text_scores_negative(self):
        result = analyze_sentiment("I felt anxious and exhausted, everything seemed awful.")
        self.assertLess(result["sentiment_score"], 0)
        self.assertGreater(result["negative_hits"], 0)

    def test_negation_flips_polarity(self):
        result = analyze_sentiment("Today was not good at all.")
        self.assertLess(result["sentiment_score"], 0)

    def test_neutral_text_with_no_sentiment_words_scores_zero(self):
        result = analyze_sentiment("I went to the store and bought some groceries.")
        self.assertEqual(result["sentiment_score"], 0.0)

    def test_score_stays_within_bounds(self):
        result = analyze_sentiment(
            "extremely wonderful amazing fantastic great happy joyful grateful"
        )
        self.assertLessEqual(result["sentiment_score"], 1.0)
        self.assertGreaterEqual(result["sentiment_score"], -1.0)


if __name__ == "__main__":
    unittest.main()
