# Tests for match.py: do duplicates merge, and do different purchases stay separate?

import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from finance_agent.load import BANK, CARD, EXPENSES, INCOME, Transaction, load_all
from finance_agent.match import is_match, merge, save_merged, words

DATA = Path(__file__).parent.parent / "sample_data" # path to the real CSV files


# Helper: make a fake transaction in January 2024, so each test only needs a day, description and amount
def row(day, description, amount, category="", source=EXPENSES):
    return Transaction(date(2024, 1, day), description, Decimal(amount), category, source)


# Test 1: Only words with 3 or more letters are kept, in upper case
def test_words_ignores_case_digits_and_punctuation():
    print("\nSQ *Blue Bottle #42 ->", words("SQ *Blue Bottle #42"))
    assert words("SQ *Blue Bottle #42") == {"BLUE", "BOTTLE"} # "SQ" is too short, and the symbols and numbers are ignored


# Test 2: The bank date can be 0 to 3 days later, but not more and not earlier
def test_match_allows_bank_date_up_to_three_days_later():
    bank = row(10, "Grocery Store", "-20.00", source=BANK) # bank row on January 10
    print("\nSame day:", is_match(row(10, "Grocery Store", "-20.00"), bank))
    print("Bank 3 days later:", is_match(row(7, "Grocery Store", "-20.00"), bank))
    print("Bank 4 days later:", is_match(row(6, "Grocery Store", "-20.00"), bank))
    print("Bank 1 day earlier:", is_match(row(11, "Grocery Store", "-20.00"), bank))
    assert is_match(row(10, "Grocery Store", "-20.00"), bank) # same day, so it matches
    assert is_match(row(7, "Grocery Store", "-20.00"), bank) # bank is 3 days later, so it matches
    assert not is_match(row(6, "Grocery Store", "-20.00"), bank) # bank is 4 days later, too far
    assert not is_match(row(11, "Grocery Store", "-20.00"), bank) # bank is 1 day earlier, so no match


# Test 3: A close date is not enough, the amount and a word have to match too
def test_match_needs_same_amount_and_a_shared_word():
    bank = row(10, "Home Depot", "-156.78", source=BANK) # bank row to compare with
    print("\nHome Depot, one cent different:", is_match(row(10, "Home Depot", "-156.79"), bank))
    print("Costco and Home Depot, same amount:", is_match(row(10, "COSTCO WHSE #0421", "-156.78"), bank))
    assert not is_match(row(10, "Home Depot", "-156.79"), bank) # 1 cent different, so no match
    assert not is_match(row(10, "COSTCO WHSE #0421", "-156.78"), bank) # same amount but no shared word, so no match


# Test 4: 2 copies become 1, and the bank row gets the category
def test_merge_takes_category_from_the_matching_row():
    bank = row(2, "Grocery Store", "-120.50", source=BANK) # bank row with no category
    expense = row(1, "Grocery Store", "-120.50", "Food") # same purchase a day earlier, labeled Food
    merged = merge({BANK: [bank], EXPENSES: [expense]}) # run the merge
    print("\n2 rows in,", len(merged), "out:", merged)
    assert len(merged) == 1 # only 1 row is left
    assert merged[0].date == date(2024, 1, 2) # it kept the bank's date
    assert merged[0].category == "Food" # it copied the category from expenses


# Test 5: If 2 rows could match, only the closest date is merged and the other is kept
def test_bank_row_absorbs_only_the_closest_row_from_a_file():
    bank = row(10, "Coffee Shop", "-4.50", source=BANK) # bank row on January 10
    far = row(8, "Coffee Shop", "-4.50") # 2 days before
    near = row(10, "Coffee Shop", "-4.50") # same day, so this one is closest
    merged = merge({BANK: [bank], EXPENSES: [far, near]}) # merge the bank row with both
    print("\n3 rows in,", len(merged), "out:", merged)
    assert sorted(r.date.day for r in merged) == [8, 10] # January 8 is kept, and January 10 is the merged bank row
    assert Counter(r.source for r in merged) == {BANK: 1, EXPENSES: 1} # 1 row from each file is left


# Test 6: Merge the real data and count what is left from each file
def test_merge_on_the_sample_data():
    merged = merge(load_all(DATA)) # load all 4 files and merge them
    print("\n69 rows in,", len(merged), "out:", Counter(r.source for r in merged))
    assert Counter(r.source for r in merged) == {BANK: 18, EXPENSES: 1, INCOME: 2, CARD: 27} # 48 rows in total
    assert sum(r.description.startswith("WHOLEFDS") for r in merged) == 2 # both Whole Foods charges are kept


# Test 7: Check the merged.csv file
# merged.csv has one line per merged row and lists every file it was found in
def test_save_merged_shows_the_duplicates(tmp_path):
    path = tmp_path / "merged.csv" # temporary place to save the file
    save_merged(merge(load_all(DATA)), path) # load, merge and save
    with open(path, newline="") as f: # open the saved file
        lines = list(csv.DictReader(f)) # read each line into a dict
    print("\nTimes found:", Counter(line["times_found"] for line in lines))
    assert len(lines) == 48 # one line for each merged row
    assert sum(int(line["times_found"]) for line in lines) == 69 # all 69 original rows are accounted for
