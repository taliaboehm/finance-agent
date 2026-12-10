"""Tool: ask the LLM to label the blank transactions."""

from finance_agent.labels import ALLOWED_LABELS, is_valid_label # import the Label list the LLM can choose from
from finance_agent.load import Transaction
import json


# LLM Prompt

# Label refunds as the store type, not as Income (this error came up)
# do not count sending or withdrawing money (ie. Zelle) as a transfer 

INSTRUCTIONS = """Label each transaction by what the person most likely bought or received. 
  A refund gets the label that fits the store, like Shopping, not Income.
  Transfer is only for moving money to the person's own savings or checking account.
  Cash withdrawals and payments to friends are Other.
  Use only the allowed labels.
  Reply with only JSON, like {"1": "Food", "2": "Shopping"}."""


# Step 1: Label the blank rows
def categorize_batch(transactions: list[Transaction], llm) -> str:
    """Ask the LLM to label the blank rows. Save the valid labels and say how it went."""
    blank = [] # empty list for blank rows 
    for row in transactions: # loop
        if row.category == "": # if category is blank, add the row to blank list 
            blank.append(row)


    prompt = build_prompt(blank) # Write the question using build_prompt
    reply = llm.complete(prompt) # send question to LLM and get the reply 
    answers = read_reply(reply) # turn reply into dict. 

    labeled = 0 # count how many labels we accept 
    number = 1 # start at row 1
    for row in blank: # loop through BLANK rows
        label = answers.get(str(number)) # get the LLM's label for this row
        if is_valid_label(row, label): # check if the AI label is in our list & makes sense
            row.category = label
            labeled += 1
            print(f"   {row.description} -> {label}")
        else:
            print(f"   {row.description} -> rejected: {label}")
        number += 1

    return f"Labeled {labeled} of {len(blank)} blank rows."

# Step 2: Write the question
def build_prompt(rows: list[Transaction]) -> str:
    """Return the instructions, the allowed labels and a numbered list of transactions."""
    labels = ", ".join(ALLOWED_LABELS) # turn labels into a line of text
    prompt = INSTRUCTIONS + "\nAllowed labels: " + labels + "\n" # add the labels to the prompt 
    number = 1 # number of row 
    for row in rows: # loop through unlabeled transactions
        if row.amount > 0: # if positive amount, money was recieved 
            direction = "money in"
        else:
            direction = "money out" # if negative amount, then money was spent 
        prompt += f"{number}. {row.description} | {direction}\n"
        number += 1
    return prompt


# Step 3: Read the reply
def read_reply(reply: str) -> dict:
    """Return the labels, like {"1": "Food"}. Return {} if the reply isn't valid JSON."""
    start = reply.find("{") # find where the JSON begins
    end = reply.rfind("}") + 1 # find where the JSON ends (include last "}" as self)
    try:
        answers = json.loads(reply[start:end]) # turn the json into a dict. 
    except ValueError:
        answers = {} # if no labels, return empty dict. 
    return answers # return the labels