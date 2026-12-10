# Tests for labels.py: labeling income, checking LLM labels and flagging rows

from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from finance_agent.labels import flag_missing_from_bank, flag_transfers, is_valid_label, label_income, split_pending
from finance_agent.load import BANK, CARD, EXPENSES, INCOME, Transaction, load_all
from finance_agent.match import merge

DATA = Path(__file__).parent.parent / "sample_data" # path to the real CSV files


# Helper: make a fake transaction, so each test only needs a description and amount
def row(description, amount, category="", source=CARD):
    return Transaction(date(2024, 1, 10), description, Decimal(amount), category, source)


# Test 1: Only income.csv rows get labeled as Income
def test_label_income_only_labels_the_income_file():
    files = { # one fake row in each file
        INCOME: [row("Salary", "3000.00", source=INCOME)],
        EXPENSES: [row("Restaurant", "-42.00", "Food", source=EXPENSES)],
    }
    label_income(files) # run the function we are testing
    print("\nSalary is now:", files[INCOME][0].category)
    print("Restaurant is still:", files[EXPENSES][0].category)
    assert files[INCOME][0].category == "Income" # salary is from income.csv, so it gets labeled
    assert files[EXPENSES][0].category == "Food" # restaurant is not income, so its label stays the same


# Test 2: $0 rows are taken out and flagged
def test_split_pending_takes_out_zero_amounts():
    shell = row("SHELL OIL", "-52.18") # normal purchase, should be kept
    kept, flagged = split_pending([shell, row("PENDING AUTH TARGET", "-0.00")]) # run it with one normal row and one $0 row
    print("\nKept:", kept)
    print("Flagged:", flagged)
    assert kept == [shell] # only Shell is kept
    assert len(flagged) == 1 # only 1 row is flagged
    assert flagged[0]["description"] == "PENDING AUTH TARGET" # and it is the pending one
    assert flagged[0]["reason"] # check that the reason is not empty


# Test 3: The LLM can only use labels from our list
def test_valid_label_must_be_on_the_list():
    print("\nShell as Transportation:", is_valid_label(row("SHELL OIL", "-52.18"), "Transportation"))
    print("Shell as Gas:", is_valid_label(row("SHELL OIL", "-52.18"), "Gas"))
    assert is_valid_label(row("SHELL OIL", "-52.18"), "Transportation") # on the list, so it is valid
    assert not is_valid_label(row("SHELL OIL", "-52.18"), "Gas") # "Gas" is not on the list, so it is rejected


# Test 4: Money going out can't be labeled Income
def test_income_label_needs_a_positive_amount():
    print("\nPayroll (+3200.00) as Income:", is_valid_label(row("PAYROLL", "3200.00"), "Income"))
    print("Shell (-52.18) as Income:", is_valid_label(row("SHELL OIL", "-52.18"), "Income"))
    assert is_valid_label(row("PAYROLL", "3200.00"), "Income") # positive amount, so Income is ok
    assert not is_valid_label(row("SHELL OIL", "-52.18"), "Income") # negative amount, so Income is rejected


# Test 5: A refund is positive, but it can still have a spending label like Shopping
def test_refund_can_have_a_spending_label():
    print("\nAmazon refund (+34.99) as Shopping:", is_valid_label(row("Refund AMAZON.COM", "34.99"), "Shopping"))
    assert is_valid_label(row("Refund AMAZON.COM", "34.99"), "Shopping") # Shopping is allowed for a refund


# Test 6: Only transfers get flagged, not normal spending
def test_flag_transfers_flags_only_transfers():
    flagged = flag_transfers(
        [row("TRANSFER TO SAVINGS", "-500.00", "Transfer"), row("SHELL OIL", "-52.18", "Transportation")] # one transfer and one normal purchase
    )
    print("\nFlagged:", flagged)
    assert len(flagged) == 1 # only 1 row is flagged
    assert flagged[0]["description"] == "TRANSFER TO SAVINGS" # and it is the transfer
    assert flagged[0]["reason"] # check that the reason is not empty


# Test 7: Run the real data through and count what is left for the LLM
def test_sample_data_leaves_19_rows_for_the_llm():
    files = load_all(DATA) # load all 4 files
    label_income(files) # label the income.csv rows
    kept, flagged = split_pending(merge(files)) # merge duplicates, then take out $0 rows
    print("\nKept:", len(kept), "Flagged:", len(flagged))
    print("Blank rows for the LLM:", [r.description for r in kept if r.category == ""])
    assert len(kept) == 47 # 48 merged rows minus the pending one
    assert len(flagged) == 1 # the pending row
    assert sum(r.category == "Income" for r in kept) == 6 # 4 bank rows + 2 income.csv rows that are not in the bank
    blank = Counter(r.source for r in kept if r.category == "") # count the blank rows in each file
    assert blank == {CARD: 19} # all 19 blank rows are from the card file
    assert all(r.category for r in kept if r.source == BANK) # every bank row got a category from its match


# Test 8: Find the rows that are missing from the bank
# Income and expenses with no matching bank row are flagged, but still kept
def test_sample_data_flags_three_rows_missing_from_the_bank():
    flagged = flag_missing_from_bank(merge(load_all(DATA))) # load, merge, then flag
    print("\nFlagged:", flagged)
    names = sorted(flag["description"] for flag in flagged) # get the names in alphabetical order
    assert names == ["Freelance Work", "Restaurant", "Salary"] # the 3 rows we expect
