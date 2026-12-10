"""Read the four CSV files into one common shape. No LLM here."""

import csv
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

BANK = "bank_statement.csv"
EXPENSES = "expenses.csv"
INCOME = "income.csv"
CARD = "transactions_uncategorized.csv"
FILES = [BANK, EXPENSES, INCOME, CARD]

# The CSVs have three date styles, and these two formats read all of them:
#   %Y-%m-%d reads 2024-01-02 and 2024-1-6 (the leading zero is optional)
#   %m/%d/%Y reads 01/03/2024 (month first, so January 3)
DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y"] # can easily add other date formats to this list 


@dataclass
class Transaction:
    date: date
    description: str
    amount: Decimal
    category: str  # "" means no category yet
    source: str  # the file the row came from
    duplicates: list = field(default_factory=list)  # matching rows from other files, added by merge


# Step 1: Go through the four files
def load_all(data_dir: Path) -> dict[str, list[Transaction]]:
    """Read all four files. Return {file name: its transactions}."""
    files = {} # create empty dict. 
    for name in FILES: # loop through the files
        path = data_dir / name # create path (ie. sample_data/income.csv)
        files[name] = load_file(path) # read file and store rows in vars
    return files # return all 4 files


# Step 2: Turn each row of a file into a Transaction
def load_file(path: Path) -> list[Transaction]:
    """Read one CSV file into a list of Transactions."""
    transactions = [] # empty list for transaction data
    with open(path, newline="", encoding="utf-8-sig") as f: #read the csv files
        for row in csv.DictReader(f):
            transactions.append(
                Transaction(
                    date=parse_date(row["Date"]), # call parse_date function to format date into DateTIme
                    description=row["Description"].strip(), #remove leading and trailing spaces
                    amount=Decimal(row["Amount"]), # read as exact decimal
                    category=(row.get("Category") or "").strip(), # get category or empty value
                    source=path.name, #record which file the row is from 
                )
            )
    return transactions


# Step 3: Put each date into one format
def parse_date(text: str) -> date:
    """Turn a date in any accepted format into a date. Raise ValueError if none fit."""
    for fmt in DATE_FORMATS: # Loop through our expected date formats 
        try:
            return datetime.strptime(text.strip(), fmt).date() # retun dates in dateTime format (2024-01-06)
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date: {text!r}")
