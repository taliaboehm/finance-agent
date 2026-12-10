
"""Tool: write report.json."""

import json
import re
from pathlib import Path

from finance_agent.labels import flag_transfers
from finance_agent.llm import LLMError
from finance_agent.load import Transaction
from tools.totals import compute_totals, sum_by_category


SUMMARY_PROMPT = """Write a professional summary of this person's month in 3 short sentences.
Talk to the person as "you". Use only the facts below and copy the numbers exactly.
Do not calculate anything. Reply with only the summary.
Facts: """

# Step 1: Put everything together and save it
def write_report(transactions: list[Transaction], flagged: list[dict], path: Path, llm) -> str:
    """Write report.json and say that it's done."""
    totals = compute_totals(transactions) #call compute_totals from tools/totals.py
    by_category = sum_by_category(transactions) # call sum_by_category to get spending per category 

    rows = [] 
    for row in transactions: # turn transaction data into dict. adding 4 fields: date, desc, amt, and category
        rows.append({
            "date": str(row.date),
            "description": row.description,
            "amount": row.amount,
            "category": row.category,
        })

    # structure the 5 sections of the report
    report = {
        "totals": totals,
        "by_category": by_category,
        "flagged": flagged + flag_transfers(transactions),
        "transactions": rows,
        "summary": write_summary(totals, by_category, llm),
    }
    text = json.dumps(report, indent=2, default=float) # turn into JSON and store as Float (JSON cant do Decimals)
    path.write_text(text) # save the file

    # show the results in the terminal
    print("\nSpending by category:")
    for category, amount in by_category.items():
        print(f"   {category}: ${amount:,.2f}")
    print("\nFlagged for review:")
    for flag in report["flagged"]:
        print(f"   {flag['description']}: {flag['reason']}")
    print(f"\nSummary: {report['summary']}")
    print(f"Saved to {path}\n")
    return "Report written."


 # Step 2: Have the LLM write the summary, and check its numbers
def write_summary(totals: dict, by_category: dict, llm) -> str:
    """Return the LLM's summary, or the plain facts if it fails or has a wrong number."""
    facts = list_facts(totals, by_category) # get list from step 3
    try:
        summary = llm.complete(SUMMARY_PROMPT + facts) # ask Llama for the summary, it carries on with no text if it cant be reached
    except LLMError:
        summary = ""

    allowed = re.findall(r"\d[\d,.]*\d|\d", facts) # find all the numbers from our facts
    used = re.findall(r"\d[\d,.]*\d|\d", summary) # get every number Llama wrote 
    valid = len(used) > 0 # Llama must use at least one number and it must match ours 
    for number in used: 
        if number not in allowed: 
            valid = False

    if not valid:
        summary = facts
    return summary


  # Step 3: List the facts for the LLM
def list_facts(totals: dict, by_category: dict) -> str:
    """Return the totals and the spending per category as text."""
    percent = totals["savings_rate"] * 100 # turn percent from decimal to percent 
    facts = f"Income: ${totals['income']:,.2f}. " # add each total, formallted as money to 2 decimal places
    facts += f"Expenses: ${totals['expenses']:,.2f}. " # expenses
    facts += f"Net: ${totals['net']:,.2f}. "  # net spend
    facts += f"Savings rate: {percent:.2f}%. " # savings rate 
    facts += "Spending by category, largest first:" # categorical spending 

    for category in sorted(by_category, key=by_category.get, reverse=True):
        facts += f" {category} ${by_category[category]:,.2f}."
    return facts