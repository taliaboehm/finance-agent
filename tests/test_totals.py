# Tests for totals.py: is the math right? No LLM here

from datetime import date
from decimal import Decimal
from pathlib import Path

from finance_agent.labels import label_income, split_pending
from finance_agent.load import CARD, Transaction, load_all
from finance_agent.match import merge
from tools.totals import compute_totals, sum_by_category

DATA = Path(__file__).parent.parent / "sample_data" # path to the real CSV files


# Helper: make a fake transaction, so each test only needs an amount and category
def row(amount, category):
    return Transaction(date(2024, 1, 10), "Test row", Decimal(amount), category, CARD)


# Helper: get the real data ready, with labels we typed in instead of the LLM's
def labeled_sample_data():
    """The sample data with the blank rows labeled by hand instead of by the LLM."""
    files = load_all(DATA) # load all 4 files
    label_income(files) # label the income.csv rows
    rows, _ = split_pending(merge(files)) # merge and take out $0 rows. _ means we don't need the flagged list
    by_hand = { # only the labels that change the totals
        "Refund AMAZON.COM": "Shopping",
        "TRANSFER TO SAVINGS": "Transfer",
        "ACH CREDIT PAYROLL ACME CORP": "Income",
        "INTEREST CREDIT": "Income",
    }
    for r in rows: # loop through the rows
        if r.category == "": # if the row has no category
            r.category = by_hand.get(r.description, "Other") # use our label, or Other if it is not in the list above
    return rows


# Test 1: Basic math for all 4 totals
def test_totals_add_income_and_expenses():
    totals = compute_totals([row("1000.00", "Income"), row("-250.10", "Food")]) # one income row and one spending row
    print("\nEarned 1000.00, spent 250.10:", totals)
    assert totals["income"] == Decimal("1000.00") # money earned
    assert totals["expenses"] == Decimal("250.10") # spending is shown as a positive number
    assert totals["net"] == Decimal("749.90") # 1000.00 - 250.10
    assert totals["savings_rate"] == Decimal("0.7499") # 749.90 / 1000.00


# Test 2: A refund lowers spending and is not counted as income
def test_totals_refund_reduces_expenses():
    totals = compute_totals([row("-100.00", "Shopping"), row("30.00", "Shopping")]) # a purchase and a refund
    print("\nSpent 100.00, got 30.00 back:", totals)
    assert totals["income"] == 0 # the refund is not income
    assert totals["expenses"] == Decimal("70.00") # 100.00 - 30.00


# Test 3: Moving money to savings is not spending
def test_totals_ignore_transfers():
    totals = compute_totals([row("1000.00", "Income"), row("-500.00", "Transfer")]) # income and a transfer
    print("\nEarned 1000.00, moved 500.00 to savings:", totals)
    assert totals["expenses"] == 0 # the transfer is not counted as spending
    assert totals["net"] == Decimal("1000.00") # so net is the same as income


# Test 4: No income gives a savings rate of 0 instead of crashing
def test_totals_with_no_income_do_not_divide_by_zero():
    print("\nNo income, spent 20.00:", compute_totals([row("-20.00", "Food")]))
    assert compute_totals([row("-20.00", "Food")])["savings_rate"] == 0 # no income, so it is set to 0


# Test 5: The real data gives the same totals as our report
def test_totals_on_the_sample_data():
    totals = compute_totals(labeled_sample_data()) # run the totals on the real data
    print("\nSample data, blank rows labeled by hand:", totals)
    assert totals["income"] == Decimal("11001.25") # same as report.json
    assert totals["expenses"] == Decimal("3911.30")
    assert totals["net"] == Decimal("7089.95")
    assert totals["savings_rate"] == Decimal("0.6445")


# Test 6: Add up each category, leaving out Income and Transfer
def test_categories_sum_spending_only():
    sums = sum_by_category(
        [
            row("-20.00", "Food"), # 2 food purchases
            row("-5.50", "Food"),
            row("-100.00", "Shopping"), # a purchase and its refund
            row("30.00", "Shopping"),
            row("1000.00", "Income"), # left out, not spending
            row("-500.00", "Transfer"), # left out, not spending
        ]
    )
    print("\nSpending per category:", sums)
    assert sums == {"Food": Decimal("25.50"), "Shopping": Decimal("70.00")} # 20.00 + 5.50 for Food, 100.00 - 30.00 for Shopping


# Test 7: All the categories together should equal total expenses
def test_categories_add_up_to_total_expenses():
    rows = labeled_sample_data() # get the labeled data
    print("\nAll categories added together:", sum(sum_by_category(rows).values()))
    print("Total expenses:", compute_totals(rows)["expenses"])
    assert sum(sum_by_category(rows).values()) == compute_totals(rows)["expenses"] # both ways of adding should match
