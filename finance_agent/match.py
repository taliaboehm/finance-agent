"""Merge rows that are the same transaction in more than one file. No LLM here."""

import csv
import re
from pathlib import Path

from finance_agent.load import BANK, Transaction

MAX_DAYS = 3


# Step 1: Combine the files and drop duplicates
def merge(files: dict[str, list[Transaction]]) -> list[Transaction]:
    """Return every bank row, plus every other row that matches no bank row."""
    bank_rows = files[BANK] # get cleaned bank statement file 
    merged = list(bank_rows) # make a new list to store merged data

    for name, rows in files.items(): # loop through all files 
        if name != BANK: # compare all other files to bank files 
            unmatched = list(rows) # copy the files rows 

            # for each row in bank data
            for bank in bank_rows:
                matches = []
                for other in unmatched: # do they have equal amounts, similar close dates, and a shared word?
                    if is_match(other, bank): # if yes, store in matches 
                        matches.append(other)

                # if there is a match
                if matches:
                    closest = max(matches, key=lambda row: row.date) # pick the match with the closest date to bank data
                    unmatched.remove(closest) # remove from unmatched data
                    bank.duplicates.append(closest) # remember the duplicate, so merged.csv can show it
                    if bank.category == "": # if bank row has empty category, copy category from the match 
                        bank.category = closest.category

            merged.extend(unmatched) # keep the rows that had no match in banking data 

    return merged


# Step 2: Decide if two rows are the same transaction
def is_match(other: Transaction, bank: Transaction) -> bool:
    """Apply the three-part matching rule from the README."""
    same_amount = other.amount == bank.amount # are the values equal? if yes, return True

    days_later = (bank.date - other.date).days # how many days later are the transactions btwn datasets?
    close_date = 0 <= days_later <= MAX_DAYS # check that days apart is less than <= 3 days, then mark true 

    shared_words = words(other.description) & words(bank.description) # get words that are in both descriptions
    shares_a_word = len(shared_words) > 0 # check that there is at least one shared word 

    return same_amount and close_date and shares_a_word # returns True if dates are close enough, $$ matches, and there is one common word 


# Step 3: Split a description into words to compare
def words(description: str) -> set[str]:
    """Return the words of three or more letters, in upper case."""
    upper_description = description.upper()
    found = re.findall(r"[A-Z]{3,}", upper_description) # tokenize words 3 or more letters 
    return set(found)


# Step 4: Save the merged rows so a person can check them
def save_merged(merged: list[Transaction], path: Path) -> None:
    """Write one line per merged row, with the files and original rows it came from."""
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "description", "amount", "category", "times_found", "found_in", "original_rows"])
        for row in sorted(merged, key=lambda row: row.date):
            sources = []
            originals = []
            for copy in [row] + row.duplicates:
                sources.append(copy.source)
                originals.append(f"{copy.date} {copy.description}")
            writer.writerow([
                row.date, row.description, row.amount, row.category,
                len(sources), " + ".join(sources), " | ".join(originals),
            ])
