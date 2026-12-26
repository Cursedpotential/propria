"""Mixed native message projections must tolerate missing SMS-specific address arrays."""

import json
import os
import subprocess

import pytest

from server.api.sms_routes import NORMALIZED_TIMELINE_COLUMNS


def test_normalized_sender_projection_guards_native_address_array():
    assert "(raw.addrs ?? []).filter(" in NORMALIZED_TIMELINE_COLUMNS
    assert "raw.metadata.telephone ?? raw.address" in NORMALIZED_TIMELINE_COLUMNS


@pytest.mark.skipif(not os.getenv("PROPRIA_TEST_SURREAL_BIN"), reason="requires explicit isolated SurrealDB CLI binary")
def test_mixed_native_sender_projection_real_surreal():
    """Use the exact full projection, not a mocked parser or isolated expression."""
    setup = [
        "CREATE run:fixture;",
        "CREATE imessage_raw:fixture SET run='fixture', sender_number='+18105550101';",
        "CREATE google_voice_raw:fixture SET run='fixture', metadata={telephone:'+18105550102'};",
        "CREATE sms_raw:mms SET run='fixture',addrs=[{type:'151',address:'+18105550109'},"
        "{type:'137',address:'+18105550103'}],address='+18105550109';",
        "CREATE sms_raw:sms SET run='fixture',address='+18105550104';",
        "CREATE sms_raw:nullable SET run='fixture',addrs=NULL,address='+18105550105';",
        "CREATE message:a SET direction='received',raw=imessage_raw:fixture;",
        "CREATE message:b SET direction='received',raw=google_voice_raw:fixture;",
        "CREATE message:c SET direction='received',raw=sms_raw:mms;",
        "CREATE message:d SET direction='received',raw=sms_raw:sms;",
        "CREATE message:e SET direction='received',raw=sms_raw:nullable;",
        "CREATE person:sender SET name='Fixture sender';",
        "CREATE person:recipient SET name='Fixture recipient';",
        "CREATE identifier:line SET normalized_value='+18105550111';",
        "CREATE message:f SET direction='sent',raw=sms_raw:sms,sender=person:sender,recipients=[person:recipient,identifier:line];",
        f"RETURN {{native_projection_fixture: (SELECT {NORMALIZED_TIMELINE_COLUMNS} FROM message ORDER BY id)}};",
    ]
    result = subprocess.run(
        [
            os.environ["PROPRIA_TEST_SURREAL_BIN"],
            "sql",
            "--endpoint",
            "mem://",
            "--namespace",
            "synthetic",
            "--database",
            "fixture",
            "--json",
            "--hide-welcome",
        ],
        input="\n".join(setup) + "\n",
        text=True,
        capture_output=True,
        timeout=30,
        check=True,
    )
    matches = []
    for line in result.stdout.splitlines():
        try:
            data = json.loads(line)
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and "native_projection_fixture" in item:
                matches.append(item["native_projection_fixture"])
    assert len(matches) == 1, result.stdout[-4000:] + result.stderr[-1000:]
    assert [row["id"] for row in matches[0]] == [f"message:{key}" for key in "abcdef"]
    assert [row.get("sender_number") for row in matches[0]] == [
        "+18105550101",
        "+18105550102",
        "+18105550103",
        "+18105550104",
        "+18105550105",
        None,
    ]
    assert matches[0][-1]["sender"] == "Fixture sender"
    assert matches[0][-1]["recipient_names"] == ["Fixture recipient", "+18105550111"]
    assert matches[0][-1]["recipient_ids"] == ["person:recipient", "identifier:line"]
