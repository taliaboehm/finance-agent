"""Three ways to get a reply from an LLM. Each has complete(prompt), which returns text."""

import json
from pathlib import Path

from langchain_ollama import ChatOllama # this is the package that allows us to chat with Llama

MODEL = "llama3.1:8b"
OLLAMA_URL = "http://localhost:11434"


class LLMError(Exception):
    """Raised when we can't get any reply at all."""


# Step 1: Return replies we make up (for tests and the "break it" demo)
class FakeLLM:
    def __init__(self, replies: list[str]):
        self.replies = list(replies) # save a copy of made-up responses from LLM 

    def complete(self, prompt: str) -> str:
        """Return the next reply. After the last one, keep repeating it."""

        reply = self.replies[0] # read the first response
        if len(self.replies) > 1: # is there more than one response left?
            self.replies.pop(0) # if there are more than one response left, remove current response so next is ready
        return reply


# Step 2: Return the replies saved from a real run (no model needed)
class ReplayLLM:
    def __init__(self, path: Path):
        self.recording = json.loads(path.read_text()) # read the JSON file of LLM responses & turn into a dict. 

    def complete(self, prompt: str) -> str:
        """Return the saved reply for this prompt. Raise LLMError if there isn't one."""
        if prompt not in self.recording: # if we have not saved this prompt, raise an error. 
              raise LLMError("No saved reply for this prompt")
        return self.recording[prompt]


# Step 3: Ask Llama for real, and save every reply
class OllamaLLM:
    def __init__(self, path: Path):
        self.path = path # specify where to save the file
        self.recording = {} # start dict to save prompts and replies 

    def complete(self, prompt: str) -> str:
        """Get a reply from Llama, save it to the recording and return it."""
        reply = self.send(prompt) # send prompt to LLama and get the reply 
        self.recording[prompt] = reply # store the reply under the prompt 
        text = json.dumps(self.recording, indent=2) # turn dict in JSON text (indent for readability)
        self.path.write_text(text) # write the text to the file
        return reply # return the reply 

    def send(self, prompt: str) -> str:
        """Send the prompt to Ollama. Raise LLMError if it can't be reached."""
        model = ChatOllama(model=MODEL, temperature=0, base_url=OLLAMA_URL) # set up Llama with temp 0 
        try:
            answer = model.invoke(prompt) # send prompt and wait for llama's response 
        except Exception as error: # if no response or any error,
            raise LLMError(f"Could not reach Ollama: {error}") # stop and say model is unreachable
        return answer.content #return LLama's text response
