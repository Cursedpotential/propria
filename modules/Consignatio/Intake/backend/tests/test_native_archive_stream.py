"""Check real incremental source splitting, precision and explicit failure boundaries."""

import json

import pytest

from casebible_index.streaming import iter_raw_json_array


@pytest.mark.parametrize("window", [1, 7, 65536])
def test_raw_array_keeps_unknown_fields_strings_scalars_and_number_lexemes(window):
    values = [
        '{"body":'
        + json.dumps('Keep ] , "quotes" and 😀 é', ensure_ascii=False)
        + ',"unknown":{"n":123456789012345678901234567890}}',
        '{"precise":0.123456789012345678901234567890,"alternatives":[null,{"body":"B"}]}',
        "null",
        '"last scalar ]"',
    ]
    text = "[" + ",\n".join(values) + "]\n"
    parts = (text[i : i + window] for i in range(0, len(text), window))
    assert list(iter_raw_json_array(parts)) == values
    assert [json.loads(v) for v in values][-2:] == [None, "last scalar ]"]


@pytest.mark.parametrize("text", ['[{"x":1}', "[{},]", "[,{}]", "[] {}", '["unclosed]', "{}"])
def test_raw_array_rejects_incomplete_or_ambiguous_framing(text):
    with pytest.raises(ValueError):
        list(iter_raw_json_array(iter(text)))


def test_raw_array_budget_applies_to_one_value_and_resets_between_values():
    assert list(iter_raw_json_array(iter('[{"a":1},{"a":2}]'), max_record_bytes=10)) == [
        '{"a":1}',
        '{"a":2}',
    ]
    with pytest.raises(ValueError, match="bounded operation"):
        list(iter_raw_json_array(iter('[{"body":"too long"}]'), max_record_bytes=10))


def test_empty_native_export_has_no_invented_record():
    assert list(iter_raw_json_array(iter("\ufeff[ \n ]\n"))) == []
