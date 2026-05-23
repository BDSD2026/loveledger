import pytest
from backend.personas import ARCHETYPES, CUPID_HOST, build_agent_system_prompt


def test_five_archetypes_present():
    expected = {
        "hopeless_romantic", "roaster", "mysterious_stranger", "try_hard", "anti_dater"
    }
    assert set(ARCHETYPES.keys()) == expected


def test_cupid_host_voice_is_chaotic_streamer():
    upper = CUPID_HOST.upper()
    assert "TWITCH" in upper or "STREAM" in upper
    assert "CAPS" in upper or "ENERGY" in upper


def test_build_agent_prompt_includes_quirks():
    p = build_agent_system_prompt(
        archetype="roaster",
        quirks=["loves cricket", "hates small talk"],
    )
    assert "loves cricket" in p
    assert "hates small talk" in p
    assert "Roaster" in p


def test_build_agent_prompt_no_quirks_block_when_empty():
    p = build_agent_system_prompt(archetype="hopeless_romantic", quirks=[])
    assert "PERSONAL QUIRKS" not in p
    assert "soulmates" in p  # Hopeless Romantic flavor


def test_build_agent_prompt_unknown_archetype_raises():
    with pytest.raises(ValueError):
        build_agent_system_prompt(archetype="cyborg", quirks=[])
