
# Tests for agent.py: does the agent still write a report when the LLM gives bad answers?

import json
from pathlib import Path

from finance_agent.agent import run_agent
from finance_agent.llm import FakeLLM
from finance_agent.prepare import prepare

DATA = Path(__file__).parent.parent / "sample_data" # path to the real CSV files

# Test 1: Complete garbage. The LLM only says "banana", so the backup has to write the report
def test_garbage_still_writes_a_report(tmp_path):
    transactions, flagged = prepare(DATA) # loads and cleans the data 
    path = tmp_path / "report.json" # temporary place to save so real report is saved 
    run_agent(transactions, flagged, path, FakeLLM(["banana"])) # gives garbage every time 

    report = json.loads(path.read_text()) # open the report 
    assert report["totals"]["income"] == 11001.25 # ensure totals are correct and flagged rows 
    assert report["totals"]["expenses"] == 4411.30 # $500 higher than the real run, because nothing labels the savings transfer
    assert len(report["flagged"]) == 23 # 1 pending + 3 not in the bank + 19 not labeled by the LLM


# Test 2: One mistake, then recovery.
# The LLM says "banana" once, then gives good answers
def test_agent_recovers_from_one_bad_reply(tmp_path):
    labels = {} # empty dict for the fake labels
    for number in range(1, 20): # make up the label "Other" for all 19 unlabeled rows
        labels[str(number)] = "Other" # looks like {"1": "Other", "2": "Other", ...}

    # send garbage first, then good answers, then garbage for the summary 
    replies = [
        "banana", # 1st reply: garbage, so no tool runs
        '{"tool": "categorize_batch"}', # 2nd reply: pick the labeling tool
        json.dumps(labels), # 3rd reply: the labels for the 19 rows
        '{"tool": "write_report"}', # 4th reply: pick the report tool
        "banana", # 5th reply: garbage instead of a summary
    ]
    transactions, flagged = prepare(DATA) # load and clean the data
    path = tmp_path / "report.json" # temporary place to save the report
    run_agent(transactions, flagged, path, FakeLLM(replies)) # run the agent with the fake replies above

    report = json.loads(path.read_text()) # open the report
    assert "Uncategorized" not in report["by_category"] # if uncategorized is not in report, that mean the agent recovered. ensure agent recovery
    assert "Income: $" in report["summary"] # if income is in report, this proves the bad summary was switched out for plain facts
