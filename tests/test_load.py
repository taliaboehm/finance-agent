from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from finance_agent.load import BANK, CARD, EXPENSES, INCOME, load_all, load_file, parse_date

DATA = Path(__file__).parent.parent / "sample_data"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("2024-01-02", date(2024, 1, 2)),
        ("2024-1-6", date(2024, 1, 6)),
        ("01/03/2024", date(2024, 1, 3)),  # month first
    ],
)
def test_parse_date_accepts_each_format(text, expected):
    print("\nIn the CSV:", text, "-> after parse_date:", parse_date(text))
    assert parse_date(text) == expected


def test_parse_date_rejects_unknown_format():
    print("\n'Jan 3 2024' is not an accepted format, so this should give a ValueError")
    with pytest.raises(ValueError):
        parse_date("Jan 3 2024")


def test_load_file_reads_a_messy_row():
    shell = load_file(DATA / CARD)[1]
    print("\nLoaded row:", shell)
    assert shell.date == date(2024, 1, 3)
    assert shell.description == "SHELL OIL 5748291"
    assert shell.amount == Decimal("-52.18")
    assert isinstance(shell.amount, Decimal)
    assert shell.category == ""
    assert shell.source == CARD


def test_load_file_handles_a_file_with_no_category_column():
    print("\nFirst bank row:", load_file(DATA / BANK)[0])
    assert all(row.category == "" for row in load_file(DATA / BANK))


def test_load_all_reads_every_row():
    counts = {name: len(rows) for name, rows in load_all(DATA).items()}
    print("\nRows in each file:", counts)
    assert counts == {BANK: 18, EXPENSES: 15, INCOME: 6, CARD: 30}
