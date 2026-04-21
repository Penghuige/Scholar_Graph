# Phase 4: Smart Features & Timeline - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-21
**Phase:** 04-smart-features-timeline
**Areas discussed:** Semantic search activation, Recommendations engine, Recommendations placement, Timeline visualization

---

## Semantic Search Activation

| Option | Description | Selected |
|--------|-------------|----------|
| Always on (lazy load) | Model loads on first semantic search request. Toggle in UI to enable/disable. Simple UX. | ✓ |
| Toggle in settings | Persistent on/off toggle in a settings area. User opts in explicitly. | |
| Data source gated | Only available in OpenAlex mode (has richer text). arXiv stays with TF cosine. | |

**User's choice:** Always on (lazy load)
**Notes:** No user-facing toggle. Sentence-transformers loads on first semantic search request and stays in memory.

---

## Recommendations Engine

| Option | Description | Selected |
|--------|-------------|----------|
| Bookmarks only | Recommendations derived from bookmarked papers only. Cleaner signal, smaller corpus. | ✓ |
| Bookmarks + search history | Both signals combined — papers from bookmarks AND from search queries. More diverse. | |
| All visited papers | Every paper the user has viewed (via session history). Most data but includes casual browsing. | |

**User's choice:** Bookmarks only
**Notes:** Clean, high-intent signal. User explicitly bookmarked papers they care about.

---

## Recommendations Placement

| Option | Description | Selected |
|--------|-------------|----------|
| New /recommend page | Dedicated route at /demo/recommend. Full page focused on recommendations. | ✓ |
| Tab on BookmarksPage | BookmarksPage gets a second tab: Bookmarks \| Recommendations. Keeps context together. | |
| Sidebar on DemoGraphPage | Appears in the left sidebar of the graph view. Contextual while exploring. | |

**User's choice:** New /recommend page
**Notes:** Dedicated route for recommendations, separate from bookmarks.

---

## Timeline Visualization

| Option | Description | Selected |
|--------|-------------|----------|
| Inside DemoGraphPage | Collapsible section above the graph. Always visible when viewing a graph. | ✓ |
| Toggle overlay | Floating button to show/hide timeline as an overlay on top of the graph. | |
| Separate /timeline page | Dedicated route showing all papers' year distribution. Click-to-filter drills down. | |

**User's choice:** Inside DemoGraphPage
**Notes:** Timeline as a collapsible section above the graph, keeps all visualization context together.

---

## Claude's Discretion

The following were left to Claude's judgment during planning/implementation:
- Exact embedding model choice (sentence-transformers model variant)
- Bar chart styling (colors, hover behavior)
- Similarity score display format
- Recommendations page layout (card grid vs list)
- Year binning strategy (single year vs ranges for dense distributions)

---

*Phase: 04-smart-features-timeline*
*Discussion completed: 2026-04-21*
