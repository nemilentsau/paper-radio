# arXiv Latest PDF Resolution Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve exact latest arXiv versions from metadata and recover safely when one official PDF endpoint fails.

**Architecture:** Atom parsing will retain the version only in `pdf_url`; stable paper identity remains unchanged. Source fetching will build a small ordered URL list from the declared URL, an exact metadata-resolved URL, and the equivalent official export mirror, stopping at the first valid PDF and persisting that successful URL.

**Tech Stack:** Python 3.12, urllib, ElementTree, unittest, uv, Ruff, Pyright.

---

### Task 1: Preserve the exact Atom PDF version

**Files:**
- Modify: `paper_radio/discovery/arxiv.py`
- Test: `tests/test_arxiv.py`

- [ ] **Step 1: Change the Atom parser test to require a versioned PDF URL**

```python
self.assertEqual(papers[0].pdf_url, "https://arxiv.org/pdf/2604.01694v2")
```

- [ ] **Step 2: Run the focused test and verify it fails**

Run: `uv run python -m unittest tests.test_arxiv.ArxivTest.test_parse_arxiv_atom_returns_paper_records -v`
Expected: FAIL because the current parser returns the unversioned URL.

- [ ] **Step 3: Preserve the raw versioned ID for URL construction**

Add a helper that reads the final Atom ID path component without normalization. Continue using the normalized
ID for `source_id` and `paper_id`, but pass the raw versioned ID to `_entry_pdf_url`.

- [ ] **Step 4: Run the focused test and verify it passes**

Run: `uv run python -m unittest tests.test_arxiv.ArxivTest.test_parse_arxiv_atom_returns_paper_records -v`
Expected: PASS.

### Task 2: Resolve and retry the latest exact PDF source

**Files:**
- Modify: `paper_radio/discovery/source_fetch.py`
- Test: `tests/test_source_fetch.py`

- [ ] **Step 1: Add failing outcome tests for exact-version and mirror recovery**

Use injected fetch and resolver functions to assert written PDF/fulltext contents and the persisted `pdf_url`.
Cover a legacy alias that resolves to `v1`, and a canonical `v1` failure that succeeds through the export mirror.

- [ ] **Step 2: Run the source-fetch tests and verify the new tests fail**

Run: `uv run python -m unittest tests.test_source_fetch -v`
Expected: FAIL because `fetch_paper_source` currently attempts one URL only.

- [ ] **Step 3: Implement the ordered URL candidates**

Resolve the exact current Atom record through `build_arxiv_id_url`, `fetch_text`, and `parse_arxiv_atom`.
Deduplicate URL candidates, transform only arXiv PDF hosts to the official export mirror, and preserve the
existing atomic-write boundary. Update the paper record with the successful URL.

- [ ] **Step 4: Preserve the all-fail behavior**

Adapt the existing failure test to inject a deterministic resolver. Assert that the aggregated failure remains
a `SourceFetchError` and that no full-text path exists.

- [ ] **Step 5: Run focused tests**

Run: `uv run python -m unittest tests.test_arxiv tests.test_source_fetch -v`
Expected: PASS.

### Task 3: Verify, integrate, and resume production

**Files:**
- Verify all modified code and tests.

- [ ] **Step 1: Run repository gates**

Run: `uv run ruff check .`
Expected: exit 0.

Run: `uv run pyright`
Expected: 0 errors.

Run: `uv run python -m unittest discover -s tests -v`
Expected: all tests pass.

- [ ] **Step 2: Commit and integrate the isolated fix**

Commit only the design, plan, source, and tests on `codex/arxiv-latest-pdf-fallback`, then merge the branch into
`main` without staging or modifying the live episode artifacts.

- [ ] **Step 3: Resume the same production command**

Run the uncapped 2026-07-14 Frontier `daily-run` again without `--fresh`. Verify that it reuses the enriched
565-paper batch and validated 10-paper shortlist, fetches the exact latest paper source, completes all reviews,
selects the episode portfolio without a hardcoded count, and publishes a validating audit capsule.

