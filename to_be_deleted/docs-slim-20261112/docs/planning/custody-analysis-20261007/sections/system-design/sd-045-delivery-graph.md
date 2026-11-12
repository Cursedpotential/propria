### Delivery graph

**Nodes:** send events, provider acceptance, endpoint delivery, display, read receipts, failures, retries, notifications, export status.

**Edges:**

```text
attempted_delivery_to
accepted_by_provider
delivered_to_endpoint
displayed_on_device
reported_read_by_platform
failed_because
retried_as
notification_generated_for
status_reported_by
status_conflicted_by
```

The state model must distinguish submission, provider acceptance, endpoint delivery, display, platform-reported opening, actual human reading, comprehension, and response obligation.

