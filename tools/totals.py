"""Add up the money. All math happens here, in code. The LLM never supplies a number."""

from decimal import Decimal

from finance_agent.labels import INCOME_LABEL, TRANSFER_LABEL
from finance_agent.load import Transaction


# Step 1: Add up income, expenses, net and savings rate
def compute_totals(transactions: list[Transaction]) -> dict[str, Decimal]:
    """Return income, expenses (as a positive number), net and savings_rate."""
    income = Decimal("0") # start at 0
    expenses = Decimal("0")
    for row in transactions: # loop through transactions
        if row.category == INCOME_LABEL: # is labeled as Income?
            income += row.amount            # if labeled as income, add to income total. 
        elif row.category != TRANSFER_LABEL: # If not Income or Transfer, this counts as Expense (spending)
            expenses -= row.amount              # spending is neg. in data. Here we reverse to pos. so we can total the expenses

    net = income - expenses # net = income - expenses 
    savings_rate = Decimal("0") # if there is no Income, set savings rate to zero so function doesnt crash (cant divide by 0)
    if income > 0: # if income is positive,
        savings_rate = round(net / income, 4) # calculate savings rate to nearest 4 decimals. 

    return {"income": income, "expenses": expenses, "net": net, "savings_rate": savings_rate}


# Step 2: Add up spending in each category
def sum_by_category(transactions: list[Transaction]) -> dict[str, Decimal]:
    """Return spending per category. Income and Transfer are left out."""
    
    sums = {} # empty dict to store values
    for row in transactions:
        if row.category != INCOME_LABEL and row.category != TRANSFER_LABEL: # If not income or transfer, this is "Spending"
            if row.category not in sums: #if this a new category?
                sums[row.category] = Decimal("0") # If new category, start at 0
            sums[row.category] -= row.amount # add to the spending for that label. Subtracting the neg. adds to the spending category
    return sums
