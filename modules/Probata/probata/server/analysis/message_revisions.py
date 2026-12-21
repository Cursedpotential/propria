"""Shared SurrealQL projections for checking saved normalized message sources."""

MESSAGE_PIN = "crypto::sha256(encoding::json::encode([id, raw, thread, date, body, direction, sender, recipients, attachments]))"
MESSAGE_SOURCE_VERSION = "raw.source_b2_version_id ?? type::record('run', raw.run).source_b2_version_id"

CHECK_MESSAGE_PINS = f"""
FOR $pin IN $message_pins {{
    LET $message = SELECT VALUE id FROM ONLY type::record($pin.id)
        WHERE <string>raw = $pin.raw_id AND ({MESSAGE_SOURCE_VERSION}) = $pin.source_version
        AND <string>sender = $pin.actor AND sender.ref_rev = $pin.actor_revision
        AND {MESSAGE_PIN} = $pin.revision;
    IF $message = NONE {{ THROW 'message_changed'; }};
}};
"""
