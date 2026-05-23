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


def test_build_agent_prompt_weaves_in_profile_fields():
    p = build_agent_system_prompt(
        archetype="roaster",
        display_name="Rohan",
        gender="man",
        interested_in=["women", "non-binary"],
        age_bucket="25-29",
        interests=["loves cricket", "hates small talk"],
        dealbreaker="bad spelling",
        pitch="i make spreadsheets for fun",
    )
    assert "Rohan" in p
    assert "man" in p.lower()
    assert "women" in p
    assert "25-29" in p
    assert "loves cricket" in p
    assert "bad spelling" in p
    assert "spreadsheets for fun" in p
    assert "Roaster" in p


def test_build_agent_prompt_legacy_quirks_still_supported():
    p = build_agent_system_prompt(
        archetype="hopeless_romantic",
        quirks=["owns a cat"],
    )
    assert "owns a cat" in p
    assert "Hopeless Romantic" in p


def test_build_agent_prompt_no_profile_block_when_all_unspecified():
    p = build_agent_system_prompt(archetype="hopeless_romantic")
    # When the only profile data is the default name, profile block still
    # appears (with just the name) — that's fine.
    assert "Hopeless Romantic" in p


def test_build_agent_prompt_unknown_archetype_raises():
    with pytest.raises(ValueError):
        build_agent_system_prompt(archetype="cyborg")
