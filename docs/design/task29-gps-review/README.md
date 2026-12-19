# GPS review • TASK-29

**Design for review, December 14, 2026.** No deployment or changes to evidence. Open [GPS-review.html](GPS-review.html) with **Download raw file** and open the downloaded file locally. It runs offline using generated examples. The figures below preview the two main views.

## Keep the next point in sight

![Map and chronological list](map.svg)

Click 17:05, then use ↑ and ↓ to follow the list. Select **A only** to trace one proposed stream. Drag the divider or focus it and use left and right. Select a different month and return to October. The year stays loaded. Each month in the study contains a short synthetic excerpt. The map is a sketch and the proposed streams are illustrative.

**Flag** a record, add a **Note**, then **Save place**. Open **Review** to return to that selection. Try marking the end of a visit. Its start shows the same annotation and Review returns to the marked boundary. In this example all edits last until reload. A place label is stored on the example record. Cross-source matching, corrections, live providers, device assignment and durable storage remain application work.

![Graph with a stable timeline](graph.svg)

**Graph** changes the adjacent pane. **Analysis** shows changes between possible streams separately from missing observations within one stream. Clicking a finding shows its endpoint on the map. Keeping the clock visible takes some map width. A full-screen map and a permanent third inspector would each sacrifice a different part of this workflow. Offer a collapsible timeline and a temporary inspector, with a draggable divider and saved widths.

## Why the current overlay can look empty

Source audit at `6b7cc0e1` under [the GPS module](../../../modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/).

- **The checkbox is staged.** In [geo-module.tsx](../../../modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/geo-module.tsx#L396), Draw map commits the checkboxes. Noise changes immediately. Make every visibility switch immediate and show pending data requests separately.
- **Noise hides candidates.** The same component passes filtered points to both map layers. The stored noise distance can coexist with twin or flip fields. At a 150 m setting the filtered set really loses candidates. The default setting for a link with no noise flag is off.
- **Two different definitions apply.** [geo-map.tsx](../../../modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/geo-map.tsx#L169) tests only flip and twin distance. [The analysis registry](../../../modules/Probata/probata/server/geo/__init__.py#L640) includes additional checks. Even if every point is shown, the map will miss results returned only by those checks.
- **Selection changes the list.** Visible paths suppress standalone point rows. The selected path expands with provider and correction controls. Keep the selected record and the open inspector independent. A map style or layer change should leave the timeline alone.

## Proposed first change

Give **Device review** its own map source, list and previous/next controls. Show episodes, supporting fixes, hidden ordinary points, excluded records and loaded coverage separately. Display explicit states for loading, no results, unavailable analysis and truncation. Clicking an episode should frame both ends and show the originals, time precision, distance, elapsed time, implied speed and alternative explanations. Let the reviewer isolate either proposed stream, select multiple records and assign to a known, provisional or unknown stream with a reason and undo. A review assignment never edits the source. Recompute affected gaps and downstream results with a new revision. Never let an assignment become independent evidence for itself.

Use each source ID, record type and stable record ID as the anchor. Start and end are display positions. Count distinct visits and retain one actual row per observed fix. Give each candidate a stable set of supporting IDs across Geo and Geo2, with mapping failures visible. The alternating-path summary currently omits the complete set of involved point IDs. Return those IDs before drawing a path-level result as point markers. Preserve the active record, map camera, load window, focused month, stream and scroll position through Back and Graph. Use one selection shared with the existing track links and the TASK-316 bounded graph interface.

## Checks beyond an obvious jump

1. Detect conflicts on all original observations before applying display settings. Partition by subject and source lineage. Reconcile duplicate exports first. Compare nearby timestamps across paths and day boundaries, including staggered readings. Keep event, delivery and import times distinct where supplied. Look for repeat uploads, clock changes, coordinate rounding, cached positions and changes of provider. Preserve missing precision. Never invent device IDs.
2. Build a time-ordered graph of feasible continuations. Mark incompatible pairs using the distance remaining after allowing for both accuracy estimates and a conservative time window. Accuracy estimates are uncertain. Flag simultaneity separately and never divide by zero. Compare one trajectory with outliers against two sustained, internally consistent sequences. Test split/rejoin, a stationary cluster plus movement, trailing tracks and different reporting cadences. A parallel offset can also be positioning bias. Treat close pairs alone as weak evidence.
3. Group connected conflicts into episodes. Test whether excluding one suspect fix would resolve all conflicts before proposing a second stream. In a six-reading synthetic test, one spike explained five conflicting pairs. Two staggered tracks generated eight pairs and required at least three readings to account for them. This only measures graph structure. Several bad readings, clock bias or duplicate histories can have similar structure. No data is discarded.
4. Separate missing coverage, unusually long travel and implausibly short travel. Use comparable routes and modes with adequate coverage for estimated durations. Show “insufficient evidence” when sparse sampling prevents an estimate. Never draw a factual route across a gap.
5. Evaluate with reviewed positive and negative examples, separated by source and date. Track missed episodes, false alerts per day, unresolved rate, and attribution errors at crossings. Recheck with layers off, noise at multiple radii, identical timestamps, clipped date boundaries, incomplete pages and reversed response order.

## Keep the rest reachable

| Where | What belongs there |
| --- | --- |
| Header | Source, loaded date range, month focus and active filters. Independent date drafts permit temporarily reversed dates. Apply validates the pair. |
| Selection | Flag, note, save place, details. A flag identifies one observation or interval. A place has its own name, geometry, radius and match history. An activity needs an explicit start, end or chosen position. |
| Details | Source payload, recorded and verified locations, corrections, bulk selection and reversible device review. |
| Layers | Provider and available road, building, number, imagery, device, anomaly, saved place, heatmap and playback controls. A searched address remains separate from recorded data. |
| Graph and Analysis | Show evidence for each link, relationships between places, repeat visits and nearby message windows with source links. Separate time overlap from presence, authorship and inferred sentiment. Show denominators and missing coverage. |
| More views | Tables, summaries, charts, Compare, reports and export. Keep waiting work in a compact badge. |

## Validation boundary

The isolated interaction model was checked for selection, month switching, escaping, record identity, gap handling and annotation return paths. Live aggregate and window queries were read-only. The detailed private receipt belongs to TASK-29. Browser rendering, usability, deployed API parity and actual device identity remain unverified.
