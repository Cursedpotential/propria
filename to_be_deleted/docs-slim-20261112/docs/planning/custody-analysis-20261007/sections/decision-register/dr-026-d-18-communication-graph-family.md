### D-18 — Communication graph family

**Status: RESOLVED**

Implement separate but connected graphs for:

- Channels and accounts.
- Messages and versions.
- Delivery and read-state metadata.
- Requests, questions, proposals, deadlines, and responses.
- Blocks and unblocks.
- Platform hopping.
- Conversation episodes and topics.
- Communication gaps.
- Governing communication protocols.

Do not encode `ignored` as a primitive fact. First determine whether a response was expected, whether delivery occurred, whether the recipient could access the channel, whether a response occurred elsewhere, whether direct communication was restricted, and whether imports are complete.

