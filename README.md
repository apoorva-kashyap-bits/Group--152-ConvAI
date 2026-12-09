# Banking Dispute Chatbot

A rule-based, multi-turn chatbot that searches synthetic card transactions and submits mock disputes. It does not connect to real banks, payment networks, or card accounts.

## Repository structure

The GitHub repository should be organized like this:

```text
Banking-Dispute-Chatbot/
├── data.py                      # Synthetic transactions and mock banking service
├── transaction_handler.py       # Transaction search, filtering, and selection
├── dispute_handler.py           # Dispute reasons, review, and confirmation
├── assistant.py                 # Dialogue manager and conversation state
├── main.py                      # Application entry point
├── tests/
│   ├── test_transactions.py     # Transaction lookup and selection tests
│   ├── test_disputes.py         # Dispute workflow tests
│   └── test_dialogue.py         # Dialogue and integration tests
├── README.md
└── requirements.txt
```

## Module ownership

- **Member 1 — Apoorva Kashyap (`data.py`):** owns the synthetic transaction data, mock banking service, validation, and case ID generation.
- **Member 2 — Saroj Milan M (`transaction_handler.py`):** owns transaction filter extraction, search, summaries, and candidate selection.
- **Member 3 — Shreya Sriram (`dispute_handler.py`):** owns dispute reason normalization, review, and confirmation behavior.
- **Member 4 — Padmaj Milan M (`assistant.py`, `main.py`, and tests):** owns dialogue orchestration, integration, and end-to-end testing.

Keep changes scoped to the module assigned to each member. Coordinate interfaces before merging, and have Member 4 run the full test suite after integration.

## Setup and tests

Install dependencies from `requirements.txt`, then run the application using the entry point documented in `main.py`. Run the test suite with:

```bash
python -m unittest discover -s tests -v
```

## Safety note

All account and transaction data are synthetic. The application only creates mock dispute cases in memory; no real financial action is performed.
