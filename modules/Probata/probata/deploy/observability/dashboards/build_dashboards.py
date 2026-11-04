#!/usr/bin/env python3
"""Build the two OpenObserve stack dashboards (owner, 2026-11-04) as JSON for the OpenObserve dashboards API.

Inputs: none. Output: writes stacks.json and stack-detail.json next to this file.
Effects: file writes only; publish them with publish.sh on ovh-files (POST/PUT /api/default/dashboards).

Stacks: one row per stack. Coolify's last known state (n8n writes it every 30 min to stream stack_status), live parts
seen in the last few minutes (Alloy/cAdvisor metric container_last_seen), recent restarts and error log lines per host.
Clicking a stack opens "Stack detail" filtered to it: parts, CPU, memory and that stack's latest log lines.
Byline: Claude Code · Opus 5.5 · 2026-11-04.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent


def panel(pid, title, sql, stream, stream_type, x, y, w, h, kind="table", promql=None, drill=None, description=""):
    query = {
        "query": promql or sql,
        "customQuery": True,
        "fields": {"stream": stream, "stream_type": stream_type, "x": [], "y": [], "z": [], "breakdown": [],
                   "filter": {"filterType": "group", "logicalOperator": "AND", "conditions": []}},
        "config": {"promql_legend": "{{part}}" if promql else "", "layer_type": "scatter", "weight_fixed": 1,
                   "limit": 0, "min": 0, "max": 100, "time_shift": []},
    }
    config = {"show_legends": True, "legends_position": None, "decimals": 2, "unit": "bytes" if "memory" in title.lower() else None,
              "unit_custom": None, "axis_border_show": False, "connect_nulls": False, "wrap_table_cells": True,
              "table_transpose": False, "table_dynamic_columns": False, "mappings": [], "color": {"mode": "palette-classic-by-series"},
              "drilldown": drill or []}
    return {"id": pid, "type": kind, "title": title, "description": description, "config": config,
            "queryType": "promql" if promql else "sql", "queries": [query],
            "layout": {"x": x, "y": y, "w": w, "h": h, "i": int(pid.split("_")[-1])},
            "htmlContent": "", "markdownContent": ""}


def dashboard(title, description, panels, variables=None, period="15m"):
    return {"version": 5, "title": title, "description": description, "role": "", "owner": "admin@propria.local",
            "tabs": [{"tabId": "default", "name": "Default", "panels": panels}],
            "variables": {"list": variables or [], "showDynamicFilters": False},
            "defaultDatetimeDuration": {"type": "relative", "relativeTimePeriod": period, "startTime": 0, "endTime": 0}}


to_detail = [{"name": "Open stack", "type": "byDashboard", "targetBlank": False, "findBy": "name",
              "data": {"folder": "default", "dashboard": "Stack detail", "tab": "Default", "passAllVariables": False,
                       "variables": [{"name": "stack", "value": "${row.field.stack}"}], "url": ""}}]

ERR = "(body ILIKE '%error%' OR body ILIKE '%fatal%' OR body ILIKE '%panic%')"

stacks = dashboard(
    "Stacks",
    "One row per stack. A stack is healthy only when Coolify reports it running and healthy, all its parts were seen "
    "in the last minutes, none restarted recently and it is not logging errors. Click a stack to open its detail.",
    [
        panel("Panel_ID_1", "Needs attention — Coolify last known state (checked every 30 min)",
              "SELECT stack, host, status, to_timestamp_micros(_timestamp) AS checked_at FROM stack_status "
              "WHERE stack <> '_selftest' AND healthy = 0 AND _timestamp = (SELECT max(_timestamp) FROM stack_status) ORDER BY host, stack",
              "stack_status", "logs", 0, 0, 96, 9, drill=to_detail),
        panel("Panel_ID_2", "Restarts in this window", "SELECT stack, part, host, count(distinct value) - 1 AS restarts "
              "FROM container_start_time_seconds WHERE stack IS NOT NULL GROUP BY stack, part, host HAVING count(distinct value) > 1 ORDER BY restarts DESC",
              "container_start_time_seconds", "metrics", 0, 9, 32, 10, drill=to_detail),
        panel("Panel_ID_3", "Error log lines — ovh-files", f"SELECT stack, count(*) AS errors FROM logs_ovh_files WHERE {ERR} "
              "GROUP BY stack ORDER BY errors DESC LIMIT 25", "logs_ovh_files", "logs", 32, 9, 32, 10, drill=to_detail),
        panel("Panel_ID_4", "Error log lines — ovh-app", f"SELECT stack, count(*) AS errors FROM logs_ovh_app WHERE {ERR} "
              "GROUP BY stack ORDER BY errors DESC LIMIT 25", "logs_ovh_app", "logs", 64, 9, 32, 10, drill=to_detail),
        panel("Panel_ID_5", "All stacks — Coolify state and live parts", "SELECT stack, host, status, healthy, "
              "to_timestamp_micros(_timestamp) AS checked_at FROM stack_status WHERE stack <> '_selftest' "
              "AND _timestamp = (SELECT max(_timestamp) FROM stack_status) ORDER BY healthy, host, stack",
              "stack_status", "logs", 0, 19, 48, 22, drill=to_detail),
        panel("Panel_ID_6", "Live parts per stack (seen in this window)", "SELECT stack, host, count(distinct part) AS parts, "
              "to_timestamp_micros(max(_timestamp)) AS last_seen FROM container_last_seen WHERE stack IS NOT NULL "
              "GROUP BY stack, host ORDER BY host, stack", "container_last_seen", "metrics", 48, 19, 48, 22, drill=to_detail),
    ],
    period="15m",
)

stack_var = [{"type": "query_values", "name": "stack", "label": "Stack", "query_data": {"stream_type": "metrics",
              "stream": "container_last_seen", "field": "stack", "max_record_size": 200, "filter": []},
              "value": "", "options": [], "multiSelect": False, "hideOnDashboard": False}]

detail = dashboard(
    "Stack detail",
    "One stack: its parts, CPU, memory and latest log lines. Opened from the Stacks dashboard, or pick a stack above.",
    [
        panel("Panel_ID_1", "Parts", "SELECT part, host, to_timestamp_micros(max(_timestamp)) AS last_seen FROM container_last_seen "
              "WHERE stack = '$stack' GROUP BY part, host ORDER BY part", "container_last_seen", "metrics", 0, 0, 32, 10),
        panel("Panel_ID_2", "CPU (cores)", None, "container_cpu_usage_seconds_total", "metrics", 32, 0, 32, 10, kind="line",
              promql='sum by (part) (rate(container_cpu_usage_seconds_total{stack="$stack"}[2m]))'),
        panel("Panel_ID_3", "Memory (working set)", None, "container_memory_working_set_bytes", "metrics", 64, 0, 32, 10,
              kind="line", promql='sum by (part) (container_memory_working_set_bytes{stack="$stack"})'),
        panel("Panel_ID_4", "Latest log lines — ovh-files", "SELECT to_timestamp_micros(_timestamp) AS at, part, body FROM logs_ovh_files "
              "WHERE stack = '$stack' ORDER BY _timestamp DESC LIMIT 200", "logs_ovh_files", "logs", 0, 10, 96, 16),
        panel("Panel_ID_5", "Latest log lines — ovh-app", "SELECT to_timestamp_micros(_timestamp) AS at, part, body FROM logs_ovh_app "
              "WHERE stack = '$stack' ORDER BY _timestamp DESC LIMIT 200", "logs_ovh_app", "logs", 0, 26, 96, 16),
    ],
    variables=stack_var,
    period="1h",
)

for name, d in (("stacks.json", stacks), ("stack-detail.json", detail)):
    (HERE / name).write_text(json.dumps(d, indent=2) + "\n")
    print("wrote", name)
