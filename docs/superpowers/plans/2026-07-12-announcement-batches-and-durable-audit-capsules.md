# Announcement Batches and Durable Audit Capsules Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace UTC-calendar discovery with exact arXiv listing batches, publish self-contained durable episode audit capsules, reset stale editorial history, and regenerate one Frontier and one Applied episode for the 2026-07-10 listing.

**Architecture:** Introduce a timezone-aware `AnnouncementBatch` boundary and pass it through preset discovery, candidate receipts, and daily production. Build a validated per-episode audit capsule from the complete discovered-ID universe, every full review, selection output, compact paper snapshots, and a run receipt; historical audit and the frontend read only this committed capsule. Perform the destructive reset and two production runs only after all code, filesystem, and tracked-files-only tests pass.

**Tech Stack:** Python 3.12, `zoneinfo`, PyYAML, dataclasses, JSON/JSONL filesystem artifacts, atomic `os.replace`, `unittest`, Ruff, Pyright, Next.js 16, React 19, TypeScript.

---

## File map

Create:

- `paper_radio/discovery/announcement_batches.py` — listing-date schedule resolution and explicit deferred overrides.
- `config/arxiv_announcement_schedule.yaml` — Eastern cutoff, closed announcement dates, and explicit overrides.
- `paper_radio/episodes/audit_capsule.py` — capsule paths, builders, validators, digests, and atomic publication.
- `paper_radio/episodes/reset.py` — owned-path baseline reset preview and execution.
- `tests/test_announcement_batches.py` — weekday, DST, weekend, and deferred schedule tests.
- `tests/test_audit_capsule.py` — capsule completeness, digest, atomicity, and replacement tests.
- `tests/test_editorial_tracked_only.py` — clean-clone read-path integration.

Modify:

- `paper_radio/discovery/arxiv.py` — explicit timestamp-interval query builder.
- `paper_radio/discovery/presets.py` — announcement-batch discovery and full universe capture.
- `paper_radio/records/candidates.py` — retain source universe before prior-episode filtering.
- `paper_radio/episodes/daily.py` — listing-date identity, safe staging, capsule assembly, and protected fresh cleanup.
- `paper_radio/episodes/planning.py` — downstream jobs cite capsule review snapshots.
- `paper_radio/episodes/audit.py` — validate durable capsule instead of transient job manifests.
- `paper_radio/editorial/index.py` — aggregate paper rows from committed capsules.
- `paper_radio/cli.py` — listing-date and explicit reset interfaces.
- `apps/editorial/lib/types.ts` — capsule-backed paper provenance types.
- `apps/editorial/app/episodes/[date]/[slug]/page.tsx` — load selected review from the capsule.
- `tests/test_arxiv.py`, `tests/test_discovery_presets.py`, `tests/test_daily_run.py`, `tests/test_episode_planning.py`, `tests/test_episode_audit.py`, `tests/test_editorial.py`, and `tests/test_cli.py` — replace transient assumptions and cover new branches.
- `.gitignore`, `AGENTS.md`, `README.md`, and `docs/human-in-the-loop.md` — durable/transient policy and commands.

Delete during the final reset task only:

- existing dated episode directories;
- existing `data/memory/cards/**/*.md`;
- rows in `data/series/episode_angles.jsonl` and `data/editorial/*.jsonl`;
- ignored runtime caches enumerated by the reset preview.

## Task 1: Add the announcement-batch date model

**Files:**

- Create: `paper_radio/discovery/announcement_batches.py`
- Create: `config/arxiv_announcement_schedule.yaml`
- Create: `tests/test_announcement_batches.py`

- [ ] **Step 1: Write failing schedule tests**

Create tests for the five weekday mappings, weekend rejection, July daylight time, January standard time, a DST transition week, and a closed announcement date without an override. Use exact UTC expectations rather than mock-call assertions.

```python
class AnnouncementBatchTest(unittest.TestCase):
    def test_friday_listing_uses_wednesday_to_thursday_eastern_cutoff(self):
        batch = resolve_announcement_batch(Path('config/arxiv_announcement_schedule.yaml'), '2026-07-10')
        self.assertEqual(batch.submitted_at_start, '2026-07-08T18:00:00Z')
        self.assertEqual(batch.submitted_at_end, '2026-07-09T17:59:59Z')

    def test_tuesday_listing_contains_weekend_interval(self):
        batch = resolve_announcement_batch(Path('config/arxiv_announcement_schedule.yaml'), '2026-07-14')
        self.assertEqual(batch.submitted_at_start, '2026-07-10T18:00:00Z')
        self.assertEqual(batch.submitted_at_end, '2026-07-13T17:59:59Z')

    def test_weekend_listing_date_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'listing date must be Monday through Friday'):
            resolve_announcement_batch(Path('config/arxiv_announcement_schedule.yaml'), '2026-07-12')

    def test_closed_announcement_requires_explicit_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            schedule = Path(tmp) / 'schedule.yaml'
            schedule.write_text(
                'timezone: America/New_York\ncutoff: 14:00\nclosed_announcement_dates:\n  - 2026-07-09\nlisting_overrides: {}\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(ValueError, 'explicit listing override'):
                resolve_announcement_batch(schedule, '2026-07-10')
```

- [ ] **Step 2: Run the new tests and verify they fail**

Run:

```bash
uv run python -m unittest tests.test_announcement_batches -v
```

Expected: import failure for `paper_radio.discovery.announcement_batches`.

- [ ] **Step 3: Implement the immutable batch and resolver**

Implement one focused module with these public interfaces:

```python
@dataclass(frozen=True)
class AnnouncementBatch:
    listing_date: str
    submitted_at_start: str
    submitted_at_end: str
    timezone: str
    schedule_kind: str
    deferred_reason: str = ''

    def arxiv_bounds(self) -> tuple[str, str]:
        return (
            datetime.fromisoformat(self.submitted_at_start.replace('Z', '+00:00')).strftime('%Y%m%d%H%M'),
            datetime.fromisoformat(self.submitted_at_end.replace('Z', '+00:00')).strftime('%Y%m%d%H%M'),
        )


def resolve_announcement_batch(schedule_path: Path, listing_date: str) -> AnnouncementBatch:
    config = yaml.safe_load(schedule_path.read_text(encoding='utf-8'))
    listing = date.fromisoformat(listing_date)
    if listing.weekday() > 4:
        raise ValueError('listing date must be Monday through Friday')
    override = config.get('listing_overrides', {}).get(listing_date)
    if override is not None:
        start = datetime.fromisoformat(str(override['submitted_at_start']).replace('Z', '+00:00'))
        end = datetime.fromisoformat(str(override['submitted_at_end']).replace('Z', '+00:00'))
        if start > end:
            raise ValueError('listing override start must not exceed end')
        return AnnouncementBatch(
            listing_date=listing_date,
            submitted_at_start=start.astimezone(UTC).isoformat().replace('+00:00', 'Z'),
            submitted_at_end=end.astimezone(UTC).isoformat().replace('+00:00', 'Z'),
            timezone=str(config['timezone']),
            schedule_kind='deferred',
            deferred_reason=str(override['reason']),
        )
    start_offset, end_offset, announcement_offset = {
        0: (-4, -3, -1),
        1: (-4, -1, -1),
        2: (-2, -1, -1),
        3: (-2, -1, -1),
        4: (-2, -1, -1),
    }[listing.weekday()]
    announcement_date = listing + timedelta(days=announcement_offset)
    if announcement_date.isoformat() in set(config.get('closed_announcement_dates', [])):
        raise ValueError('closed announcement requires explicit listing override')
    zone = ZoneInfo(str(config['timezone']))
    cutoff = time.fromisoformat(str(config['cutoff']))
    start_local = datetime.combine(listing + timedelta(days=start_offset), cutoff, zone)
    end_local = datetime.combine(listing + timedelta(days=end_offset), cutoff, zone) - timedelta(seconds=1)
    return AnnouncementBatch(
        listing_date=listing_date,
        submitted_at_start=start_local.astimezone(UTC).isoformat().replace('+00:00', 'Z'),
        submitted_at_end=end_local.astimezone(UTC).isoformat().replace('+00:00', 'Z'),
        timezone=zone.key,
        schedule_kind='normal',
    )
```

Use `datetime.combine`, `ZoneInfo('America/New_York')`, and `astimezone(UTC)`. Represent the inclusive end as one second before the ending cutoff. Validate the YAML types and reject malformed time strings, duplicate overrides, inverted bounds, and overrides whose `listing_date` does not match the key.

Seed `config/arxiv_announcement_schedule.yaml` with `2026-01-01`, `2026-01-19`, `2026-06-19`, `2026-07-03`, `2026-09-07`, `2026-11-26`, `2026-12-25`, `2026-12-29`, and `2026-12-31` as the official 2026 closed dates, plus an empty `listing_overrides` mapping. Do not guess deferred bounds; a closed date without an override must fail closed.

- [ ] **Step 4: Run focused tests and static checks**

```bash
uv run python -m unittest tests.test_announcement_batches -v
uv run ruff check paper_radio/discovery/announcement_batches.py tests/test_announcement_batches.py
uv run pyright paper_radio/discovery/announcement_batches.py tests/test_announcement_batches.py
```

Expected: all schedule tests pass; Ruff and Pyright exit zero.

- [ ] **Step 5: Commit**

```bash
git add config/arxiv_announcement_schedule.yaml paper_radio/discovery/announcement_batches.py tests/test_announcement_batches.py
git commit -m 'Add arXiv announcement batch model'
```

## Task 2: Query exact timestamp intervals

**Files:**

- Modify: `paper_radio/discovery/arxiv.py:91-108`
- Modify: `tests/test_arxiv.py:90-110`

- [ ] **Step 1: Replace the production-boundary test with an interval test**

Keep the existing calendar-day helper as diagnostic compatibility, and add:

```python
def test_build_submitted_interval_query_uses_exact_announcement_bounds(self):
    query = build_submitted_interval_filtered_search_query(
        'cat:cs.LG OR cat:cs.CL OR cat:cs.AI',
        '202607081800',
        '202607091759',
    )
    self.assertEqual(
        query,
        '(cat:cs.LG OR cat:cs.CL OR cat:cs.AI) AND submittedDate:[202607081800 TO 202607091759]',
    )

def test_build_submitted_interval_query_rejects_inverted_bounds(self):
    with self.assertRaisesRegex(ValueError, 'start must not exceed end'):
        build_submitted_interval_filtered_search_query('cat:cs.LG', '202607091759', '202607081800')
```

Also test malformed 12-digit values and blank search queries as distinct branches.

- [ ] **Step 2: Run the focused test and verify failure**

```bash
uv run python -m unittest tests.test_arxiv.ArxivTest.test_build_submitted_interval_query_uses_exact_announcement_bounds -v
```

Expected: import or attribute failure for the new builder.

- [ ] **Step 3: Implement the interval builder**

```python
ARXIV_DATE_BOUND_RE = re.compile(r'^\d{12}$')


def build_submitted_interval_filtered_search_query(search_query: str, start: str, end: str) -> str:
    if not search_query.strip():
        raise ValueError('search_query is required')
    if not ARXIV_DATE_BOUND_RE.fullmatch(start) or not ARXIV_DATE_BOUND_RE.fullmatch(end):
        raise ValueError('submitted-date bounds must be 12 digits')
    if start > end:
        raise ValueError('submitted-date start must not exceed end')
    return f'({search_query}) AND submittedDate:[{start} TO {end}]'
```

Refactor `build_submitted_date_filtered_search_query()` to call this helper with its existing midnight bounds so diagnostic behavior remains explicit and tested.

- [ ] **Step 4: Run the complete arXiv test module**

```bash
uv run python -m unittest tests.test_arxiv -v
uv run ruff check paper_radio/discovery/arxiv.py tests/test_arxiv.py
uv run pyright paper_radio/discovery/arxiv.py tests/test_arxiv.py
```

Expected: all tests and checks pass.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/arxiv.py tests/test_arxiv.py
git commit -m 'Query exact arXiv submission intervals'
```

## Task 3: Capture the complete preset universe

**Files:**

- Modify: `paper_radio/discovery/presets.py:140-330`
- Modify: `paper_radio/records/candidates.py:50-105`
- Modify: `tests/test_discovery_presets.py`

- [ ] **Step 1: Write failing completeness and stability tests**

Add tests proving that one announcement batch exhausts every configured query, retains IDs excluded by prior use in a universe receipt, and does not use `min_candidates` to stop query coverage.

```python
def test_listing_batch_exhausts_every_query_and_preserves_excluded_ids(self):
    batch = AnnouncementBatch(
        listing_date='2026-07-10',
        submitted_at_start='2026-07-08T18:00:00Z',
        submitted_at_end='2026-07-09T17:59:59Z',
        timezone='America/New_York',
        schedule_kind='normal',
    )
    # Return one overlapping paper and one previously used paper from fixtures.
    result = fetch_candidates_for_preset(
        root,
        overlapping_preset(),
        run_date='2026-07-10',
        announcement_batch=batch,
        processed_paper_ids={'arxiv-2607.00002'},
    )
    universe = json.loads(result.universe_path.read_text(encoding='utf-8'))
    candidates = json.loads(result.json_path.read_text(encoding='utf-8'))
    self.assertEqual([row['paper_id'] for row in universe['papers']], ['arxiv-2607.00001', 'arxiv-2607.00002'])
    self.assertEqual(universe['papers'][1]['exclusion_reason'], 'prior_episode_use')
    self.assertEqual([row['paper_id'] for row in candidates], ['arxiv-2607.00001'])
```

Add an idempotence test that repeats the same fixture run and asserts byte-identical universe JSON. Keep one test for explicit `candidate_date` diagnostic compatibility.

- [ ] **Step 2: Run the tests and verify failure**

```bash
uv run python -m unittest tests.test_discovery_presets -v
```

Expected: `announcement_batch` is not accepted and `CandidatePaths` has no `universe_path`.

- [ ] **Step 3: Extend candidate result and discovery metadata**

Change `CandidatePaths` to:

```python
@dataclass(frozen=True)
class CandidatePaths:
    json_path: Path
    markdown_path: Path
    universe_path: Path | None = None
```

Add `announcement_batch: AnnouncementBatch | None = None` to `fetch_candidates_for_preset()`. Reject simultaneous `candidate_date` and `announcement_batch`. For batch mode:

- build every query with `build_submitted_interval_filtered_search_query()`;
- exhaust all pages for every query;
- collect and deduplicate before applying processed-paper exclusions;
- sort universe rows by paper ID;
- record all query memberships and explicit exclusion reasons;
- write runtime `data/candidates/<listing-date>/<source>.universe.json`; and
- write the filtered full candidate records to the existing JSON/Markdown paths.

Use `json.dumps(receipt, indent=2, sort_keys=True, ensure_ascii=False) + '\n'` for deterministic receipts. Include bounds, preset/config digest, query digests, raw counts, deduplicated count, eligible count, and an ordered-row SHA-256 digest.

- [ ] **Step 4: Run discovery and candidate tests**

```bash
uv run python -m unittest tests.test_candidates tests.test_discovery_presets -v
uv run ruff check paper_radio/discovery/presets.py paper_radio/records/candidates.py tests/test_discovery_presets.py
uv run pyright paper_radio/discovery/presets.py paper_radio/records/candidates.py tests/test_discovery_presets.py
```

Expected: all tests pass and the universe is stable across repeated runs.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/presets.py paper_radio/records/candidates.py tests/test_discovery_presets.py
git commit -m 'Capture complete announcement candidate universes'
```

## Task 4: Make listing date the production identity

**Files:**

- Modify: `paper_radio/cli.py:65-100,207-230,450-510`
- Modify: `paper_radio/episodes/daily.py:575-650`
- Modify: `paper_radio/discovery/presets.py`
- Modify: `tests/test_cli.py`
- Modify: `tests/test_daily_run.py`

- [ ] **Step 1: Write failing CLI and daily-run tests**

Cover these branches:

- production `daily-run` requires `--listing-date` unless `--candidate-path` is an explicit diagnostic fixture;
- mixing listing date and candidate date fails;
- a July 12 execution with July 10 listing writes under `episodes/2026-07-10` and `data/candidates/2026-07-10`;
- the default title contains July 10, not July 12; and
- `max_candidates_per_query` is rejected when listing-date production is active.

```python
def test_daily_run_uses_listing_date_for_episode_identity(self):
    report = run_daily(
        root=root,
        run_date='2026-07-12',
        listing_date='2026-07-10',
        preset_name='frontier',
        agent='codex',
    )
    self.assertEqual(report.run_date, '2026-07-12')
    self.assertEqual(report.listing_date, '2026-07-10')
    self.assertEqual(report.episode_path, Path('episodes/2026-07-10/01_frontier_ml_roundup'))
```

- [ ] **Step 2: Run the focused tests and verify failure**

```bash
uv run python -m unittest tests.test_cli tests.test_daily_run -v
```

Expected: missing `listing_date` parameter and parser option failures.

- [ ] **Step 3: Thread listing date through production**

Add `listing_date: str | None` to `run_daily()` and `DailyRunReport`. Resolve it through `resolve_announcement_batch()`. Use listing date for episode path, candidate storage, title template, episode ID, applied artifact namespace, and candidate receipt. Preserve `run_date` only for `executed_at`, usage, and runtime logs.

Expose:

```text
paper-radio candidate-preset --listing-date YYYY-MM-DD --preset frontier|applied
paper-radio daily-run --listing-date YYYY-MM-DD --preset frontier|applied --agent codex|claude
```

Keep `--candidate-date` only on `candidate-preset` and mark it diagnostic in help text. Remove it from production `daily-run` or make the parser reject it before dispatch. Make `--max-candidates-per-query` parser validation fail for production listing runs rather than merely documenting the flag as testing-only.

- [ ] **Step 4: Run CLI and daily-run tests**

```bash
uv run python -m unittest tests.test_cli tests.test_daily_run -v
uv run ruff check paper_radio/cli.py paper_radio/episodes/daily.py tests/test_cli.py tests/test_daily_run.py
uv run pyright paper_radio/cli.py paper_radio/episodes/daily.py tests/test_cli.py tests/test_daily_run.py
```

Expected: production identity and invalid-combination tests pass.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/cli.py paper_radio/episodes/daily.py paper_radio/discovery/presets.py tests/test_cli.py tests/test_daily_run.py
git commit -m 'Use arXiv listing dates for production episodes'
```

## Task 5: Build and validate durable audit capsules

**Files:**

- Create: `paper_radio/episodes/audit_capsule.py`
- Create: `tests/test_audit_capsule.py`

- [ ] **Step 1: Write failing capsule contract tests**

Use realistic review and selection fixtures. Test missing output, complete output, mismatched review IDs, selected/rejected overlap, unaccounted reviewed papers, manifest-order mismatch, deterministic digests, and a second identical build.

```python
def test_capsule_requires_selection_to_partition_every_review(self):
    fixture = write_capsule_fixture(root, reviewed_ids=['paper-a', 'paper-b'])
    fixture.selection['rejected_papers'] = []
    with self.assertRaisesRegex(AuditCapsuleError, 'does not account for reviewed papers: paper-b'):
        stage_audit_capsule_evidence(**fixture.stage_kwargs())

def test_capsule_contains_exact_review_bytes_for_selected_and_rejected_papers(self):
    fixture = write_capsule_fixture(root)
    capsule = stage_audit_capsule_evidence(**fixture.stage_kwargs())
    self.assertEqual(
        (capsule.reviews_dir / 'paper-b.json').read_bytes(),
        (root / 'data/reviews/paper-b.json').read_bytes(),
    )
```

- [ ] **Step 2: Run tests and verify import failure**

```bash
uv run python -m unittest tests.test_audit_capsule -v
```

Expected: import failure for `paper_radio.episodes.audit_capsule`.

- [ ] **Step 3: Implement capsule paths, snapshots, validation, and hashes**

Provide these public interfaces:

```python
class AuditCapsuleError(ValueError):
    pass


@dataclass(frozen=True)
class AuditCapsulePaths:
    root: Path
    candidate_universe: Path
    reviewed_papers: Path
    reviews_dir: Path
    selection: Path
    run_receipt: Path


def stage_audit_capsule_evidence(
    project_root: Path,
    episode_path: Path,
    candidate_universe_path: Path,
    reviewed_paper_ids: list[str],
    selection_path: Path,
) -> AuditCapsulePaths:
    paths = audit_capsule_paths(project_root, episode_path)
    selection = read_json(selection_path)
    snapshots = [build_reviewed_paper_snapshot(project_root, paper_id) for paper_id in reviewed_paper_ids]
    validate_review_partition(reviewed_paper_ids, selection)
    paths.reviews_dir.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(candidate_universe_path, paths.candidate_universe)
    write_json(paths.reviewed_papers, snapshots)
    write_json(paths.selection, selection)
    for paper_id in reviewed_paper_ids:
        validate_review_file(project_root, paper_id)
        shutil.copyfile(
            project_root / 'data' / 'reviews' / f'{paper_id}.json',
            paths.reviews_dir / f'{paper_id}.json',
        )
    return paths


def finalize_audit_capsule(
    project_root: Path,
    episode_path: Path,
    usage_summary: Mapping[str, object],
    usage_log_path: Path,
    agent: str,
) -> AuditCapsulePaths:
    paths = audit_capsule_paths(project_root, episode_path)
    write_json(
        paths.run_receipt,
        build_run_receipt(project_root, episode_path, usage_summary, usage_log_path, agent, paths),
    )
    errors = validate_audit_capsule(project_root, episode_path)
    if errors:
        raise AuditCapsuleError('\n'.join(errors))
    return paths


def validate_audit_capsule(project_root: Path, episode_path: Path) -> list[str]:
    paths = audit_capsule_paths(project_root, episode_path)
    errors = required_capsule_path_errors(paths)
    if errors:
        return errors
    universe = read_json(paths.candidate_universe)
    snapshots = read_json(paths.reviewed_papers)
    selection = read_json(paths.selection)
    receipt = read_json(paths.run_receipt)
    errors.extend(candidate_universe_errors(universe))
    errors.extend(review_snapshot_errors(paths, snapshots))
    errors.extend(selection_partition_errors(snapshots, selection))
    errors.extend(manifest_selection_errors(project_root, episode_path, selection))
    errors.extend(run_receipt_errors(paths, receipt))
    return errors
```

Implement every private helper named by the orchestration above in the same module. Compact reviewed-paper snapshots come from `PaperRecord` without abstract, local cache paths, or enrichment payload. Hash source PDF/fulltext only when present. Copy review bytes exactly after `validate_review_file()`. Normalize and validate the selection object using the existing episode-selection validator. `stage_audit_capsule_evidence()` creates the review inputs needed by downstream jobs but does not claim completion. `finalize_audit_capsule()` reads the usage JSONL records, writes the schema-versioned receipt, and performs full manifest/downstream validation only after all jobs finish.

Do not include `run_receipt.json` in its own digest map. Validate paths with existing project-path helpers and reject symlinks or escapes.

- [ ] **Step 4: Run capsule tests and static checks**

```bash
uv run python -m unittest tests.test_audit_capsule -v
uv run ruff check paper_radio/episodes/audit_capsule.py tests/test_audit_capsule.py
uv run pyright paper_radio/episodes/audit_capsule.py tests/test_audit_capsule.py
```

Expected: every contract, failure, and idempotence test passes.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/episodes/audit_capsule.py tests/test_audit_capsule.py
git commit -m 'Add durable episode audit capsules'
```

## Task 6: Publish episodes transactionally

**Files:**

- Modify: `paper_radio/episodes/audit_capsule.py`
- Modify: `paper_radio/episodes/daily.py`
- Modify: `tests/test_audit_capsule.py`
- Modify: `tests/test_daily_run.py`

- [ ] **Step 1: Write failing filesystem transaction tests**

Test missing final output, existing final output, identical retry, stale replacement, assembly failure, validation failure, and atomic rename failure. Assertions must inspect files and bytes, not mock calls.

```python
def test_failed_publication_leaves_existing_episode_unchanged(self):
    final_episode = root / 'episodes/2026-07-10/01_frontier_ml_roundup'
    final_episode.mkdir(parents=True)
    (final_episode / 'sentinel').write_text('original', encoding='utf-8')
    with self.assertRaisesRegex(FileExistsError, 'explicit replacement'):
        publish_staged_episode(root, staged_episode, final_episode.relative_to(root))
    self.assertEqual((final_episode / 'sentinel').read_text(encoding='utf-8'), 'original')
```

- [ ] **Step 2: Run transaction tests and verify failure**

```bash
uv run python -m unittest tests.test_audit_capsule tests.test_daily_run -v
```

Expected: missing publication transaction interfaces.

- [ ] **Step 3: Implement a project-root staging transaction**

Add an `EpisodePublicationTransaction` that creates `.paper-radio/staging/<run-id>/` under the real project root, seeds required tracked configuration and current memory state, and exposes a staging project root whose logical episode path remains `episodes/<listing-date>/<slug>`. Discovery/review caches stay in the real root; after selection, copy only declared inputs needed by downstream jobs into the staging root.

Run manifest creation, downstream episode jobs, capsule assembly, and capsule validation against the staging root. Publish with `os.replace(staged_episode, final_episode)` only when the final path is absent. Keep a failed staging root for inspection and include its path in the error. Reject symlinked staging/final parents.

Provide explicit replacement as a separate function that produces a JSON diff before replacing; do not expose replacement through `--fresh`.

- [ ] **Step 4: Run filesystem tests and a realistic smoke fixture**

```bash
uv run python -m unittest tests.test_audit_capsule tests.test_daily_run -v
uv run ruff check paper_radio/episodes/audit_capsule.py paper_radio/episodes/daily.py tests/test_audit_capsule.py tests/test_daily_run.py
uv run pyright paper_radio/episodes/audit_capsule.py paper_radio/episodes/daily.py tests/test_audit_capsule.py tests/test_daily_run.py
```

Expected: publication is atomic, failures preserve prior state, and retry behavior is explicit.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/episodes/audit_capsule.py paper_radio/episodes/daily.py tests/test_audit_capsule.py tests/test_daily_run.py
git commit -m 'Publish completed episodes transactionally'
```

## Task 7: Integrate all reviewed papers and capsule review paths

**Files:**

- Modify: `paper_radio/episodes/daily.py:700-810`
- Modify: `paper_radio/episodes/planning.py:60-175`
- Modify: `paper_radio/episodes/selection.py`
- Modify: `tests/test_daily_run.py`
- Modify: `tests/test_episode_planning.py`

- [ ] **Step 1: Write failing integration tests**

Create a three-paper run where two papers are selected and one is rejected. Assert that the manifest contains only the two selected IDs, the capsule contains all three reviews, the selection partitions all three, and dossier/research-ideas job review paths point to `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/`.

```python
self.assertEqual(manifest['paper_ids'], ['paper-a', 'paper-b'])
self.assertEqual(
    sorted(path.name for path in (episode / 'audit/reviews').glob('*.json')),
    ['paper-a.json', 'paper-b.json', 'paper-c.json'],
)
self.assertEqual(
    source_job['review_paths'],
    [
        'episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/paper-a.json',
        'episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/paper-b.json',
    ],
)
```

- [ ] **Step 2: Run tests and verify failure**

```bash
uv run python -m unittest tests.test_daily_run tests.test_episode_planning -v
```

Expected: capsule files are absent and jobs still cite `data/reviews`.

- [ ] **Step 3: Build preliminary capsule evidence before downstream jobs**

After episode selection validates, call `stage_audit_capsule_evidence()` to copy every `review_candidate_paper_id` review and compact paper snapshot into the staged episode capsule. Copy the exact selection output and candidate-universe receipt. Create the manifest from selected IDs only, run downstream jobs against capsule review paths, then call `finalize_audit_capsule()` with the active usage summary and usage JSONL path before publication.

Add a shared planning helper:

```python
def episode_review_paths(manifest: Mapping[str, object], episode_path: str) -> list[str]:
    return [f'{episode_path}/audit/reviews/{paper_id}.json' for paper_id in _paper_ids(dict(manifest))]
```

Use it for memory selection, source dossier, and research ideas. Review execution jobs continue writing ignored runtime `data/reviews`; historical downstream inputs use staged capsule snapshots.

Pass the active `AgentUsageRecorder.summary` into final run-receipt completion after downstream jobs finish.

- [ ] **Step 4: Run runner/planning tests**

```bash
uv run python -m unittest tests.test_daily_run tests.test_episode_planning tests.test_episode_runner -v
uv run ruff check paper_radio/episodes/daily.py paper_radio/episodes/planning.py paper_radio/episodes/selection.py tests/test_daily_run.py tests/test_episode_planning.py
uv run pyright paper_radio/episodes/daily.py paper_radio/episodes/planning.py paper_radio/episodes/selection.py tests/test_daily_run.py tests/test_episode_planning.py
```

Expected: all selected/rejected and capsule-path assertions pass.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/episodes/daily.py paper_radio/episodes/planning.py paper_radio/episodes/selection.py tests/test_daily_run.py tests/test_episode_planning.py
git commit -m 'Preserve every full review in episode capsules'
```

## Task 8: Audit durable evidence instead of job manifests

**Files:**

- Modify: `paper_radio/episodes/audit.py`
- Modify: `tests/test_episode_audit.py`

- [ ] **Step 1: Write tracked-only audit tests**

Build a valid episode capsule with no `agent_jobs/manifests`, `data/papers`, or `data/reviews`. Assert success. Independently remove each required capsule file, corrupt one review, mismatch manifest ordering, and omit audio review to preserve the warning branch.

```python
def test_committed_capsule_validates_without_runtime_job_state(self):
    write_valid_committed_episode(root)
    report = validate_episode_artifacts(root, 'episodes/2026-07-10/01_frontier_ml_roundup')
    self.assertEqual(report.errors, [])
    self.assertEqual(report.paper_count, 2)
```

- [ ] **Step 2: Run audit tests and verify failure**

```bash
uv run python -m unittest tests.test_episode_audit -v
```

Expected: missing review and job-manifest errors from the old audit.

- [ ] **Step 3: Replace transient checks with capsule validation**

Remove `_build_audit_caches()` and `_validate_referenced_job()` from historical audit. Call `validate_audit_capsule()` and append its concrete durable-evidence errors. Retain manifest shape, repeat policy, downstream committed artifacts, and audio-review checks. Set `paper_count` from the manifest after verifying selection equality.

Do not make runtime job-manifest absence a warning; it is irrelevant to historical episode health.

- [ ] **Step 4: Run audit tests and static checks**

```bash
uv run python -m unittest tests.test_episode_audit -v
uv run ruff check paper_radio/episodes/audit.py tests/test_episode_audit.py
uv run pyright paper_radio/episodes/audit.py tests/test_episode_audit.py
```

Expected: tracked-only success and each missing/corrupt branch reports the durable path.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/episodes/audit.py tests/test_episode_audit.py
git commit -m 'Audit committed episode evidence'
```

## Task 9: Rebuild the editorial read model from capsules

**Files:**

- Modify: `paper_radio/editorial/index.py`
- Modify: `tests/test_editorial.py`
- Create: `tests/test_editorial_tracked_only.py`
- Modify: `apps/editorial/lib/types.ts`
- Modify: `apps/editorial/app/episodes/[date]/[slug]/page.tsx`

- [ ] **Step 1: Write failing Python tracked-only index tests**

Create two capsule-backed episodes sharing one paper, with no runtime data directories. Assert selected episode order, all reviewed paper aggregation, episode usage, per-episode review provenance, and deterministic choice of the latest review for the global Papers page.

```python
index = build_editorial_index(root)
self.assertEqual(index['counts']['episodes'], 2)
self.assertEqual({paper['paper_id'] for paper in index['papers']}, {'paper-a', 'paper-b', 'paper-c'})
self.assertEqual(index['episodes'][0]['paper_ids'], ['paper-a', 'paper-b'])
self.assertEqual(index['papers'][0]['review_snapshots'][0]['episode_path'], 'episodes/2026-07-10/01_frontier_ml_roundup')
```

- [ ] **Step 2: Run tests and verify failure**

```bash
uv run python -m unittest tests.test_editorial tests.test_editorial_tracked_only -v
```

Expected: zero paper rows because `_paper_rows()` scans `data/papers`.

- [ ] **Step 3: Aggregate snapshots from committed episodes**

Replace the global paper-directory scan with capsule traversal. Build one `PaperRow` per paper ID, preserve all `review_snapshots`, calculate `episode_usage`, and select the latest snapshot by `(listing_date, episode_path)` for existing top-level score fields. Join human paper decisions by paper ID. Ignore directories lacking a manifest or valid capsule.

Expose each episode's reviewed-paper count and capsule provenance in the index without changing selected `paper_count` semantics.

- [ ] **Step 4: Update TypeScript and the episode page**

Add `review_snapshots` and `reviewed_paper_count` to `apps/editorial/lib/types.ts`. In the episode page, resolve selected papers from capsule-backed `index.papers` and read the selected review from:

```typescript
path.join(repoRoot, episode.episode_path, 'audit', 'reviews', `${selectedPaper.paper_id}.json`)
```

Remove the now-unnecessary undefined-paper filtering as a normal path; a missing selected paper should be represented by the episode audit error instead of silently reducing the tab count.

- [ ] **Step 5: Run Python and frontend checks**

```bash
uv run python -m unittest tests.test_editorial tests.test_editorial_tracked_only -v
cd apps/editorial && npm run lint && npm run build
```

Expected: tracked-only index tests pass; ESLint and Next build exit zero.

- [ ] **Step 6: Commit**

```bash
git add paper_radio/editorial/index.py tests/test_editorial.py tests/test_editorial_tracked_only.py apps/editorial/lib/types.ts apps/editorial/app/episodes/[date]/[slug]/page.tsx
git commit -m 'Read editorial history from episode capsules'
```

## Task 10: Protect durable evidence from fresh cleanup

**Files:**

- Modify: `paper_radio/episodes/daily.py:120-320,600-660`
- Modify: `tests/test_daily_run.py`

- [ ] **Step 1: Write failing cleanup safety tests**

Test missing caches, already-clean state, stale ignored cache, existing durable episode, symlinked owned directories, and repeated fresh runs. The existing episode capsule and curated memory bytes must remain unchanged.

```python
def test_fresh_run_never_deletes_published_episode_or_durable_reviews(self):
    episode = write_valid_committed_episode(root)
    before = snapshot_tree(episode)
    with self.assertRaisesRegex(FileExistsError, 'explicit replacement'):
        run_daily(root=root, run_date='2026-07-12', listing_date='2026-07-10', fresh=True)
    self.assertEqual(snapshot_tree(episode), before)
```

- [ ] **Step 2: Run cleanup tests and verify failure**

```bash
uv run python -m unittest tests.test_daily_run -v
```

Expected: current `_remove_episode_artifacts()` deletes the published directory.

- [ ] **Step 3: Narrow cleanup ownership**

Delete `_remove_episode_artifacts()` from the fresh path. Rename `_remove_candidate_artifacts()` to `_remove_runtime_candidate_artifacts()` and remove any future capsule path from its ownership. It may delete runtime `data/reviews/<id>.json`, but never `episodes/**/audit/reviews`. Before discovery, fail if the final episode exists and direct the operator to the explicit replacement command.

Keep path-containment and symlink fail-closed behavior. Ensure a second fresh cleanup against absent runtime files is a no-op.

- [ ] **Step 4: Run cleanup tests and static checks**

```bash
uv run python -m unittest tests.test_daily_run -v
uv run ruff check paper_radio/episodes/daily.py tests/test_daily_run.py
uv run pyright paper_radio/episodes/daily.py tests/test_daily_run.py
```

Expected: all filesystem branches and idempotence tests pass.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/episodes/daily.py tests/test_daily_run.py
git commit -m 'Protect published episodes from fresh cleanup'
```

## Task 11: Add explicit reset and replacement commands

**Files:**

- Create: `paper_radio/episodes/reset.py`
- Modify: `paper_radio/episodes/audit_capsule.py`
- Modify: `paper_radio/cli.py`
- Modify: `tests/test_cli.py`
- Modify: `tests/test_daily_run.py`
- Modify: `tests/test_audit_capsule.py`

- [ ] **Step 1: Write preview, scope, and idempotence tests**

Test that reset preview lists exactly owned paths, execution without the confirmation token fails, symlink escapes fail, unrelated files survive, a second confirmed reset is a no-op, `data/memory/vocab.json` survives, and historical cards/editorial rows/angle rows are cleared. Add replacement tests proving that preview reports candidate-universe, reviewed-set, selected-set, score, and dossier hash changes; a wrong token fails; and confirmed replacement preserves the staged bytes exactly.

```python
def test_reset_preserves_memory_vocabulary_and_unrelated_files(self):
    preview = preview_editorial_baseline_reset(root)
    reset_editorial_baseline(root, confirmation=preview.confirmation)
    self.assertTrue((root / 'data/memory/vocab.json').exists())
    self.assertTrue((root / 'docs/keep.md').exists())
    self.assertFalse((root / 'data/memory/cards/red-flag/old.md').exists())
```

- [ ] **Step 2: Run tests and verify failure**

```bash
uv run python -m unittest tests.test_cli tests.test_daily_run -v
```

Expected: missing reset module and CLI command.

- [ ] **Step 3: Implement preview and explicit execution**

Create immutable `ResetPreview` with sorted tracked and ignored paths plus a SHA-256 confirmation token. Resolve and validate every owned namespace before deleting anything. Refuse directories or ancestors that are symlinks. Clear JSONL files by writing an empty file only when they are tracked infrastructure; delete episode directories and card files. Remove ignored runtime namespaces after the tracked preview validates.

Expose:

```text
paper-radio reset-editorial-baseline --preview
paper-radio reset-editorial-baseline --confirm <preview-token>
```

The command prints JSON with deleted, already-absent, and retained paths. It never infers confirmation from an interactive prompt.

Expose replacement through a separate two-step command backed by the transaction diff implemented in Task 6:

```text
paper-radio replace-episode --episode-path episodes/2026-07-10/01_frontier_ml_roundup --staged-episode-path .paper-radio/staging/<run-id>/episodes/2026-07-10/01_frontier_ml_roundup --preview
paper-radio replace-episode --episode-path episodes/2026-07-10/01_frontier_ml_roundup --staged-episode-path .paper-radio/staging/<run-id>/episodes/2026-07-10/01_frontier_ml_roundup --confirm <preview-token>
```

The preview token is a digest of the final path, staged tree digest, existing tree digest, and structured change report. Confirmation must re-read both trees and fail if either digest changed after preview. The command validates the staged capsule before preview and again before `os.replace`.

- [ ] **Step 4: Run reset tests and static checks**

```bash
uv run python -m unittest tests.test_cli tests.test_daily_run tests.test_audit_capsule -v
uv run ruff check paper_radio/episodes/reset.py paper_radio/episodes/audit_capsule.py paper_radio/cli.py tests/test_cli.py tests/test_daily_run.py tests/test_audit_capsule.py
uv run pyright paper_radio/episodes/reset.py paper_radio/episodes/audit_capsule.py paper_radio/cli.py tests/test_cli.py tests/test_daily_run.py tests/test_audit_capsule.py
```

Expected: reset scope, failure, and idempotence tests pass.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/episodes/reset.py paper_radio/episodes/audit_capsule.py paper_radio/cli.py tests/test_cli.py tests/test_daily_run.py tests/test_audit_capsule.py
git commit -m 'Add explicit episode lifecycle commands'
```

## Task 12: Align artifact policy and operator documentation

**Files:**

- Modify: `.gitignore`
- Modify: `AGENTS.md`
- Modify: `README.md`
- Modify: `docs/human-in-the-loop.md`
- Modify: `tests/test_tooling_config.py`

- [ ] **Step 1: Write a failing tracking-policy test**

Add a test that invokes `git check-ignore` from a temporary repository fixture or checks parsed patterns so capsule review JSON is not ignored while runtime review JSON remains ignored.

```python
self.assertTrue(is_ignored('.paper-radio/staging/run/data/reviews/paper-a.json'))
self.assertTrue(is_ignored('data/reviews/paper-a.json'))
self.assertFalse(is_ignored('episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/paper-a.json'))
```

- [ ] **Step 2: Run the policy test and verify failure**

```bash
uv run python -m unittest tests.test_tooling_config -v
```

Expected: current policy or documentation assertions still classify all review JSON as disposable.

- [ ] **Step 3: Update policy and commands**

Document the three tiers explicitly:

- committed episode evidence under `episodes/**/audit/`;
- committed compact editorial/memory state;
- ignored raw sources and runtime caches.

Update examples to use `--listing-date 2026-07-10`. State that `--candidate-date` is diagnostic only, list the exact July 10 UTC interval, explain the reset preview/confirm flow, and require the capsule before production completion. Remove the instruction that review JSON is categorically untracked; distinguish runtime `data/reviews` from capsule reviews.

Ignore `.paper-radio/` staging state. Do not add a broad `*.json` rule that can swallow capsule files.

- [ ] **Step 4: Run policy and documentation checks**

```bash
uv run python -m unittest tests.test_tooling_config -v
git check-ignore -v data/reviews/example.json
if git check-ignore -q episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/example.json; then exit 1; fi
git diff --check
```

Expected: runtime review is ignored; capsule review is not; diff check is clean.

- [ ] **Step 5: Commit**

```bash
git add .gitignore AGENTS.md README.md docs/human-in-the-loop.md tests/test_tooling_config.py
git commit -m 'Document durable episode evidence policy'
```

## Task 13: Run the complete pre-reset quality gate

**Files:** none unless failures reveal a defect in Tasks 1-12.

- [ ] **Step 1: Run Python quality gates**

```bash
uv sync --extra dev
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: all commands exit zero and unittest reports zero failures/errors.

- [ ] **Step 2: Run frontend quality gates**

```bash
cd apps/editorial
npm ci
npm run lint
npm run build
```

Expected: lint and production build exit zero.

- [ ] **Step 3: Run a tracked-files-only smoke test**

Create a temporary directory with `git archive HEAD`, run `uv sync --extra dev`, then run episode audit and editorial index against fixture capsules. Do not copy ignored runtime directories.

```bash
uv run python -m unittest tests.test_editorial_tracked_only tests.test_episode_audit -v
```

Expected: committed-capsule fixtures render and audit with no runtime state.

- [ ] **Step 4: Verify the approved reset has not happened early**

```bash
git status --short
git log -1 --oneline
```

Expected: clean worktree; historical artifacts are still present until Task 14.

## Task 14: Execute and commit the clean baseline reset

**Files:** destructive tracked artifact changes printed by the reset preview.

- [ ] **Step 1: Preview and review the reset manifest**

```bash
uv run paper-radio reset-editorial-baseline --preview > /tmp/paper-radio-reset-preview.json
jq . /tmp/paper-radio-reset-preview.json
```

Expected: only existing episode directories, `data/memory/cards`, `data/series/episode_angles.jsonl`, `data/editorial/*.jsonl`, and approved ignored runtime namespaces are listed. `data/memory/vocab.json`, code, config, schemas, docs, and tests are retained.

- [ ] **Step 2: Execute with the emitted confirmation token**

```bash
TOKEN=$(jq -r .confirmation /tmp/paper-radio-reset-preview.json)
uv run paper-radio reset-editorial-baseline --confirm "$TOKEN"
```

Expected: JSON reports deletions and retained infrastructure; no path outside the preview changes.

- [ ] **Step 3: Verify reset state**

```bash
test -f data/memory/vocab.json
test ! -d data/memory/cards || test -z "$(find data/memory/cards -type f -print -quit)"
test -z "$(find episodes -mindepth 2 -maxdepth 2 -type d -print -quit)"
test ! -s data/series/episode_angles.jsonl
git status --short
```

Expected: only approved tracked deletions/empty state are shown.

- [ ] **Step 4: Commit the reset separately**

```bash
git add -A episodes data/memory/cards data/series data/editorial
git commit -m 'Reset historical editorial artifacts'
```

## Task 15: Regenerate and commit the July 10 Frontier baseline

**Files:** generated tracked episode capsule, angle row, and newly promoted memory cards.

- [ ] **Step 1: Run one uncapped Frontier production episode**

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-07-12 \
  --listing-date 2026-07-10 \
  --preset frontier \
  --episode-slug 01_frontier_ml_roundup \
  --title 'Frontier ML roundup for 2026-07-10' \
  --episode-type frontier_ml_roundup \
  --agent codex
```

Expected: the complete July 10 Frontier universe is exhausted, all required reviews run, one episode publishes atomically, and the result reports a valid capsule. Do not use candidate, shortlist, review, or episode paper caps.

- [ ] **Step 2: Validate the Frontier episode and receipt**

```bash
uv run paper-radio validate-episode --episode-path episodes/2026-07-10/01_frontier_ml_roundup
jq '{listing_date, submitted_at_start, submitted_at_end, deduplicated_count, eligible_count}' episodes/2026-07-10/01_frontier_ml_roundup/audit/candidate_universe.json
jq '.final_validation_status' episodes/2026-07-10/01_frontier_ml_roundup/audit/run_receipt.json
```

Expected: validation succeeds; bounds are `2026-07-08T18:00:00Z` and `2026-07-09T17:59:59Z`; final status is valid.

- [ ] **Step 3: Verify tracked scope before committing**

```bash
git status --short
git check-ignore data/reviews/*.json | head
if git check-ignore -q episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/*.json; then exit 1; fi
```

Expected: raw caches remain ignored; episode capsule, angle row, and promoted memory are trackable.

- [ ] **Step 4: Commit Frontier baseline**

```bash
git add episodes/2026-07-10/01_frontier_ml_roundup data/series/episode_angles.jsonl data/memory/cards
git commit -m 'Regenerate July 10 Frontier episode'
```

## Task 16: Regenerate and commit the July 10 Applied baseline

**Files:** generated tracked Applied episode capsule, second angle row, and memory updates.

- [ ] **Step 1: Run one uncapped Applied production episode**

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-07-12 \
  --listing-date 2026-07-10 \
  --preset applied \
  --episode-slug 02_applied_domain_ml_roundup \
  --title 'Applied-domain ML roundup for 2026-07-10' \
  --episode-type applied_domain_ml_roundup \
  --agent codex
```

Expected: all ten Applied domain queries exhaust the exact batch before assessment; every shortlisted paper receives a substantive review; one Applied episode publishes atomically. The candidate universe retains prior-Frontier IDs with explicit exclusion reasons rather than silently deleting them.

- [ ] **Step 2: Validate both episodes and audit all committed history**

```bash
uv run paper-radio validate-episode --episode-path episodes/2026-07-10/02_applied_domain_ml_roundup
uv run paper-radio audit-episodes
jq -s 'length' data/series/episode_angles.jsonl
```

Expected: both episodes validate, global audit succeeds, and the angle index contains exactly two rows.

- [ ] **Step 3: Verify Applied reviewed and selected sets**

```bash
jq '.papers | length' episodes/2026-07-10/02_applied_domain_ml_roundup/audit/candidate_universe.json
jq 'length' episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviewed_papers.json
jq '{selected: (.selected_papers | length), rejected: (.rejected_papers | length)}' episodes/2026-07-10/02_applied_domain_ml_roundup/audit/episode_selection.json
```

Expected: candidate universe is nontrivial, every reviewed-paper row has one capsule review, and selected plus rejected equals the reviewed count.

- [ ] **Step 4: Commit Applied baseline**

```bash
git add episodes/2026-07-10/02_applied_domain_ml_roundup data/series/episode_angles.jsonl data/memory/cards
git commit -m 'Regenerate July 10 Applied episode'
```

## Task 17: Final verification and clean-clone proof

**Files:** none unless verification exposes a defect.

- [ ] **Step 1: Run all required Python gates fresh**

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: zero Ruff errors, zero Pyright errors, and zero unittest failures/errors.

- [ ] **Step 2: Run frontend gates**

```bash
cd apps/editorial
npm run lint
npm run build
```

Expected: both commands exit zero.

- [ ] **Step 3: Prove a tracked-only checkout works**

Create a temporary clone or `git archive` extraction from HEAD without copying ignored files, install dependencies, and run:

```bash
uv run paper-radio audit-episodes
uv run paper-radio editorial-index > /tmp/editorial-index.json
jq '{episodes: .counts.episodes, papers: .counts.papers}' /tmp/editorial-index.json
```

Expected: audit succeeds; episode count is 2; paper count is at least the union of both reviewed sets; no missing job-manifest or runtime-review errors occur.

- [ ] **Step 4: Confirm only the approved baseline remains**

```bash
find episodes -mindepth 2 -maxdepth 2 -type d | sort
jq -s 'map(.episode_path)' data/series/episode_angles.jsonl
git status --short
```

Expected: exactly the two 2026-07-10 episode directories, exactly two matching angle rows, and a clean worktree.

- [ ] **Step 5: Record final evidence**

Report exact candidate counts, reviewed counts, selected/rejected counts, capsule sizes, agent usage, elapsed time, and the clean-clone audit result. Do not report completion if any required gate or production validation is incomplete.
