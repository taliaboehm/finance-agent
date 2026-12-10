import pytest

from finance_agent import llm
from finance_agent.llm import FakeLLM, LLMError, OllamaLLM, ReplayLLM


def test_fake_returns_replies_in_order_then_repeats_the_last():
    fake = FakeLLM(["first", "banana"])
    print("\nAnswers left before 1st call:", fake.replies)
    assert fake.complete("a") == "first"
    print("Answers left before 2nd call:", fake.replies)
    assert fake.complete("b") == "banana"
    print("Answers left before 3rd call:", fake.replies)
    assert fake.complete("c") == "banana"


def test_replay_returns_what_the_real_run_saved(tmp_path, monkeypatch):
    path = tmp_path / "recording.json"
    real = OllamaLLM(path)
    monkeypatch.setattr(real, "send", lambda prompt: "reply to " + prompt)  # no model needed
    real.complete("one")
    real.complete("two")
    print("\nSaved file:", path.read_text())

    replay = ReplayLLM(path)
    print("Replayed 'two':", replay.complete("two"))
    print("Replayed 'one':", replay.complete("one"))
    assert replay.complete("two") == "reply to two"
    assert replay.complete("one") == "reply to one"


def test_replay_raises_an_error_for_a_new_prompt(tmp_path):
    path = tmp_path / "recording.json"
    path.write_text("{}")
    print("\nSaved file is empty, so asking 'never seen' should give an LLMError")
    with pytest.raises(LLMError):
        ReplayLLM(path).complete("never seen")


def test_real_llm_raises_an_error_when_ollama_is_unreachable(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "OLLAMA_URL", "http://localhost:1/nothing-here")
    print("\nUsing a web address that doesn't work, so this should give an LLMError")
    with pytest.raises(LLMError):
        OllamaLLM(tmp_path / "recording.json").complete("hello")
