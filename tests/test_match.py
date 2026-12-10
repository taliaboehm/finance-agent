import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from finance_agent.load import BANK, CARD, EXPENSES, INCOME, Transaction, load_all
from finance_agent.match import is_match, merge, save_merged, words

DATA = Path(__file__).parent.parent / "sample_data"


def row(day, description, amount, category="", source=EXPENSES):
    return Transaction(date(2024, 1, day), description, Decimal(amount), category, source)


def test_words_ignores_case_digits_and_punctuation():
    print("\nSQ *Blue Bottle #42 ->", words("SQ *Blue Bottle #42"))
    assert words("SQ *Blue Bottle #42") == {"BLUE", "BOTTLE"}


def test_match_allows_bank_date_up_to_three_days_later():
    bank = row(10, "Grocery Store", "-20.00", source=BANK)
    print("\nSame day:", is_match(row(10, "Grocery Store", "-20.00"), bank))
    print("Bank 3 days later:", is_match(row(7, "Grocery Store", "-20.00"), bank))
    print("Bank 4 days later:", is_match(row(6, "Grocery Store", "-20.00"), bank))
    print("Bank 1 day earlier:", is_match(row(11, "Grocery Store", "-20.00"), bank))
    assert is_match(row(10, "Grocery Store", "-20.00"), bank)
    assert is_match(row(7, "Grocery Store", "-20.00"), bank)
    assert not is_match(row(6, "Grocery Store", "-20.00"), bank)
    assert not is_match(row(11, "Grocery Store", "-20.00"), bank)


def test_match_needs_same_amount_and_a_shared_word():
    bank = row(10, "Home Depot", "-156.78", source=BANK)
    print("\nHome Depot, one cent different:", is_match(row(10, "Home Depot", "-156.79"), bank))
    print("Costco and Home Depot, same amount:", is_match(row(10, "COSTCO WHSE #0421", "-156.78"), bank))
    assert not is_match(row(10, "Home Depot", "-156.79"), bank)
    assert not is_match(row(10, "COSTCO WHSE #0421", "-156.78"), bank)


def test_merge_takes_category_from_the_matching_row():
    bank = row(2, "Grocery Store", "-120.50", source=BANK)
    expense = row(1, "Grocery Store", "-120.50", "Food")
    merged = merge({BANK: [bank], EXPENSES: [expense]})
    print("\n2 rows in,", len(merged), "out:", merged)
    assert len(merged) == 1
    assert merged[0].date == date(2024, 1, 2)
    assert merged[0].category == "Food"


def test_bank_row_absorbs_only_the_closest_row_from_a_file():
    bank = row(10, "Coffee Shop", "-4.50", source=BANK)
    far = row(8, "Coffee Shop", "-4.50")
    near = row(10, "Coffee Shop", "-4.50")
    merged = merge({BANK: [bank], EXPENSES: [far, near]})
    print("\n3 rows in,", len(merged), "out:", merged)
    assert sorted(r.date.day for r in merged) == [8, 10]
    assert Counter(r.source for r in merged) == {BANK: 1, EXPENSES: 1}


def test_merge_on_the_sample_data():
    merged = merge(load_all(DATA))
    print("\n69 rows in,", len(merged), "out:", Counter(r.source for r in merged))
    assert Counter(r.source for r in merged) == {BANK: 18, EXPENSES: 1, INCOME: 2, CARD: 27}
    assert sum(r.description.startswith("WHOLEFDS") for r in merged) == 2


# merged.csv has one line per merged row and lists every file it was found in
def test_save_merged_shows_the_duplicates(tmp_path):
    path = tmp_path / "merged.csv"
    save_merged(merge(load_all(DATA)), path)
    with open(path, newline="") as f:
        lines = list(csv.DictReader(f))
    print("\nTimes found:", Counter(line["times_found"] for line in lines))
    assert len(lines) == 48
    assert sum(int(line["times_found"]) for line in lines) == 69
