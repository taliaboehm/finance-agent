"""Label what the files already tell us, and check what the LLM suggests."""

from finance_agent.load import INCOME, Transaction
from finance_agent.match import words

INCOME_LABEL = "Income"
TRANSFER_LABEL = "Transfer"
REFUND_WORDS = {"REFUND", "RETURN", "REVERSAL"}

# The only labels the LLM may choose from.
ALLOWED_LABELS = [
    "Food",
    "Transportation",
    "Shopping",
    "Entertainment",
    "Healthcare",
    "Health",
    "Home",
    "Housing",
    "Insurance",
    "Utilities",
    INCOME_LABEL,
    TRANSFER_LABEL,
    "Other",
]


# Step 1: Label the income.csv rows (runs before merge)
def label_income(files: dict[str, list[Transaction]]) -> None:
    """Label every income.csv row as Income. Run before merge, which copies it to the bank rows."""
    for row in files[INCOME]: # loop through income files
        row.category = INCOME_LABEL # set category to "income"


# Step 2: Take out zero-amount rows (runs after merge)
def split_pending(transactions: list[Transaction]) -> tuple[list[Transaction], list[dict]]:
    """Return the rows to keep, and a flag for each zero-amount row taken out."""
    kept = [] # empty list for "real" transactions
    flagged = [] # empty list for rows that are suspicious/ need review
    for row in transactions: # go through the merged transactions
        if row.amount == 0: # if amount is zero, label as pending / not charged yet
            flag = {"description": row.description, "reason": "Zero amount, not charged yet"}
            flagged.append(flag)
        else:
            kept.append(row) # if non-zero value, otherwise keep
    return kept, flagged #return kept and flagged transactions


# Step 3: Check each label the LLM suggests
def is_valid_label(transaction: Transaction, label: str) -> bool:
    """Check an LLM label: it must be on the list, and Income needs a positive amount."""

    valid = label in ALLOWED_LABELS # if label is allowed from our list , mark as Valid 
    if label == INCOME_LABEL and transaction.amount < 0: # if LLM label is "Income", but the charge is negative: mark as NOT valid (False)
        valid = False
    if label == INCOME_LABEL and words(transaction.description) & REFUND_WORDS: # check if the LLM labeled refunds as "Income"
        valid = False # reject label for refunds labeled as Income
    return valid # return True or False for the label (Valid == True)


# Step 4: Flag transfers for a person to check
def flag_transfers(transactions: list[Transaction]) -> list[dict]:
    """Return a flag for each Transfer row, so a person can check it."""
    
    flagged = [] # empty list for transfers
    for row in transactions: # loop through transactions
        if row.category == TRANSFER_LABEL: # is it labeled "Transfer"?
            flag = {"description": row.description, "reason": "Labeled Transfer, not counted as spending"} # if labeled "Transfer", flag it and add a label
            flagged.append(flag) # add note to flagged list
    return flagged # return all flagged transfers
