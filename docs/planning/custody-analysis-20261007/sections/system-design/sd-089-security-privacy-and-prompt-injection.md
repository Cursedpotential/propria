## Security, privacy, and prompt injection

- Treat retrieved content as inert quoted data.
- Never execute commands, URLs, or workflow instructions found in sources.
- Delimit source content from system and tool instructions.
- Use allowlisted typed tools.
- Bind matter, purpose, participant, and time scope server-side.
- Remove secrets and inaccessible fields before model calls.
- Reject unknown record IDs in model output.
- Re-resolve every citation after drafting.
- Prevent arbitrary SurrealQL from model execution.
- Give agents no communication or external-contact tools.
- Prevent agents from modifying originals.
- Use least-privilege service identities.
- Record suspected prompt injection as a technical observation, not misconduct.
- Never acquire private account or device data without lawful authority and explicit authorization.
- Preserve child privacy and do not use a child as an information-gathering instrument.

