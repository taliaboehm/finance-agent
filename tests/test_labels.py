from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from finance_agent.labels import flag_missing_from_bank, flag_transfers, is_valid_label, label_income, split_pending
from finance_agent.load import BANK, CARD, EXPENSES, INCOME, Transaction, load_all
from finance_agent.match import merge

DATA = Path(__file__).parent.parent / "sample_data"


def row(description, amount, category="", source=CARD):
    return Transaction(date(2024, 1, 10), description, Decimal(amount), category, source)


def test_label_income_only_labels_the_income_file():
    files = {
        INCOME: [row("Salary", "3000.00", source=INCOME)],
        EXPENSES: [row("Restaurant", "-42.00", "Food", source=EXPENSES)],
    }
    label_income(files)
    print("\nSalary is now:", files[INCOME][0].category)
    print("Restaurant is still:", files[EXPENSES][0].category)
    assert files[INCOME][0].category == "Income"
    assert files[EXPENSES][0].category == "Food"


def test_split_pending_takes_out_zero_amounts():
    shell = row("SHELL OIL", "-52.18")
    kept, flagged = split_pending([shell, row("PENDING AUTH TARGET", "-0.00")])
    print("\nKept:", kept)
    print("Flagged:", flagged)
    assert kept == [shell]
    assert len(flagged) == 1
    assert flagged[0]["description"] == "PENDING AUTH TARGET"
    assert flagged[0]["reason"]


def test_valid_label_must_be_on_the_list():
    print("\nShell as Transportation:", is_valid_label(row("SHELL OIL", "-52.18"), "Transportation"))
    print("Shell as Gas:", is_valid_label(row("SHELL OIL", "-52.18"), "Gas"))
    assert is_valid_label(row("SHELL OIL", "-52.18"), "Transportation")
    assert not is_valid_label(row("SHELL OIL", "-52.18"), "Gas")


def test_income_label_needs_a_positive_amount():
    print("\nPayroll (+3200.00) as Income:", is_valid_label(row("PAYROLL", "3200.00"), "Income"))
    print("Shell (-52.18) as Income:", is_valid_label(row("SHELL OIL", "-52.18"), "Income"))
    assert is_valid_label(row("PAYROLL", "3200.00"), "Income")
    assert not is_valid_label(row("SHELL OIL", "-52.18"), "Income")


def test_refund_can_have_a_spending_label():
    print("\nAmazon refund (+34.99) as Shopping:", is_valid_label(row("Refund AMAZON.COM", "34.99"), "Shopping"))
    assert is_valid_label(row("Refund AMAZON.COM", "34.99"), "Shopping")


def test_flag_transfers_flags_only_transfers():
    flagged = flag_transfers(
        [row("TRANSFER TO SAVINGS", "-500.00", "Transfer"), row("SHELL OIL", "-52.18", "Transportation")]
    )
    print("\nFlagged:", flagged)
    assert len(flagged) == 1
    assert flagged[0]["description"] == "TRANSFER TO SAVINGS"
    assert flagged[0]["reason"]


def test_sample_data_leaves_19_rows_for_the_llm():
    files = load_all(DATA)
    label_income(files)
    kept, flagged = split_pending(merge(files))
    print("\nKept:", len(kept), "Flagged:", len(flagged))
    print("Blank rows for the LLM:", [r.description for r in kept if r.category == ""])
    assert len(kept) == 47
    assert len(flagged) == 1
    assert sum(r.category == "Income" for r in kept) == 6
    blank = Counter(r.source for r in kept if r.category == "")
    assert blank == {CARD: 19}
    assert all(r.category for r in kept if r.source == BANK)


# Income and expenses with no matching bank row are flagged, but still kept
def test_sample_data_flags_three_rows_missing_from_the_bank():
    flagged = flag_missing_from_bank(merge(load_all(DATA)))
    print("\nFlagged:", flagged)
    names = sorted(flag["description"] for flag in flagged)
    assert names == ["Freelance Work", "Restaurant", "Salary"]
