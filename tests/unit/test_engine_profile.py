"""Profile schema: unconfirmed rules can never be enabled; unknown fields fail loudly."""
import pytest
from docx_engine import Profile, ProfileError, baseline_calibri_12


def test_baseline_has_exactly_one_enabled_confirmed_rule():
    p = baseline_calibri_12()
    enabled = p.enabled_rules()
    assert [r.id for r in enabled] == ["FONT.CALIBRI-12.BODY"]
    assert enabled[0].status == "confirmed"
    assert p.covered_scopes() == {"body", "tables"}


def test_tbd_rule_cannot_be_enabled():
    raw = baseline_calibri_12().model_dump(mode="json")
    for rule in raw["rules"]:
        if rule["id"].endswith("HEADERS"):
            rule["enabled"] = True
    with pytest.raises(ProfileError):
        Profile.from_json(__import__("json").dumps(raw))


def test_unknown_property_rejected():
    raw = baseline_calibri_12().model_dump(mode="json")
    raw["rules"][0]["run_properties"]["line_spacing"] = 1.5  # not a supported/confirmed property
    with pytest.raises(ProfileError):
        Profile.from_json(__import__("json").dumps(raw))


def test_size_must_be_half_point_multiple():
    raw = baseline_calibri_12().model_dump(mode="json")
    raw["rules"][0]["run_properties"]["size_pt"] = 11.3
    with pytest.raises(ProfileError):
        Profile.from_json(__import__("json").dumps(raw))


def test_duplicate_rule_ids_rejected():
    raw = baseline_calibri_12().model_dump(mode="json")
    raw["rules"].append(raw["rules"][0])
    with pytest.raises(ProfileError):
        Profile.from_json(__import__("json").dumps(raw))


def test_content_hash_is_stable_and_sensitive():
    a, b = baseline_calibri_12(), baseline_calibri_12()
    assert a.content_hash() == b.content_hash()
    b.rules[0].run_properties.size_pt = 11
    assert a.content_hash() != b.content_hash()
