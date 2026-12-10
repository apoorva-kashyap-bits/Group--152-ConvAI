"""TF-IDF similarity over a small, synthetic set of dispute descriptions."""
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


EXAMPLES = {
    "unauthorized": [
        "unauthorized", "unauthorized transaction", "this transaction is not mine",
        "I did not make this purchase", "someone used my card without permission",
        "I do not recognize this payment", "this is fraud",
    ],
    "duplicate": [
        "duplicate charge", "charged twice", "I was billed two times",
        "the payment was taken twice", "double charged", "same purchase charged twice",
    ],
    "wrong_amount": [
        "wrong amount", "incorrect amount", "I was overcharged",
        "the amount is wrong", "charged more than agreed", "the price is incorrect",
    ],
    "refund_not_received": [
        "refund not received", "refund has not arrived", "refunded but not received",
        "my refund is missing", "the merchant has not returned my money",
        "I am waiting for my refund", "the refund never arrived",
    ],
    "goods_not_received": [
        "goods not received", "my order never arrived", "the item was not delivered",
        "I did not receive the product", "the package is missing", "goods were not delivered",
    ],
}

_NEGATED_REASON = re.compile(
    r"\b(?:not|never|did not|didn't|was not|wasn't|have not|haven't)\s+"
    r"(?:been\s+)?(?:charged|billed|debited|overcharged|a\s+duplicate|duplicate)\b",
    re.I,
)


class ReasonClassifier:
    def __init__(self):
        self.labels = [category for category, examples in EXAMPLES.items() for _ in examples]
        descriptions = [example for examples in EXAMPLES.values() for example in examples]
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2), sublinear_tf=True,
            stop_words=["the", "this", "is", "was", "my", "me", "for"],
        )
        self.example_vectors = self.vectorizer.fit_transform(descriptions)

    def classify(self, text):
        if not text.strip() or _NEGATED_REASON.search(text):
            return None
        query = self.vectorizer.transform([text])
        similarities = cosine_similarity(query, self.example_vectors)[0]
        scores = {category: 0.0 for category in EXAMPLES}
        for label, similarity in zip(self.labels, similarities):
            scores[label] = max(scores[label], float(similarity))
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        if ranked[0][1] < 0.3 or ranked[0][1] - ranked[1][1] < 0.04:
            return None
        return ranked[0][0]
