"""Run the whole program with: python -m finance_agent"""

import argparse
import sys
from pathlib import Path

from finance_agent.agent import run_agent
from finance_agent.llm import FakeLLM, OllamaLLM, ReplayLLM
from finance_agent.prepare import prepare

RECORDING = Path("recording.json")


def main():
    # Read the options from the command
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="sample_data")
    parser.add_argument("--out", default="report.json")
    parser.add_argument("--llm", default="ollama", choices=["ollama", "replay", "garbage"])
    options = parser.parse_args()

    try:
        # Steps 1 to 4: prepare.py. Load, clean and merge the data
        transactions, flagged = prepare(Path(options.data), Path(options.out).with_name("merged.csv"))

        # Choose which LLM to use, from llm.py
        if options.llm == "ollama":
            llm = OllamaLLM(RECORDING) # use real LLama model and save replies to recording.json
        elif options.llm == "replay":
            llm = ReplayLLM(RECORDING)
        else:
            llm = FakeLLM(["banana"])

        # Steps 5-7: agent.py. Llama picks which tools to run
        print("\nAGENT (agent.py): the LLM picks which tool to run")
        run_agent(transactions, flagged, Path(options.out), llm)
    except Exception as error:
        print(f"Could not finish: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
