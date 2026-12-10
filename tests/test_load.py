# Tests for load.py: are dates, amounts and rows read correctly?

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from finance_agent.load import BANK, CARD, EXPENSES, INCOME, load_all, load_file, parse_date

DATA = Path(__file__).parent.parent / "sample_data" # path to the real CSV files


# Test 1: All 3 date styles work. parametrize runs the same test once for each line in the list
@pytest.mark.parametrize(
    "text, expected", # text is the date in the CSV, expected is the right answer
    [
        ("2024-01-02", date(2024, 1, 2)), # standard format
        ("2024-1-6", date(2024, 1, 6)), # no leading zeros
        ("01/03/2024", date(2024, 1, 3)),  # month first
    ],
)
def test_parse_date_accepts_each_format(text, expected):
    print("\nIn the CSV:", text, "-> after parse_date:", parse_date(text))
    assert parse_date(text) == expected # did we get the right date?


# Test 2: An unknown date gives an error instead of a guess
def test_parse_date_rejects_unknown_format():
    print("\n'Jan 3 2024' is not an accepted format, so this should give a ValueError")
    with pytest.raises(ValueError): # the test passes only if this error happens
        parse_date("Jan 3 2024")


# Test 3: Read the messy Shell row and check every field
def test_load_file_reads_a_messy_row():
    shell = load_file(DATA / CARD)[1] # [1] is the 2nd row in the card file, because counting starts at 0
    print("\nLoaded row:", shell)
    assert shell.date == date(2024, 1, 3) # 01/03/2024 was read as January 3
    assert shell.description == "SHELL OIL 5748291" # description did not change
    assert shell.amount == Decimal("-52.18") # amount is exact and still negative
    assert isinstance(shell.amount, Decimal) # check it is a Decimal, not a float
    assert shell.category == "" # no category yet
    assert shell.source == CARD # remembers which file it came from


# Test 4: The bank file has no Category column, so every category should be blank
def test_load_file_handles_a_file_with_no_category_column():
    print("\nFirst bank row:", load_file(DATA / BANK)[0])
    assert all(row.category == "" for row in load_file(DATA / BANK)) # check every row in the bank file


# Test 5: No rows get lost when we load all 4 files
def test_load_all_reads_every_row():
    counts = {name: len(rows) for name, rows in load_all(DATA).items()} # count the rows in each file
    print("\nRows in each file:", counts)
    assert counts == {BANK: 18, EXPENSES: 15, INCOME: 6, CARD: 30} # 69 rows in total
