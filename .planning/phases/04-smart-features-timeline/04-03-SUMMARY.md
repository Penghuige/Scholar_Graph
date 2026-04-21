---
phase: "04"
plan: "03"
subsystem: frontend
tags: [timeline, visualization, viz-01]
requires: [VIZ-01]
provides: []
affects: [timeline-chart]
tech-stack:
  added: [TimelineChart, ECharts bar chart]
  patterns: [collapsible-section, client-side-filtering]
key-files:
  created: [frontend/src/components/TimelineChart.tsx]
  modified: [frontend/src/pages/DemoGraphPage.tsx, frontend/src/lib/graphFilters.ts, frontend/src/styles.css]
key-decisions:
  - Timeline embedded in DemoGraphPage collapsible section (D-09)
  - Year distribution from filteredGraph.nodes (reflects existing filters)
  - Click bar toggles exact year filter, click same bar clears (D-11)
  - "显示全部" resets year filter (D-12)
  - Active year shown as chip with × to clear
  - Purple (#c95aa5) for active year, teal (#2aa9ba) for others
requirements-completed: [VIZ-01]
duration: ~2 min
completed: "2026-04-21T22:02:00.000Z"
---

# Phase 04 Plan 03: Timeline Visualization

## What Was Built

**`TimelineChart` component** embedded in `DemoGraphPage`:

- ECharts bar chart showing year distribution of papers in the graph
- Collapsible section with "论文时间线" header and ▼/▶ toggle
- Bars colored purple when active year, teal otherwise
- Clicking a bar filters graph to that year; clicking again clears
- "显示全部" button resets the year filter
- Active year shown as purple chip with × close button
- Empty state: "当前图谱暂无年份数据。" when no year data
- `GraphFilters.year` exact-match filter added to `applyGraphFilters`

## Phase Status

Phase 4 (Smart Features & Timeline) — all 3 plans complete:
- 04-01: Semantic search + recommendations backend ✓
- 04-02: Recommendations frontend page ✓
- 04-03: Timeline visualization ✓

Ready for verification.
