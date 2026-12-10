"""Compare the keyword baseline and TF-IDF on synthetic development examples."""
from dispute_assistant.assistant import REASONS
from dispute_assistant.reason_classifier import EXAMPLES, ReasonClassifier


EVALUATION_EXAMPLES = [
    ("this card payment is not mine", "unauthorized"),
    ("I do not recognize this transaction", "unauthorized"),
    ("somebody used my card without permission", "unauthorized"),
    ("the same purchase was charged twice", "duplicate"),
    ("they billed me two times", "duplicate"),
    ("this is a duplicate payment", "duplicate"),
    ("I was charged more than agreed", "wrong_amount"),
    ("the amount is incorrect", "wrong_amount"),
    ("I was overcharged for this", "wrong_amount"),
    ("the refund has not arrived yet", "refund_not_received"),
    ("my refund is still missing", "refund_not_received"),
    ("I am still waiting for a refund", "refund_not_received"),
    ("my package never arrived", "goods_not_received"),
    ("the product was not delivered", "goods_not_received"),
    ("I did not receive the item", "goods_not_received"),
]


def keyword_baseline(text):
    lower = text.lower()
    for category, phrases in REASONS.items():
        if any(phrase in lower for phrase in phrases):
            return category
    return "other" if len(text.strip()) >= 8 else None


def main():
    training = {text.lower() for examples in EXAMPLES.values() for text in examples}
    if any(text.lower() in training for text, _ in EVALUATION_EXAMPLES):
        raise ValueError("Evaluation examples must not duplicate training examples.")
    classifier = ReasonClassifier()
    results = {"keyword": {"correct": 0, "abstained": 0},
               "tfidf": {"correct": 0, "abstained": 0}}
    for text, expected in EVALUATION_EXAMPLES:
        for name, predicted in (("keyword", keyword_baseline(text)),
                                ("tfidf", classifier.classify(text))):
            results[name]["correct"] += predicted == expected
            results[name]["abstained"] += predicted is None
            if predicted != expected:
                print(f"{name}: expected={expected}, predicted={predicted}, text={text!r}")
    total = len(EVALUATION_EXAMPLES)
    for name, counts in results.items():
        print(f"{name}: {counts['correct']}/{total} correct; "
              f"{counts['abstained']}/{total} abstained")


if __name__ == "__main__":
    main()
