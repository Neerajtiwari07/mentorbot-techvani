from django.test import TestCase

from .nlp.sentiment import analyze_sentiment


class SentimentAnalysisTests(TestCase):
    def test_positive_feedback(self):
        sentiment, polarity = analyze_sentiment("The class was excellent and very helpful.")
        self.assertEqual(sentiment, "Positive")
        self.assertGreaterEqual(polarity, 0.2)

    def test_negative_feedback(self):
        sentiment, polarity = analyze_sentiment("The experience was bad and confusing.")
        self.assertEqual(sentiment, "Negative")
        self.assertLessEqual(polarity, -0.2)

    def test_neutral_feedback(self):
        sentiment, polarity = analyze_sentiment("The class started at 9 AM and ended at 10 AM.")
        self.assertEqual(sentiment, "Neutral")
        self.assertGreater(polarity, -0.2)
        self.assertLess(polarity, 0.2)
