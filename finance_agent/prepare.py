"""Get the data ready for the agent. No LLM here."""

from pathlib import Path

from finance_agent.labels import flag_missing_from_bank, label_income, split_pending
from finance_agent.load import Transaction, load_all
from finance_agent.match import merge, save_merged

# Load, label income, merge, then take out zero amounts
def prepare(data_dir: Path, merged_path: Path | None = None) -> tuple[list[Transaction], list[dict]]:
    """Return the cleaned transactions and the flagged rows."""

    # Step 1: load.py
    print("\nPREPARE 1 of 4 (load.py): read and clean the files")
    files = load_all(data_dir) # real all 4 files
    for name, rows in files.items():
        print(f"   {name}: {len(rows)} rows")

    # Step 2: labels.py
    print("\nPREPARE 2 of 4 (labels.py): label the income.csv rows as Income")
    label_income(files) # label the income.csv rows as "Income"

    # Step 3: match.py
    print("\nPREPARE 3 of 4 (match.py): merge duplicates")
    merged = merge(files) # combines all files and drops duplicates
    for row in merged: # show each row that was found in more than one file
        if row.duplicates:
            names = [row.source]
            for duplicate in row.duplicates:
                names.append(duplicate.source)
            print(f"   {row.description} {row.amount}: {len(names)} copies -> 1 ({', '.join(names)})")
    print(f"   Rows after merging: {len(merged)}")
    if merged_path: # save the merged rows before the LLM labels anything
        save_merged(merged, merged_path)
        print(f"   Saved to {merged_path}")

    # Step 4: labels.py
    print("\nPREPARE 4 of 4 (labels.py): flag rows to check")
    transactions, flagged = split_pending(merged) # take out zero amount rows and flag them
    flagged += flag_missing_from_bank(transactions) # also flag income and expenses the bank does not have
    for flag in flagged:
        print(f"   {flag['description']}: {flag['reason']}")
    print(f"   Ready for the agent: {len(transactions)} rows, {len(flagged)} flagged")

    return transactions, flagged # give back both lists, ready for the agent