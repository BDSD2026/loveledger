from backend.voting import parse_vote, VOTE_PROMPT_INSTRUCTIONS


def test_parse_yes_vote():
    raw = '{"vote": "yes", "reason": "she gets me"}'
    v = parse_vote(raw)
    assert v.vote == "yes"
    assert "gets me" in v.reason


def test_parse_no_vote_with_garbage_around_it():
    raw = 'Here is my verdict: {"vote": "no", "reason": "ick"} thanks!'
    v = parse_vote(raw)
    assert v.vote == "no"


def test_parse_invalid_defaults_to_no():
    v = parse_vote("idk man maybe")
    assert v.vote == "no"
    assert v.reason


def test_parse_uppercase_yes_normalized():
    v = parse_vote('{"vote":"YES","reason":"ok"}')
    assert v.vote == "yes"


def test_parse_invalid_vote_value_defaults_no():
    v = parse_vote('{"vote":"maybe","reason":"undecided"}')
    assert v.vote == "no"


def test_vote_instructions_string_is_set():
    assert "json" in VOTE_PROMPT_INSTRUCTIONS.lower()
    assert "yes" in VOTE_PROMPT_INSTRUCTIONS.lower()
