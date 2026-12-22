"""Intent: "write one JSON schema per form type that the app reuses, with explicit nulls for empty boxes" and
"SSNs 987-65-4320 to 4329" (the captain's brief for the accuracy bench)."""
import json
import re
from pathlib import Path

import jsonschema
import pytest

from taibench import forms, schemas, states


@pytest.mark.parametrize("form_type", forms.FORM_TYPES)
def test_schema_is_valid_json_schema(form_type):
    jsonschema.Draft202012Validator.check_schema(forms.schema_for(form_type))


def test_every_layout_truth_validates_against_its_form_schema_with_explicit_nulls(truths):
    for ft, layout, t, _ in truths:
        jsonschema.validate(t, forms.schema_for(ft))
        keys = {f.key for f in forms.FIELDS[ft]} if ft in forms.FIELDS else None
        if keys:
            assert set(t) == keys, f"{layout} omits or adds keys"
    assert any(v is None for ft, _, t, _ in truths if ft == "w2" for v in t.values()), "a W-2 has blank boxes and they must be null"


def test_a_model_answer_that_omits_a_blank_box_is_rejected_by_the_schema():
    t = {f.key: (False if f.kind == forms.BOOL else None) for f in forms.W2}
    del t["box7_ss_tips"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(t, forms.schema_for("w2"))


def test_amounts_are_text_in_every_schema():
    for ft in forms.FORM_TYPES:
        s = json.dumps(forms.schema_for(ft))
        assert '"number"' not in s and '"integer"' not in s


def test_all_ssns_are_in_the_reserved_advertising_range(truths):
    pat = re.compile(r"987-65-432\d")
    for ft, _, t, _ in truths:
        for path, v, f in forms.iter_leaves(ft, t):
            if f.kind == forms.TIN and "ssn" in f.key or f.key in ("recipient_tin", "borrower_tin"):
                assert v is None or pat.fullmatch(v), (path, v)


def test_committed_schema_files_match_the_catalog():
    states.load_all()
    for ft in forms.FORM_TYPES:
        on_disk = json.loads((schemas.DIR / f"{ft}.schema.json").read_text())
        assert on_disk == forms.schema_for(ft), f"run python -m taibench.schemas ({ft})"


def test_w2_2026_codes_and_box_14b_appear_only_in_the_2026_layout(truths):
    codes_2026, codes_2025 = set(), set()
    for ft, layout, t, _ in truths:
        if ft != "w2":
            continue
        for s in "abcd":
            (codes_2026 if layout == "w2_2026" else codes_2025).add(t[f"box12{s}_code"])
        if layout == "w2_2025":
            assert t["box14b_tipped_occupation_codes"] is None and t["box14c_savers_match_dn"] is None
    assert not codes_2025 & {"TA", "TP", "TT"}
