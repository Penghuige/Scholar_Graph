# Phase 03 Verification Report

## Phase Goal
Add citation export (BibTeX/APA/MLA), paper comparison view, and citation path finding.

**Phase**: 03-citation-comparison
**Status**: COMPLETE

---

## Requirement Coverage

| Requirement ID | Description | PLAN(s) | Status |
|---|---|---|---|
| USER-05 | Export paper citation in BibTeX format | 03-PLAN-01, 03-PLAN-02 | VERIFIED |
| USER-06 | Export paper citation in APA and MLA formats | 03-PLAN-01, 03-PLAN-02 | VERIFIED |
| USER-07 | Select two papers and view side-by-side comparison | 03-PLAN-03 | VERIFIED |
| USER-08 | Find shortest citation path between two papers (OpenAlex only) | 03-PLAN-04 | VERIFIED |

All 4 requirement IDs are accounted for. Each requirement maps to at least one plan's `requirements_addressed` frontmatter field.

---

## Plan-by-Plan Must-Haves Verification

### 03-PLAN-01: Citation Export Backend

**Must-haves:**
- [x] `CitationFormatter` service exists with `format_bibtex`, `format_apa`, `format_mla`
  - **File**: `backend/app/services/citation_formatter.py`
  - **Verified**: Class `CitationFormatter` with all three methods present (lines 6-55)
  - Includes LaTeX escaping (`_escape_latex`), APA/MLA author name formatting, BibTeX key generation
- [x] `GET /api/papers/{paper_id}/cite` returns correctly formatted BibTeX/APA/MLA
  - **File**: `backend/app/api/routes.py`
  - **Verified**: `get_citation` handler at line 215, uses `Query("bibtex", regex="^(bibtex|apa|mla)$")`, calls `CitationFormatter` (line 227-229), returns `{"citation": ..., "format": ...}`
- [x] Graceful handling of missing optional fields (doi, venue)
  - **Verified**: `format_bibtex` uses `venue = paper.venue or "Preprint"` (line 24); doi line omitted if None (line 27-28)
  - APA/MLA omit venue line when None (lines 40-42, 51-52)

**Backend implementation: COMPLETE**

---

### 03-PLAN-02: Citation Copy UI

**Must-haves:**
- [x] "复制引用" button with format dropdown (BibTeX/APA/MLA) on paper detail card
  - **File**: `frontend/src/pages/DemoPaperPage.tsx`
  - **Verified**: Lines 496-515 — `<button className="citation-btn">复制引用 ▾</button>` with `<select>` for format
- [x] Toast "已复制到剪贴板" appears after successful copy
  - **File**: `frontend/src/components/Toast.tsx` + `useToast` hook
  - **Verified**: `useToast` returns `showToast`, DemoPaperPage calls `showToast("已复制到剪贴板")` on success (line 113)
- [x] Clipboard contains correctly formatted citation
  - **Verified**: `navigator.clipboard.writeText(result.citation)` at DemoPaperPage line 112
- [x] Graceful error message if API fails
  - **Verified**: catch block calls `showToast("复制引用失败，请重试")` (line 115)

**Additional verified files:**
- `frontend/src/api/client.ts`: `copyCitation(paperId, format)` function (lines 128-139)
- `frontend/src/styles.css`: `.citation-btn`, `.citation-format-select`, `.toast` styles
- Toast component auto-dismisses after 3s (line 9-11 in Toast.tsx)

**Frontend citation copy UI: COMPLETE**

---

### 03-PLAN-03: Paper Comparison Page

**Must-haves:**
- [x] `/demo/compare` page renders with two-panel layout
  - **File**: `frontend/src/App.tsx` line 14 — `<Route path="/demo/compare" element={<ComparePage />} />`
  - **Verified**: ComparePage has `.compare-layout` with two `.compare-panel` sections
- [x] Paper selection via search populates panels
  - **Verified**: `handleSearchA/B`, `handleSelectA/B` functions; `PaperList` component for candidate selection
  - URL params updated on paper change via `useEffect` (lines 62-67)
- [x] Shared topics/authors/references computed and displayed with "共同 N 篇" labels
  - **Verified**: Lines 182-203 — `sharedTopics`, `sharedAuthors`, `sharedRefs` computed via array intersection
  - Lines 353, 362, 375 — display with "共同 N 个/篇" labels
- [x] arXiv mode shows graceful "引用数据不可用" for shared references
  - **Verified**: `isArXivMode = !paperA?.openAlexId && !paperB?.openAlexId` (line 210)
  - Lines 226-237: arXiv banner with "引用路径需要 OpenAlex 数据源"
  - Line 372: "引用数据不可用" when `isArXivMode`
- [x] Per-paper citation copy button works in each panel
  - **Verified**: `PaperDetailCard` subcomponent (lines 450-518) has its own citation button with format dropdown
  - `handleCopyCitationA/B` functions call `copyCitation` and `showToast`
- [x] URL params pre-populate from graph node selection
  - **Verified**: Lines 46-59 — `useEffect` reads `paperA`/`paperB` search params, calls `resolvePaper`

**ComparePage: COMPLETE**

---

### 03-PLAN-04: Citation Path Finding

**Must-haves:**
- [x] BFS citation path algorithm correctly finds shortest directed path
  - **File**: `backend/app/api/routes.py` lines 233-275
  - **Verified**: BFS with `deque`, explores `referencedWorkIds` and `relatedWorkIds` as directed edges
- [x] Max depth cap of 10 hops prevents runaway
  - **Verified**: `if len(path) > 10: continue` at line 251
- [x] "查找引用路径" button disabled for arXiv papers with correct tooltip
  - **File**: `frontend/src/pages/ComparePage.tsx` lines 392-410
  - **Verified**: Conditional render — enabled only when `paperA?.openAlexId && paperB?.openAlexId`, disabled with `title="引用路径需要 OpenAlex 数据源"`
- [x] Path displayed as "Paper A → Paper C → Paper B" chain
  - **Verified**: Line 418 — `{citationPathResult.path.map((p) => p.id).join(" → ")}`
- [x] "在图谱中显示" highlights path nodes/edges in graph view
  - **Verified**:
    - `handleShowInGraph` at lines 175-179: navigates to `/demo/graph?highlight_path=...`
    - `DemoGraphPage.tsx` line 41: reads `highlight_path` param
    - `GraphView.tsx` lines 15-23, 71-72, 83-85: applies cyan border `#2aa9ba` to highlighted nodes, highlighted edge styling
- [x] Graceful "未找到引用路径" when no path exists
  - **Verified**: Lines 429-431 — `path.length > 0` ? path chain : `<p className="path-no-result">未找到引用路径</p>`

**Additional verified:**
- `CitationPathResponse` schema imported from `app.models.schemas`
- `fetchCitationPath` in `frontend/src/api/client.ts` (lines 146-163) with proper error handling
- API validates both IDs start with "W" (OpenAlex format) — line 240-241 in routes.py

**Citation path finding: COMPLETE**

---

## Requirement ID Cross-Reference

| Requirement | PLAN frontmatter | Requirements.md traceability |
|---|---|---|
| USER-05 | 03-PLAN-01: `requirements_addressed: [USER-05, USER-06]`; 03-PLAN-02: same | Row 67: USER-05 — Phase 3 — verified |
| USER-06 | 03-PLAN-01: `requirements_addressed: [USER-05, USER-06]`; 03-PLAN-02: same | Row 68: USER-06 — Phase 3 — verified |
| USER-07 | 03-PLAN-03: `requirements_addressed: [USER-07]` | Row 69: USER-07 — Phase 3 — verified |
| USER-08 | 03-PLAN-04: `requirements_addressed: [USER-08]` | Row 70: USER-08 — Phase 3 — verified |

All 4 IDs appear in both the PLAN files' `requirements_addressed` field and in REQUIREMENTS.md traceability table.

---

## Summary

| Check | Result |
|---|---|
| All requirement IDs accounted for | PASS — 4/4 |
| All must-haves implemented | PASS — 14/14 |
| Backend citation formatter | PASS |
| Citation copy API (copyCitation + /cite endpoint) | PASS |
| Toast notification | PASS |
| Paper comparison page (/demo/compare) | PASS |
| Citation path BFS endpoint | PASS |
| Path highlight in graph view | PASS |
| arXiv graceful message (USER-08 constraint) | PASS |
| No plan deviations | PASS — all 4 summaries report "None" |

**Phase 03 goal: ACHIEVED**