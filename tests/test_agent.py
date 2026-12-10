
import json
from pathlib import Path

from finance_agent.agent import run_agent
from finance_agent.llm import FakeLLM
from finance_agent.prepare import prepare

DATA = Path(__file__).parent.parent / "sample_data"

# Test 1: Complete garbage. The LLM only says "banana", so the backup has to write the report
def test_garbage_still_writes_a_report(tmp_path):
    transactions, flagged = prepare(DATA) # loads and cleans the data 
    path = tmp_path / "report.json" # temporary place to save so real report is saved 
    run_agent(transactions, flagged, path, FakeLLM(["banana"])) # gives garbage every time 

    report = json.loads(path.read_text()) # open the report 
    assert report["totals"]["income"] == 11001.25 # ensure totals are correct and flagged rows 
    assert report["totals"]["expenses"] == 4411.30
    assert len(report["flagged"]) == 23


# The LLM says "banana" once, then gives good answers
def test_agent_recovers_from_one_bad_reply(tmp_path):
    labels = {} 
    for number in range(1, 20): # make up the label "Other" for all 19 unlabeled rows
        labels[str(number)] = "Other"

    # send garbage first, then good answers, then garbage for the summary 
    replies = [
        "banana",
        '{"tool": "categorize_batch"}',
        json.dumps(labels),
        '{"tool": "write_report"}',
        "banana",
    ]
    transactions, flagged = prepare(DATA)
    path = tmp_path / "report.json"
    run_agent(transactions, flagged, path, FakeLLM(replies))

    report = json.loads(path.read_text())
    assert "Uncategorized" not in report["by_category"] # if uncategorized is not in report, that mean the agent recovered. ensure agent recovery
    assert "Income: $" in report["summary"] # if income is in report, this proves the bad summary was switched out for plain facts