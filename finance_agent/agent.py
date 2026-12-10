
"""The agent: the LLM picks a tool, our code runs it, and the LLM sees the result."""

from pathlib import Path
from typing import TypedDict

from finance_agent.llm import LLMError
from finance_agent.load import Transaction
from tools.categorize import categorize_batch, read_reply
from tools.totals import compute_totals
from tools.write_report import write_report
from finance_agent.labels import INCOME_LABEL, is_valid_label
from langgraph.graph import END, START, StateGraph

MAX_STEPS = 8 # this is the max number of times Llama can call a tool

# The 3 tools Llama can pick from:
#   categorize_batch is in tools/categorize.py
#   compute_totals is in tools/totals.py
#   write_report is in tools/write_report.py
AGENT_PROMPT = """You are making a monthly finance report. Choose the next tool to run.
categorize_batch: label the blank transactions
compute_totals: add up income and expenses
write_report: save the report and finish
Reply with only JSON, like {"tool": "name"}.
What has happened so far:
"""


# What the agent keeps track of
class State(TypedDict): 
    transactions: list[Transaction] # cleaned rows from prepare.py (Transaction is defined in load.py)
    flagged: list[dict] # rows for a person to check, from prepare.py
    path: Path  # where to save report
    llm: object # real, replay, or fake (OllamaLLM, ReplayLLM or FakeLLM from llm.py)
    history: str # what has happened so far in text for Llama
    tool: str # the tool Llama just picked
    steps: int # how many times Llama has picked so far
    done: bool # True when the report is written


# Step 1: Ask the LLM which tool to run
def choose_tool(state: State) -> dict:
    """Return the tool the LLM picked, and count the step."""
    prompt = AGENT_PROMPT + state["history"] # the instructions plus what has happened so far
    try:
        reply = state["llm"].complete(prompt) # send prompt to Llama using complete from llm.py
    except LLMError as error: # catch the error from llm.py if there is no reply
        reply = str(error) # use the error text as the reply, so the agent keeps going
    answer = read_reply(reply) # turn reply into a dict using read_reply from categorize.py
    tool = answer.get("tool") # get tool name
    steps = state["steps"] + 1 # add current step to count
    print(f"Step {steps}: LLM said {reply}") # print Llamas choices/ steps
    return {"tool": tool, "steps": steps} # LangGraph updates these fields into the state  


# Step 2: Run the tool the LLM picked
def run_tool(state: State) -> dict:
    """Run the tool, then add the result to the history so the LLM can see it."""
    tool = state["tool"] # what tool did Llama pick?
    transactions = state["transactions"] # Transaction data from LangGraph State
    blank = count_blank(transactions) # count how many rows still need data
    done = False # set done as false until report has been written

    if tool == "categorize_batch": # labels the blank rows
        try:
            result = categorize_batch(transactions, state["llm"])
        except LLMError as error: # tells user if Llama cant be reached
            result = f"Failed: {error}"
    elif tool == "compute_totals": # does math and writes totals as text for Llama
        totals = compute_totals(transactions)
        result = f"Income {totals['income']}, expenses {totals['expenses']}, net {totals['net']}"
    elif tool == "write_report" and blank > 0: # if there are blank rows, do not write the report yet
        result = f"Not yet. {blank} transactions are still blank."
    elif tool == "write_report": # save report and mark it done 
        result = write_report(transactions, state["flagged"], state["path"], state["llm"])
        done = True
    else:
        result = "Unknown tool. Choose categorize_batch, compute_totals or write_report."

    print("   Result:", result)
    history = state["history"] + f"{state['steps']}. {tool}: {result}\n" # add line to state history 
    return {"history": history, "done": done}


# Step 3: Conditional edge, decides which node runs next
def next_step(state: State) -> str:
    """Return the name of the next node."""
    if state["done"]: # if done, report is written, so stop
        step = "end"
    elif state["steps"] >= MAX_STEPS: # if max steps are reached, so go to backup 
        step = "backup"
    else:
        step = "choose_tool" # go back to choose tool for another turn if not Done
    return step # tell langgraph what to do next 


# Step 4: Backup node, finishes the report if the LLM can't
def backup(state: State) -> dict:
    """Label any blank rows without the LLM, flag them and write the report."""
    print("Step limit reached. Using the backup.") # show user that backup is running bc LLM failed or hit max step limit
    flagged = list(state["flagged"]) # copy flagged list 
    for row in state["transactions"]:
        if row.category == "":
            if is_valid_label(row, INCOME_LABEL): # check if this is Income, and label it as so if yes
                row.category = INCOME_LABEL
            else:
                row.category = "Uncategorized" # If not income and blank, label as "uncategorized"
            flagged.append({"description": row.description, "reason": "The LLM did not label this row"}) # flags this row for user to check 
    write_report(state["transactions"], flagged, state["path"], state["llm"]) #write report. 
    return {"done": True} # update state to done since report has been written 


# Step 5: Build the graph and run it
def run_agent(transactions: list[Transaction], flagged: list[dict], path: Path, llm) -> None:
    """Connect the nodes, then run the agent until the report is written."""
    graph = StateGraph(State)  # create Graph that uses pre-existing state

    graph.add_node("choose_tool", choose_tool) # add each function as a node with a name
    graph.add_node("run_tool", run_tool) # 
    graph.add_node("backup", backup)

    graph.add_edge(START, "choose_tool") # start by Llama picking a tool 
    graph.add_edge("choose_tool", "run_tool") # run the tool that llama picked 
    routes = {"choose_tool": "choose_tool", "backup": "backup", "end": END} # match each answer from next_step to a node or to the end 
    graph.add_conditional_edges("run_tool", next_step, routes) # after running the tool, use next step to decide where to go 
    graph.add_edge("backup", END) # stop after backup 

    blank = count_blank(transactions) #count blank rows so Llama knows there is labeling to do. 

    # the State we are using to Start 
    start = {
        "transactions": transactions,
        "flagged": flagged,
        "path": path,
        "llm": llm,
        "history": f"0. Data loaded. {blank} transactions are blank.\n",
        "tool": "",
        "steps": 0,
        "done": False,
    }
    agent = graph.compile() # compile the graph to run 
    agent.invoke(start) # run the graph 

# Helper: count the rows that still need a label
def count_blank(transactions: list[Transaction]) -> int: 
    """Return how many transactions have no category."""
    blank = 0
    for row in transactions:
        if row.category == "":
            blank += 1
    return blank