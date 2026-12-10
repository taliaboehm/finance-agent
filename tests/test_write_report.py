# Tests for write_report.py: does code catch a bad summary from the LLM before the report is saved?

import json
from datetime import date
from decimal import Decimal

from finance_agent.llm import FakeLLM, LLMError
from finance_agent.load import CARD, Transaction
from tools.write_report import write_report


# Helper: write a report for 2 fake transactions and open it
def make_report(tmp_path, llm):
    rows = [
        Transaction(date(2024, 1, 10), "Payroll", Decimal("1000.00"), "Income", CARD), # earned 1000.00
        Transaction(date(2024, 1, 11), "Pizza", Decimal("-250.10"), "Food", CARD), # spent 250.10
    ]
    path = tmp_path / "report.json" # temporary place to save the report
    write_report(rows, [], path, llm) # [] means no flagged rows
    return json.loads(path.read_text()) # open the saved report


# Test 1: All the numbers are right, so the LLM's summary is kept
def test_summary_with_correct_numbers_is_kept(tmp_path):
    summary = "You earned $1,000.00 and spent $250.10."
    report = make_report(tmp_path, FakeLLM([summary]))
    print("\nSummary in the report:", report["summary"])
    assert report["summary"] == summary


# Test 2: One number is wrong, so the summary is replaced with the plain facts
def test_summary_with_a_wrong_number_is_replaced(tmp_path):
    summary = "You earned $9,999.00 and spent $250.10." # 9,999.00 is made up
    report = make_report(tmp_path, FakeLLM([summary]))
    print("\nLLM wrote:", summary)
    print("Summary in the report:", report["summary"])
    assert "9,999.00" not in report["summary"] # the wrong number is gone
    assert "Income: $1,000.00" in report["summary"] # the right number is there
    assert report["totals"]["income"] == 1000.00 # the totals were never affected


# A fake LLM that always fails, like when Ollama is not running
class BrokenLLM:
    def complete(self, prompt):
        raise LLMError("No reply")


# Test 3: The LLM can't be reached, so the report is still written with the plain facts
def test_summary_falls_back_when_the_llm_fails(tmp_path):
    report = make_report(tmp_path, BrokenLLM())
    print("\nSummary in the report:", report["summary"])
    assert "Income: $1,000.00" in report["summary"]
