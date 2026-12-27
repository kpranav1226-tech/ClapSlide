"""Unit tests for offline voice trigger word parsing, slide-number jump, confidence gating, and training."""
from __future__ import annotations

import json

from clapslide.voice import (
    VoiceCommandEngine,
    build_grammar_json,
    compute_trained_min_conf,
    extract_word_confidence,
    match_trigger_action,
    parse_spoken_number,
    parse_trigger_words,
)


def test_parse_trigger_words():
    assert parse_trigger_words("Next, advance;  GO!\nnext") == ["next", "advance", "go"]
    assert parse_trigger_words("") == []


def test_build_grammar_json_contains_numbers_and_unk():
    raw = build_grammar_json(["next"], ["back"], ["first"])
    data = json.loads(raw)
    assert "next" in data
    assert "slide" in data
    assert "five" in data
    assert "twenty" in data
    assert "[unk]" in data


def test_parse_spoken_number():
    assert parse_spoken_number(["five"]) == 5
    assert parse_spoken_number(["twelve"]) == 12
    assert parse_spoken_number(["twenty", "four"]) == 24
    assert parse_spoken_number(["9"]) == 9
    assert parse_spoken_number(["banana"]) is None


def test_match_trigger_action():
    nxt = ["next", "advance"]
    prv = ["back", "previous"]
    fst = ["first", "reset"]

    assert match_trigger_action("next", nxt, prv, fst) == ("next", "next", None)
    assert match_trigger_action("[unk] advance", nxt, prv, fst) == ("next", "advance", None)
    assert match_trigger_action("go back", nxt, prv, fst) == ("previous", "back", None)
    assert match_trigger_action("reset", nxt, prv, fst) == ("first", "reset", None)
    assert match_trigger_action("slide seven", nxt, prv, fst) == ("goto", "slide 7", 7)
    assert match_trigger_action("slide twenty three", nxt, prv, fst) == ("goto", "slide 23", 23)
    assert match_trigger_action("[unk]", nxt, prv, fst) == (None, None, None)
    assert match_trigger_action("hello world", nxt, prv, fst) == (None, None, None)


def test_confidence_extraction_and_training():
    res = {
        "text": "next",
        "result": [{"conf": 0.94, "start": 0.1, "end": 0.4, "word": "next"}],
    }
    assert extract_word_confidence(res, "next") == 0.94
    assert extract_word_confidence({"text": "next"}, "next") == 0.0

    gate = compute_trained_min_conf([0.92, 0.96, 0.95])
    assert 0.80 <= gate <= 0.90
    assert compute_trained_min_conf([0.50, 0.55, 0.52]) == 0.68


def test_low_confidence_other_word_is_rejected():
    eng = VoiceCommandEngine(cooldown_sec=0.4, min_confidence=0.80)
    eng.set_words("next, advance", "back", "first")

    low = {"text": "next", "result": [{"conf": 0.58, "word": "next"}]}
    assert eng._handle_final_result(low) is False
    assert eng.command_queue.empty()

    high = {"text": "slide five", "result": [{"conf": 0.95, "word": "slide"}, {"conf": 0.94, "word": "five"}]}
    assert eng._handle_final_result(high) is True
    ev = eng.command_queue.get_nowait()
    assert ev.action == "goto"
    assert ev.slide_number == 5
