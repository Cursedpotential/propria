### Governing communication-protocol graph

**Nodes:** order terms, required platforms, permitted/prohibited contact types, response periods, emergency exceptions, counsel-routing terms, exchange-notice terms.

**Edges:**

```text
order_requires_channel
order_prohibits_channel
order_requires_notice
order_sets_response_period
order_routes_through_counsel
order_allows_emergency_contact
message_complies_potentially
message_departs_from
departure_excused_potentially_by
```

