# Group 152 — Card Transaction Dispute Assistant (Phase I)

## Allocated project
The assignment's Appendix A allocates Group 152 **Card transaction dispute assistant**. Minimum functionality: find a synthetic transaction, resolve ambiguity when several match, collect the dispute reason, and raise a mock dispute case.

This is a task-oriented synthetic-data prototype. It does not connect to a real bank, card network, payment gateway, or customer account and does not reverse a payment.

## Requirements
- Python with a compatible scikit-learn installation; tested locally with Python 3.14.2 and scikit-learn 1.10.0. Verify the lab environment separately.
- Install dependencies from the project root using `python -m pip install -r requirements.txt`.

## Run the application
From the project root:

```bash
python app.py
```

Try these conversations:

```text
You: Metro Mart
Assistant: [lists TXN1001 and TXN1003; asks which one]
You: 2
Assistant: [selects TXN1003; asks for dispute reason]
You: duplicate charge
Assistant: [shows review summary; asks YES or NO]
You: NO
Assistant: [confirms cancellation; no case created]
```

Multiple details in one message are supported:

```text
You: Please dispute TXN1002 at QuickFuel for INR 2200 on 2026-11-21 card ending 4821
```

Type `help`, `start over`, or `exit` as needed.

## Run automated tests

```bash
python -m unittest discover -s tests -v
```

The local Python 3.14.2 run passed 23 test methods. Run the same command in BITS Prayogshala and retain its actual output as required by the assignment. A successful local run is not evidence of a Prayogshala run.

Run the small synthetic development comparison:

```bash
python -m tests.evaluate_reasons
```

It compares the keyword baseline with TF-IDF and prints correct and abstained counts. The 15 examples were used during development and are not an independent benchmark.

## Project structure

```text
group152_card_dispute_assistant/
├── app.py
├── architecture.mmd
├── README.md
├── REPORT.md
├── Group152_Technical_Report.pdf
├── requirements.txt
├── .env.example
├── dispute_assistant/
│   ├── __init__.py
│   ├── assistant.py
│   ├── data.py
│   └── reason_classifier.py
└── tests/
    ├── test_assistant.py
    └── evaluate_reasons.py
```

## Synthetic data
`dispute_assistant/data.py` contains fictional records for `CUST001` and `CUST002`; the CLI session is configured for `CUST001`. The data intentionally includes two same-merchant Metro Mart records to test ambiguity, a pending transaction to test service-side rejection, and another customer's record to test customer scoping. Never replace these with real customer information.

## Dialogue state
The dialogue manager maintains `stage` (`search`, `choose`, `reason`, `confirm`), selected transaction, candidate transactions, reason, confirmation flag, last service result, and search filters. State is in memory for one running assistant instance; it is not persisted after process restart.

## Search and validation
The assistant extracts all supported fields present in a single message: transaction ID, known merchant, INR/₹/Rs. amount, ISO date, and card last four digits. Supplied filters are combined. Invalid calendar dates and non-positive amounts are rejected. Lookup is scoped to the configured customer ID. Zero results prompt correction; multiple results require a valid selection or additional narrowing detail.

Reason categories use TF-IDF and cosine similarity against a small set of synthetic labelled examples: unauthorized, duplicate, wrong amount, goods not received, or refund not received. Weak or close matches and some negated statements prompt clarification. A user can explicitly supply another reason as `other: ...`. The original description is included in the review and mock case. This is not an LLM and does not reliably understand negation or meaning.

## Confirmation and mock action
The assistant displays the selected transaction and reason and requires YES before calling `create_dispute`. NO cancels without writing. The mock service rejects transactions not owned by the configured customer and transactions not in POSTED status. The app reports service failures without inventing a case ID. Successful mock writes return a generated case ID and SUBMITTED status.

## Reproducibility
- Model: scikit-learn TF-IDF fitted locally to synthetic reason examples; no pretrained model or LLM.
- Quantization: Not applicable.
- Inference library: scikit-learn 1.10.0 locally.
- Batch size: one user message per dialogue turn.
- Test workload: 23 unit tests plus 15 synthetic development comparison examples.
- Dependencies: scikit-learn and its dependencies; see `requirements.txt`.
- Current development environment Python: 3.14.2; record BITS Prayogshala's own version separately.
- Git commit and `assignment-1` tag: must be created in the group's own GitHub repository; do not invent hashes or links.

## Limitations
Synthetic data only; no authentication, real bank connectivity, payment reversal, evidence upload, or dispute lifecycle tracking. Search uses explicit patterns and known merchants. The small TF-IDF classifier can misclassify or reject valid inputs, does not reliably handle negation, and needs independent evaluation. Reason details supplied during transaction search are not captured. Session and case state are in memory. The POSTED-only restriction is a prototype mock rule, not a universal banking policy.

## Phase II proposals (not implemented)
Persistent session/case storage, stronger identity verification, richer language understanding, multilingual support, evidence attachment, audit logging, configurable dispute policies, and broader evaluation.
