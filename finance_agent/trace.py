"""Follow one transaction from CSV to report: python -m finance_agent.trace "SHELL OIL" """

import contextlib
import io
import json
import sys
from pathlib import Path

from finance_agent.labels import label_income, split_pending
from finance_agent.llm import ReplayLLM
from finance_agent.load import FILES, load_all
from finance_agent.match import merge
from tools.categorize import build_prompt, categorize_batch, read_reply
from tools.totals import compute_totals, sum_by_category

DATA = Path("sample_data")


# Print the rows that have the search text, or "No change" if the step did nothing to them
def show(rows, text, before):
    lines = []
    for row in rows:
        if text in row.description.upper():
            lines.append(f"   {row.date} | {row.description} | {row.amount} | category: {row.category or '(blank)'}")
    if lines == before:
        print("   No change to this transaction")
    elif lines == []:
        print("   Taken out of the transactions")
    else:
        print("\n".join(lines))
    return lines


def trace(text):
    text = text.upper()

    print("\nRAW CSV")
    for name in FILES:
        for line in (DATA / name).read_text(encoding="utf-8-sig").splitlines():
            if text in line.upper():
                print(f"   {name}: {line}")

    print("\nSTEP 1: load_all (load.py) reads the date and amount")
    files = load_all(DATA)
    all_rows = []
    for rows in files.values():
        all_rows.extend(rows)
    lines = show(all_rows, text, None)

    print("\nSTEP 2: label_income (labels.py) labels rows as Income, only if they are in income.csv")
    label_income(files)
    lines = show(all_rows, text, lines)

    print("\nSTEP 3: merge (match.py) combines duplicates across files")
    merged = merge(files)
    lines = show(merged, text, lines)

    print("\nSTEP 4: split_pending (labels.py) takes out rows with a zero amount")
    transactions, flagged = split_pending(merged)
    lines = show(transactions, text, lines)

    print("\nSTEP 5: categorize_batch (categorize.py) asks the LLM to label blank rows")
    llm = ReplayLLM(Path("recording.json"))
    blank = []
    for row in transactions:
        if row.category == "":
            blank.append(row)
    prompt = build_prompt(blank)
    answers = read_reply(llm.complete(prompt))
    for line in prompt.splitlines():
        if text in line.upper() and "|" in line:
            number = line.split(".")[0]
            print(f"   Sent to LLM: {line}")
            print(f"   LLM replied: {answers.get(number)}")
    with contextlib.redirect_stdout(io.StringIO()): # hide the labels for the other rows
        categorize_batch(transactions, llm)
    show(transactions, text, lines)

    print("\nSTEP 6: compute_totals and sum_by_category (totals.py) add it up in code")
    by_category = sum_by_category(transactions)
    for row in transactions:
        if text in row.description.upper() and row.category in by_category:
            print(f"   {row.amount} is part of {row.category}: ${by_category[row.category]:,.2f}")
    totals = compute_totals(transactions)
    print(f"   Total income ${totals['income']:,.2f}, total expenses ${totals['expenses']:,.2f}")

    print("\nSTEP 7: write_report (write_report.py) saved it in report.json")
    report = json.loads(Path("report.json").read_text())
    for row in report["transactions"] + report["flagged"]:
        if text in row["description"].upper():
            print(f"   {row}")
    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print('Usage: python -m finance_agent.trace "SHELL OIL"')
        sys.exit(1)
    trace(sys.argv[1])
