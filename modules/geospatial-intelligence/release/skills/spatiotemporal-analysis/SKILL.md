---
name: spatiotemporal-analysis
description: Assess historical sampling gaps, time zones, interval coverage, speed bounds or spatial clusters. Use for observation quality and uncertainty.
---
# Spatiotemporal Analysis

Use `clock` before grouping. Use `coverage` for known intervals, `episodes` for spatial samples, `return_pattern` for a descriptive triple and `kinematics` for bounded consistency.

Read [sampling assumptions, missingness and motion limits](../../references/behavioral-pattern-analytics.md) when this route applies. Call `geo_code_search` with `operation="coverage"` to inspect the schema and dependency status. Pass its example or validated arguments to `geo_code_execute`. If unavailable, report the missing extra and follow [runtime setup](../../README.md).

Report the sample count, full span, support rule and uncertainty separately. Do not infer identity, intent, conduct or continuous presence from a derived measure.
