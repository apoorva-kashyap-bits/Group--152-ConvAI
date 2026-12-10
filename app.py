"""Run the Group 152 assistant in a terminal."""
from dispute_assistant.assistant import CardDisputeAssistant

def main():
    assistant = CardDisputeAssistant(customer_id="CUST001")
    print("GROUP 152 — CARD TRANSACTION DISPUTE ASSISTANT (SYNTHETIC DEMO)")
    print("Type 'help' for capabilities or 'exit' to quit.")
    while True:
        try:
            user_text = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if user_text.strip().lower() in {"exit", "quit"}:
            print("Goodbye.")
            break
        print("\nAssistant:", assistant.process(user_text))

if __name__ == "__main__":
    main()
