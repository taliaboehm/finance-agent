from datetime import date
from decimal import Decimal
from pathlib import Path

from finance_agent.labels import label_income, split_pending
from finance_agent.load import CARD, Transaction, load_all
from finance_agent.match import merge
from tools.totals import compute_totals, sum_by_category

DATA = Path(__file__).parent.parent / "sample_data"


def row(amount, category):
    return Transaction(date(2024, 1, 10), "Test row", Decimal(amount), category, CARD)


def labeled_sample_data():
    """The sample data with the blank rows labeled by hand instead of by the LLM."""
    files = load_all(DATA)
    label_income(files)
    rows, _ = split_pending(merge(files))
    by_hand = {
        "Refund AMAZON.COM": "Shopping",
        "TRANSFER TO SAVINGS": "Transfer",
        "ACH CREDIT PAYROLL ACME CORP": "Income",
        "INTEREST CREDIT": "Income",
    }
    for r in rows:
        if r.category == "":
            r.category = by_hand.get(r.description, "Other")
    return rows


def test_totals_add_income_and_expenses():
    totals = compute_totals([row("1000.00", "Income"), row("-250.10", "Food")])
    print("\nEarned 1000.00, spent 250.10:", totals)
    assert totals["income"] == Decimal("1000.00")
    assert totals["expenses"] == Decimal("250.10")
    assert totals["net"] == Decimal("749.90")
    assert totals["savings_rate"] == Decimal("0.7499")


def test_totals_refund_reduces_expenses():
    totals = compute_totals([row("-100.00", "Shopping"), row("30.00", "Shopping")])
    print("\nSpent 100.00, got 30.00 back:", totals)
    assert totals["income"] == 0
    assert totals["expenses"] == Decimal("70.00")


def test_totals_ignore_transfers():
    totals = compute_totals([row("1000.00", "Income"), row("-500.00", "Transfer")])
    print("\nEarned 1000.00, moved 500.00 to savings:", totals)
    assert totals["expenses"] == 0
    assert totals["net"] == Decimal("1000.00")


def test_totals_with_no_income_do_not_divide_by_zero():
    print("\nNo income, spent 20.00:", compute_totals([row("-20.00", "Food")]))
    assert compute_totals([row("-20.00", "Food")])["savings_rate"] == 0


def test_totals_on_the_sample_data():
    totals = compute_totals(labeled_sample_data())
    print("\nSample data, blank rows labeled by hand:", totals)
    assert totals["income"] == Decimal("11001.25")
    assert totals["expenses"] == Decimal("3911.30")
    assert totals["net"] == Decimal("7089.95")
    assert totals["savings_rate"] == Decimal("0.6445")


def test_categories_sum_spending_only():
    sums = sum_by_category(
        [
            row("-20.00", "Food"),
            row("-5.50", "Food"),
            row("-100.00", "Shopping"),
            row("30.00", "Shopping"),
            row("1000.00", "Income"),
            row("-500.00", "Transfer"),
        ]
    )
    print("\nSpending per category:", sums)
    assert sums == {"Food": Decimal("25.50"), "Shopping": Decimal("70.00")}


def test_categories_add_up_to_total_expenses():
    rows = labeled_sample_data()
    print("\nAll categories added together:", sum(sum_by_category(rows).values()))
    print("Total expenses:", compute_totals(rows)["expenses"])
    assert sum(sum_by_category(rows).values()) == compute_totals(rows)["expenses"]
