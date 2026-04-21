# Phase 3: Citation & Comparison - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-21
**Phase:** 03-citation-comparison
**Areas discussed:** Citation export location, Comparison page structure, Citation path implementation, Source-specific messaging

---

## 1. Citation Export — Where Does the Copy Button Live?

| Option | Description | Selected |
|--------|-------------|----------|
| Copy button per paper | Backend API endpoint + frontend copy/download button — same pattern as bookmarks toggle | ✓ |
| Dedicated citation panel | Backend API + dedicated panel in detail view with all three formats visible | |
| Context menu on paper cards | Right-click or hover menu on any paper in search results, comparison, or bookmarks | |

**User's choice:** Copy button per paper — action button on paper detail card with format dropdown (BibTeX/APA/MLA), BibTeX default.

---

## 2. Comparison Page — What Does the Comparison Show?

| Option | Description | Selected |
|--------|-------------|----------|
| Two-panel comparison page | Backend API + dedicated "Compare Papers" page with two-panel selection and comparison display | ✓ |
| From graph view | Pick two nodes → "Compare" button appears | |
| From bookmark list | Select from bookmark list | |

**User's choice:** Dedicated comparison page with two search/select panels, showing abstract, topics overlap, shared authors, shared references. Graceful handling for arXiv reference data.

**Notes:** arXiv reference data should show "引用数据不可用" not a blocker.

---

## 3. Citation Path — How Should It Work?

| Option | Description | Selected |
|--------|-------------|----------|
| BFS on citation graph | Use OpenAlex citation network with graceful fallback when paper isn't in OpenAlex | ✓ |
| Standalone path page | Dedicated citation path page with two paper search inputs | |
| From graph view | Click paper A → click paper B → "Find path" action | |

**User's choice:** From comparison page between the two selected papers. BFS finds shortest directed citation path. Output as textual chain plus highlight on graph.

**Notes:** Path from comparison page (D-08). BFS on directed citation graph (D-09). Output: textual chain + "在图谱中显示" button (D-10).

---

## 4. Source-Specific Messaging — How to Handle arXiv vs OpenAlex?

| Option | Description | Selected |
|--------|-------------|----------|
| Source-specific messaging | Show "not available in arXiv mode" when user switches to arXiv source | ✓ |
| Graceful fallback only | Attempt path find, return error with explanation | |
| Hide the feature entirely | Don't show citation path option in arXiv mode | |

**User's choice:** Disabled button + tooltip in arXiv mode. Comparison page shows dismissible banner: "引用路径需要 OpenAlex 数据源" with "切换数据源" action button.

---

## Claude's Discretion

All gray areas discussed — no decisions left to Claude.

---

## Deferred Ideas

None — discussion stayed within phase scope.