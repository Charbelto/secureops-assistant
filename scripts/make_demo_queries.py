import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import answer

DEMO_QUESTIONS = [
    "What does NIST recommend regarding remote access to OT networks?",
    "Summarise recent advisories affecting Siemens industrial products.",
    "What is the difference between IT security and OT security priorities?",
    "Which ATT&CK for ICS techniques involve manipulation of control logic?",
    "What is our company’s firewall configuration?",
]

def main():
    print("==================================================")
    print("      Running Hackathon Required Demo Queries      ")
    print("==================================================")
    
    for i, query in enumerate(DEMO_QUESTIONS):
        print(f"\nQUERY {i+1}: \"{query}\"")
        print("-" * 50)
        
        response = answer.query_assistant(query)
        
        print(response["answer"])
        print("=" * 50)

if __name__ == "__main__":
    main()
