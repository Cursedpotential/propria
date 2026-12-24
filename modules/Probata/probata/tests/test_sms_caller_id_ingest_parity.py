"""Keep the DuckDB preview keys aligned with SBV's explicit caller-ID dial rule."""

from server.api.sms_threads import normalize, party, join_parties


def test_explicit_caller_id_prefix_is_derived_only():
    for raw in ("8105550101", "+18105550101", "*678105550101", "*6718105550101", "*67 +1 (810) 555-0101"):
        assert normalize(raw) == "+18105550101"
        assert party(raw) == "+18105550101"
        assert party(party(raw)) == party(raw)
    assert party("678105550101") == "678105550101"
    assert party("6718105550101") == "6718105550101"
    assert party("*67+442012345678") == "67442012345678"
    assert party("*67123") == "67123"
    assert party("*67 8101550101") == "678101550101"
    assert join_parties(["*678105550101", "+18105550101", "+18105550102"], set()) == "+18105550101,+18105550102"
