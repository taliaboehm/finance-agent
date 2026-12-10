# Personal Finance Agent

A command-line agent that turns four bank and card CSVs into a monthly report, `report.json`. An LLM labels unclear transactions, chooses which tool to run and writes the summary. Code does all the cleaning and math.

## Contents

- [Setup and run](#setup-and-run)
- [How the agent works](#how-the-agent-works)
- [Time spent](#time-spent)
- [Data-cleaning rules](#data-cleaning-rules)
- [LLM versus code](#llm-versus-code)
- [What I did not build](#what-i-did-not-build)
- [With more time](#with-more-time)
- [AI usage and decisions](#ai-usage-and-decisions)
- [Walkthrough notes](#walkthrough-notes)

## Setup and run

**Provider and model:** Ollama, `llama3.1:8b`, temperature 0. Built with Python 3.12.

Install:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run from the saved LLM replies in `recording.json` (no model needed):

```bash
python -m finance_agent --data sample_data/ --out report.json --llm replay
```

Run with the real model (needs [Ollama](https://ollama.com) running; replaces `recording.json`):

```bash
ollama pull llama3.1:8b
python -m finance_agent --data sample_data/ --out report.json
```

Run with a fake LLM that only returns garbage, to see the failure path:

```bash
python -m finance_agent --llm garbage --out garbage_report.json
```

Follow one transaction from CSV to report, step by step (after a run, no model needed):

```bash
python -m finance_agent.trace "SHELL OIL"
```

Run the tests (offline; add `-s` to see printed results):

```bash
python -m pytest
```

The command exits with 0 when a report is written, and 1 if it cannot finish, such as when a CSV is missing.

## How the agent works

The agent is a LangGraph `StateGraph` with three nodes. The LLM picks a tool, code runs it, and the LLM sees the result before it picks again.

![Agent structure](docs/agent.svg)

An unknown tool or an unreadable reply counts as a step, and the LLM is told which tools are valid.

## Time spent

About 4 to 5 hours.

## Data-cleaning rules

All cleaning happens in memory. The CSV files are never changed.

### Cleaning (`load.py`)

- **Mixed dates:** every date is changed to `YYYY-MM-DD`.
- **Messy store names:** the report keeps the original name, so it can be traced back to the CSV.
- **Amounts:** stored as exact decimals, so cents stay exact.

### Merging (`match.py`)

The bank statement is the main file, because its running balance adds up on every row. A row in another file is the same purchase as a bank row when:

1. The amounts are equal, including the sign.
2. The bank date is 0 to 3 days later.
3. The descriptions share a word of three or more letters.

- **Overlapping files:** matching rows are merged, so each purchase is counted once. This takes the 69 rows down to 48.
- **Duplicate-looking charge:** both Whole Foods charges are kept, because they are 17 days apart in the same file.

### Labeling (`labels.py` and `categorize.py`)

- **Blank categories:** existing labels are kept. Code labels the `income.csv` rows as Income, and the LLM labels the rest.
- **Refund:** the LLM labels it by store, and code subtracts it from that category. It is money returned, not income.
- **Transfer:** left out of income and expenses, because the money moved but was not spent. It is flagged for review.
- **$0 pending charge:** left out and flagged, because nothing has been charged yet.

**Allowed labels:** Food, Transportation, Shopping, Entertainment, Healthcare, Health, Home, Housing, Insurance, Utilities, Income, Transfer, Other.

### Edge cases

- **No income:** the savings rate cannot be calculated, so it is set to 0.
- **New date format (`Jan 3 2024`):** the run stops with an error instead of guessing. New formats can be added to `DATE_FORMATS`.
- **Refund with no store name:** the LLM has to guess the category. Next, I would flag it for review.
- **Same purchase with different store names (`AMZN` and `Amazon`):** counted twice. This does not happen in the sample data.
- **Wrong label that is on the list:** accepted. Example: the LLM labeled one Home Depot purchase as Shopping instead of Home.

## LLM versus code

**The LLM** labels the 19 blank transactions, chooses the next tool and writes the summary. When labeling, it sees the description and "money in" or "money out", not the amount.

**Code** does the loading, cleaning, merging and all the math, and checks every LLM reply.

**Can model output reach the totals?** No number from the model can. `compute_totals` in `tools/totals.py` only adds the amounts from the CSVs. A label does decide which total a row counts toward, so code checks each label and flags every transfer.

**When a label is not valid:** code rejects it if it is not on the list, or if it is Income on money going out or on a refund. The row stays blank, and the agent can try again. After 8 steps, code labels any blank rows as Income or Uncategorized, flags them and writes the report.

## What I did not build

- **LangChain's `@tool` and `ToolNode`:** the brief asks for explicit tool dispatch, so I wrote my own `run_tool` function. **The LLM only chooses which tool to run. My code then runs that tool and gives it the data.**
- **A pandas merge:** pandas joins rows with equal values, but my rule also needs close dates and a shared word. My loop checks each bank row against the other files, drops the matching copy and keeps every row with no match.
- **Matching different store names (`AMZN` and `Amazon`):** this never causes a missed duplicate in this data, and a wrong merge would remove a real transaction.

**Optional extras:** I skipped both to focus on finishing and testing the core. They are first on my list below.

## With more time

- **Measure label accuracy (optional extra):** hide the labels on rows that already have them, have the LLM label those rows, and compare. I only judged the 19 LLM labels by hand.
- **Flag unusual charges (optional extra):** use code to flag possible double charges, like the same store and amount within a few days, and amounts much higher than usual for a category.
- **Match different store names** by asking the LLM, then flag likely duplicates for review instead of merging them.
- **Improve matching for larger datasets:** ignore common words like "store", and compare every file with every other file, not just the bank.

## AI usage and decisions

**Tools I used and what they generated:** I used Claude to plan the project and Claude Code to build it. Claude drafted most of the code, the tests, the diagram and much of this README. I worked through the main code one function at a time, typed in much of it, wrote most of the comments, ran it and asked for changes.

**What I changed, rejected, or rewrote, and why:**

- **Rejected keyword rules for refunds and transfers:** Claude proposed labeling these by the words "refund" and "transfer". I pushed back because that would not hold up on a larger dataset, and suggested the LLM instead. In a test, Llama correctly labeled made-up rows that could break the keyword rules, like `WIRE TRANSFER TO LANDLORD` (rent).
- **Changed who writes the report summary:** code filled in a fixed summary at first. I had the LLM write it, and code checks every number. If the LLM fails or uses a wrong number, the report falls back to a summary written by code.
- **Refined the prompts by testing them:** rules for refunds, transfers and cash raised correct labels from 15 to 18 out of 19. A rule to fix the last one, Home Depot, broke five others, so I removed it.
- **Simplified the Ollama call:** I replaced a long hand-written request with `ChatOllama`.

**Design decisions that are mine:**

- **LLM-versus-code boundary:** the LLM handles meaning and code handles math. Example: the LLM labels `SHELL OIL 5748291` as Transportation, and code adds the $52.18.
- **Tool design:** each tool does one job: label, total or report. Example: `write_report` will not run while any row is blank, so the LLM cannot skip labeling.
- **Failure handling:** a bad reply uses up a step, and the LLM can try again. Example: after 8 "banana" replies, code writes the report and flags the 19 unlabeled rows.
- **Data-cleaning rules:** matching is strict, because a wrong merge removes a real transaction. Example: Netflix is in three files and counted once. Home Depot and Costco both charged $156.78, and both are kept.

## Walkthrough notes

- **Overview:** run the agent in replay mode and show the LLM choosing each tool.
- **Trace two transactions:** run `python -m finance_agent.trace "SHELL OIL"` (labeled by the LLM), then `"FREELANCE"` (duplicates handled by code). The table below follows both.
- **Totals:** show `compute_totals` in `tools/totals.py`, where Python computes the totals from the CSV amounts. The LLM can see the totals and writes the summary from them, but it cannot change them. Before the report is saved, `write_report.py` checks that every number in the summary matches a computed value. If one does not, code replaces the summary with a plain list of the totals.
- **Break it:** run `python -m finance_agent --llm garbage --out garbage_report.json`, where every reply is "banana", and show that a report still gets written. Then run `python -m pytest tests/test_agent.py -k recovers -s`, where only the first choice is "banana" and the agent recovers by itself.
- **What I changed:** the Home Depot prompt rule that fixed one label and broke five others.

| Step | File | Shell Oil, $52.18 | Freelance, $500 |
| --- | --- | --- | --- |
| 1. `load_all` | `load.py` | `01/03/2024` becomes `2024-01-03`; no category | Read from the bank and income files; no category in either |
| 2. `label_income` | `labels.py` | No change, not in `income.csv` | The category of the `income.csv` row is set to "Income" |
| 3. `merge` | `match.py` | No change, no duplicate | The two rows become one, and the bank row gets the category "Income" |
| 4. `split_pending` | `labels.py` | No change, not zero | No change, not zero |
| 5. `categorize_batch` | `categorize.py` | The LLM picks the category "Transportation", and code checks it | No change, already labeled |
| 6. `compute_totals` | `totals.py` | Added to expenses | Added to income |
| 7. `write_report` | `write_report.py` | Saved in `report.json` | Saved in `report.json` |

Steps 1 to 4 run in `prepare.py`. In steps 5 to 7, the LLM picks the tools in `agent.py`.

<details>
<summary><b>Questions I expect, with short answers</b> (click to open)</summary>

**What makes this an agent and not a workflow?**
In a workflow, code fixes the order of the steps. Here, the LLM picks a tool, sees the result and picks again until the report is written. Cleaning is a fixed workflow on purpose, because it is the same every time. Code also sets limits: 8 steps, and no report while rows are blank.

**Can model output reach the totals?**
No number from the model can. It picks a label from a fixed list, and code adds up the CSV amounts. A wrong label could put a row in the wrong total, so code checks every label and flags all transfers.

**What could the summary check miss?**
It checks that each number is one that code computed, not that it is next to the right word. If the LLM swapped income and expenses, the summary would be wrong, but `totals` in the report would still be right.

**Why are expenses $500 higher in the garbage run?**
Without the LLM, nothing labels the $500 savings transfer as Transfer, so it counts as spending. It is flagged for review.

**Why are Shell Oil and Gas Station not merged?**
Both are probably gas, but the amounts are different ($52.18 and $45.00) and the descriptions share no words. I treat them as two purchases.

**Why does `merge` use `max` to find the closest date?**
Every match is on or before the bank date, so the latest one is the closest.

**How are refunds handled?**
The LLM labels a refund by its store, and code subtracts it from that category. The $34.99 Amazon refund lowers Shopping from $510.76 to $475.77. It is not linked to the original purchase, and a refund with no store name would be a guess.

**Why is there still a keyword check for refunds?**
It is a safety check on the LLM's answer. The LLM picks the label, and code rejects Income if the description says refund, return or reversal.

**How do the tests and replay file make this safe to change?**
The tests run offline and check the cleaning, totals and failure path. Replay gives the same LLM replies each time, so a change in the report comes from the code. If a prompt changes, its saved reply no longer matches, so the real model has to be run again.

**Why LangGraph instead of a `while` loop?**
The nodes and edges make each step and the failure path easy to see. The cost is an extra dependency. A `while` loop would also work for an agent this small.

**Is the trace live?**
It runs my real functions, but uses the LLM replies saved in `recording.json`, like replay mode.

**What would I build with two more hours, and what would I skip?**
I would measure label accuracy first, then have the LLM suggest duplicates with different store names and flag them for review. I would skip moving to pandas or `@tool`, because neither would improve the results.

</details>
