# Tests for llm.py: the fake, replay and real LLM. None of these need Ollama running

import pytest

from finance_agent import llm
from finance_agent.llm import FakeLLM, LLMError, OllamaLLM, ReplayLLM


# Test 1: The fake LLM gives our replies in order, then keeps repeating the last one
def test_fake_returns_replies_in_order_then_repeats_the_last():
    fake = FakeLLM(["first", "banana"]) # set up the fake with 2 replies
    print("\nAnswers left before 1st call:", fake.replies)
    assert fake.complete("a") == "first" # 1st call gives the 1st reply
    print("Answers left before 2nd call:", fake.replies)
    assert fake.complete("b") == "banana" # 2nd call gives the 2nd reply
    print("Answers left before 3rd call:", fake.replies)
    assert fake.complete("c") == "banana" # no replies left, so it repeats the last one


# Test 2: Replies saved by the real LLM class can be replayed
def test_replay_returns_what_the_real_run_saved(tmp_path, monkeypatch):
    path = tmp_path / "recording.json" # temporary file, so the real recording is safe
    real = OllamaLLM(path) # the real LLM class
    monkeypatch.setattr(real, "send", lambda prompt: "reply to " + prompt)  # no model needed
    real.complete("one") # ask 2 questions, each reply gets saved
    real.complete("two")
    print("\nSaved file:", path.read_text())

    replay = ReplayLLM(path) # open the same file in replay mode
    print("Replayed 'two':", replay.complete("two"))
    print("Replayed 'one':", replay.complete("one"))
    assert replay.complete("two") == "reply to two" # finds the reply by its prompt, so order doesn't matter
    assert replay.complete("one") == "reply to one"


# Test 3: Replay gives an error if a prompt was never saved
def test_replay_raises_an_error_for_a_new_prompt(tmp_path):
    path = tmp_path / "recording.json"
    path.write_text("{}") # save an empty recording
    print("\nSaved file is empty, so asking 'never seen' should give an LLMError")
    with pytest.raises(LLMError): # the test passes only if this error happens
        ReplayLLM(path).complete("never seen") # ask something that was never saved


# Test 4: If Ollama is not running, we get our own LLMError, which the agent knows how to handle
def test_real_llm_raises_an_error_when_ollama_is_unreachable(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "OLLAMA_URL", "http://localhost:1/nothing-here") # swap in an address that doesn't work
    print("\nUsing a web address that doesn't work, so this should give an LLMError")
    with pytest.raises(LLMError): # the test passes only if this error happens
        OllamaLLM(tmp_path / "recording.json").complete("hello") # try to reach Llama, which fails
