import json
from pathlib import Path


def test_reference_profiles_are_separate_and_not_activated():
    path = Path(__file__).parents[2] / "profiles" / "dawood_public_school" / "reference_layout_spec.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    profiles = {item["profile_id"]: item for item in spec["reference_profiles"]}
    assert set(profiles) == {
        "DAWOOD.CHEM.XI.MCQ",
        "DAWOOD.CHEM.XI.STRUCTURED",
        "DAWOOD.URDU.PENDING",
    }
    assert all(item["active_rules"] == [] for item in profiles.values())
    assert all(item["status"] != "approved" for item in profiles.values())


def test_only_confirmed_base_rule_is_active_in_evidence_record():
    path = Path(__file__).parents[2] / "profiles" / "dawood_public_school" / "reference_layout_spec.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    confirmed = spec["confirmed_rules"]
    assert len(confirmed) == 1
    assert confirmed[0]["rule_id"] == "BASE.FONT.BODY_TABLE"
    assert confirmed[0]["value"] == {"font": "Calibri", "size_pt": 12}


def test_ai_cannot_edit_content_and_defaults_off():
    path = Path(__file__).parents[2] / "profiles" / "dawood_public_school" / "reference_layout_spec.json"
    safety = json.loads(path.read_text(encoding="utf-8"))["safety"]
    assert safety["ai_enabled_by_default"] is False
    assert safety["ai_may_modify_document_content"] is False
    assert safety["preserve_text_order_and_content"] is True
    assert safety["ambiguous_or_unsupported_content"] == "skip_and_report"
