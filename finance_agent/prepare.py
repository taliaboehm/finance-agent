"""Get the data ready for the agent. No LLM here."""

from pathlib import Path

from finance_agent.labels import label_income, split_pending
from finance_agent.load import Transaction, load_all
from finance_agent.match import merge

# Load, label income, merge, then take out zero amounts
def prepare(data_dir: Path) -> tuple[list[Transaction], list[dict]]:
    """Return the cleaned transactions and the flagged rows."""

    # Step 1: load.py
    files = load_all(data_dir) # real all 4 files
    for name, rows in files.items():
        print(f"Loaded {name}: {len(rows)} rows")

    # Step 2: labels.py
    label_income(files) # label the income.csv rows as "Income"

    # Step 3: match.py
    merged = merge(files) # combines all files and drops duplicates
    print(f"After removing duplicates: {len(merged)} rows")

    # Step 4: labels.py
    transactions, flagged = split_pending(merged) # take out zero amount rows and flag them
    print(f"Ready for the agent: {len(transactions)} rows, {len(flagged)} flagged\n")

    return transactions, flagged # give back both lists, ready for the agent