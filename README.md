# Personal Finance Agent

A command-line agent that turns four bank and card CSVs into a monthly report, `report.json`. An LLM labels unclear transactions, chooses which tool to run and writes the summary. Code does all the cleaning and math.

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

## Time spent

About 4 to 5 hours.

## Data-cleaning rules

The CSV files are never changed. All cleaning happens in memory on each run.

### Cleaning (`load.py`)

| Case | My rule | Why |
| --- | --- | --- |
| Mixed date formats | Accept `YYYY-MM-DD` (with or without leading zeros) and `MM/DD/YYYY`; write `YYYY-MM-DD` | These are the only formats in the files |
| Noisy merchant strings | Keep the original description; clean a copy for matching only | The report stays traceable to the CSV |
| Amounts | Read as exact decimals, never floats; keep the sign from the CSV (positive is money in, negative is money out) | Cents stay exact when added |

### Merging (`match.py`)

The bank statement is the source of truth, because its running balance adds up on every row. Each row in the other three files is compared with the bank rows.

**Matching rule:** two rows are the same transaction when all three are true:

1. The amounts are exactly equal, including the sign.
2. The bank date is 0 to 3 days after the other row's date.
3. The descriptions share at least one word of three or more letters, ignoring case, digits and punctuation.

A bank row can match at most one row from each file, and the closest date wins. Rows in the same file are never merged. A merged row keeps the bank's date and description, and takes its category from the matching row.

On the sample data, 21 of the 69 rows merge into bank rows, leaving 48.

Nine expenses reach the bank one day later, so matching on the exact date would count them twice. I keep both Whole Foods charges, because they are 17 days apart in the same file and look like two trips.

### Labeling (`labels.py`)

| Case | My rule | Why |
| --- | --- | --- |
| Blank categories | Keep existing labels; code labels `income.csv` rows, and the bank rows they match, as Income; the LLM labels the rest from a fixed list | The LLM is only used where the description needs interpreting |
| Refund | The LLM gives it the category that fits the store, so the positive amount reduces spending there | It is money returned, not income |
| Transfer | The LLM labels it Transfer; code leaves it out of income and expenses and adds it to `flagged` | The money moved but was not spent, and a wrong Transfer label would hide real spending |
| Zero-amount pending row | Leave it out of transactions and totals; list it in `flagged` | Nothing has been charged yet |

**Allowed labels:** Food, Transportation, Shopping, Entertainment, Healthcare, Health, Home, Housing, Insurance, Utilities, Income, Transfer, Other.

**Checks on each LLM label:** code rejects a label that is not on the list, and rejects Income on a negative amount or on a description with a refund word (refund, return, reversal).

### Edge cases

- **Savings rate with no income:** `savings_rate` is net divided by income, so it is negative when spending is higher than income. With no income it cannot be calculated, so it is set to 0, and `net` still shows the loss.

- **New formats:** an unknown date (`Jan 3 2024`) or an amount with symbols (`$1,200.00`) stops the load with an error instead of guessing. New date formats can be added to `DATE_FORMATS`.
- **Pending charge that is not zero:** counted as spending for now.
- **Wrong label that is on the list:** accepted for now. Next, I would measure accuracy on rows that already have labels.

## LLM versus code

**The LLM does:** label the 19 blank transactions, choose the next tool, and write the summary. When labeling, it sees each description and whether money came in or went out, not the amount.

**Code does:** loading, cleaning, merging, checking every LLM reply, all totals, and writing `report.json`.

**Can model output reach the totals?** No number from the model can. `compute_totals` in `tools/totals.py` only adds the amounts from the CSVs. A label does decide which total a row counts toward, so code checks each label and flags every transfer for review.

**When the model returns a category not on the list:** the label is rejected and the row stays blank. The agent can try again, and `write_report` refuses to run while any row is blank. If rows are still blank at the step limit, the backup labels them Income (money in that is not a refund) or Uncategorized, and flags them.

## How the agent works

The agent is a LangGraph `StateGraph` with three nodes. The LLM picks a tool, code runs it, and the LLM sees the result before it picks again.

![Agent structure](docs/agent.svg)

An unknown tool or an unreadable reply counts as a step, and the LLM is told which tools are valid.

## What I did not build

- **LangChain's `@tool` labels:** the LLM replies with a tool name and my own `run_tool` function runs it, so each step is easy to see and explain.

**Optional extras:** I skipped both.

## With more time

- **Smarter duplicate matching:** two files can name the same store differently, like `AMZN` and `Amazon`. When the amount and date already match, I would ask the LLM if the two names are the same store, and flag likely duplicates for review instead of merging them.
- **Fewer wrong merges:** ignore common words like "store", so they can't make a match by themselves.
- **Compare every file with every other file:** right now, each file is only compared with the bank statement.

## AI usage and decisions

**Tools I used and what they generated:** I used Claude to plan the project and Claude Code to build it. Claude drafted most of the code, the tests, the diagram and much of this README. I worked through the main code one function at a time, typed in much of it, wrote most of the comments, ran it and asked for changes.

**What I changed, rejected, or rewrote, and why:**

- **Rejected keyword rules for refunds and transfers:** Claude proposed that any description with "transfer" be a Transfer, and any money in with "refund" not be Income. I pushed back because this would not hold up on a larger dataset, and suggested using the LLM instead. In a test, Llama correctly labeled two made-up rows that could break the keyword rules: `WIRE TRANSFER TO LANDLORD` (rent) and `AMAZON RETURN` (a refund). Now the LLM labels these rows, and code checks each label and flags every transfer.
- **Changed who writes the report summary:** code filled in a fixed summary at first. I had the LLM write it from the computed totals. Code checks every number, and if the LLM fails or uses a wrong number, the report falls back to a plain summary written by code.
- **Refined the prompts by testing them:** I had the labeling prompt cut down because it was too long for a simple task, then compared versions on the 19 blank rows. Rules for refunds, transfers and cash raised correct labels from 15 to 18, judged by hand. A rule to fix the last one, Home Depot, broke five others, so I removed it. I also changed the summary prompt's tone from friendly to professional.
- **Simplified the Ollama call:** I replaced a long hand-written request with `ChatOllama`.

**Design decisions that are mine:**

- **LLM-versus-code boundary:** the LLM handles meaning and code handles math. Example: the LLM sees `SHELL OIL 5748291 | money out` and answers Transportation. Code adds the $52.18, which the LLM never sees when labeling.
- **Tool design:** each tool does one job: label, total or report. Example: `write_report` refuses to run while any row is blank, so the LLM cannot skip labeling.
- **Failure handling:** a bad reply uses up a step, and the LLM can try again. Example: if it answers "banana" 8 times, code writes the report and flags the 19 unlabeled rows.
- **Data-cleaning rules:** the bank statement is the main file, and matching is strict because a wrong merge removes a real transaction. Example: Netflix is in three files with two names and two dates, and is counted once. Home Depot and Costco both charged $156.78, and both are kept.

## Walkthrough notes

- **Overview:** run the agent in replay mode and show the LLM choosing each tool.
- **Trace two transactions:** run `python -m finance_agent.trace "SHELL OIL"` (labeled by the LLM), then `"FREELANCE"` (duplicates handled by code). The table below follows both.
- **Totals:** show `compute_totals` in `tools/totals.py`, where Python computes the totals from the CSV amounts. The LLM can see the totals and writes the summary from them, but it cannot change them. Before the report is saved, `write_report.py` checks that every number in the summary matches a computed value. If one does not, code replaces the summary with a plain list of the totals.
- **Break it:** run `python -m finance_agent --llm garbage --out garbage_report.json`, where every reply is "banana", and show that a report still gets written.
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
