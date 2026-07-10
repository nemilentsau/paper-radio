# Candidate Enrichment and Triage Measurement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** Implemented on `codex/candidate-enrichment-phase1`; Phase 1 shadow-data collection is next.

**Goal:** Populate affiliation/trusted-org signals for every arXiv candidate from the paper artifact (HTML author block, page-1 PDF fallback), add venue-acceptance and Hugging Face daily-papers signals, persist per-candidate evidence records, and add a deterministic `triage-report` command that measures signal-recall and selected-review precision proxies.

**Architecture:** A new enrichment stage runs between the candidate pull and the LLM shortlist. It updates the candidate batch JSON in place (additive `PaperRecord` fields) and writes a durable evidence file per run-date/source. A separate report command joins candidates, evidence, shortlists, and reviews across days. Spec: `docs/superpowers/specs/2026-07-09-candidate-enrichment-and-triage-measurement-design.md`.

**Phase boundary:** This plan implements Phase 1 enrichment and shadow measurement only. Multi-lane promotion, rejected-pool audits, metadata-assessment batching, and production science-check routing require a separate Phase 2 design after enrichment reports and science-check token costs have been measured.

**Tech Stack:** Python 3 stdlib (`urllib`, `re`, `html`, `xml.etree`), `pypdf` (already a dependency), `unittest`, `uv`, Ruff, Pyright.

## Global Constraints

- Run everything through `uv run`: tests via `uv run python -m unittest discover -s tests -v`, lint via `uv run ruff check .`, types via `uv run pyright`. All three must pass before any task is called complete.
- No network access in tests. All fetchers are injected callables; defaults do the real network work.
- Trusted-org / venue / HF signals are annotations surfaced to the shortlist LLM — never a hard filter, never a sort key.
- Enrichment fetches author-block data only (HTML page or first PDF page), never full text. Full-text fetching stays post-shortlist.
- All arxiv.org requests go through the existing rate-limited `fetch_text` in `paper_radio/discovery/arxiv.py` (3s minimum interval) where possible; on HTTP 429 raise `ArxivThrottleError` after persisting partial progress.
- Generated artifacts (`data/candidates/`, `data/triage/evidence/`, `data/triage/hf_daily/`, `data/triage/reports/`) are never committed to Git.
- New `PaperRecord` fields are optional with defaults so old JSON records stay loadable.
- Evidence files contain no timestamps — a re-run over unchanged inputs must produce byte-identical output (deliberate deviation from the spec's `enriched_at` field, in favor of idempotence).
- The trusted-org registry carries a stable `registry_version` and optional topic groups for lineage only. Phase 1 does not use topic groups to filter, sort, or allocate candidate slots.
- Commit messages: sentence-case imperative matching repo history (e.g. "Add venue acceptance parser"), each ending with the trailer line `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- Repo testing skill applies (`.claude/skills/testing/SKILL.md`): test branches/boundaries/failure modes/idempotence; assert on return values and written files, not on mock call counts; name tests after behaviour.

---

### Task 1: PaperRecord enrichment fields

**Files:**
- Modify: `paper_radio/records/papers.py`
- Test: `tests/test_papers.py`

**Interfaces:**
- Consumes: existing `PaperRecord` dataclass.
- Produces: `PaperRecord` gains fields `comment: str = ""`, `affiliation_source: str = ""`, `email_domains: tuple[str, ...] = ()`, `venue_acceptance: str = ""`, `hf_daily_date: str = ""`, `hf_daily_upvotes: int | None = None`, `hf_github_stars: int | None = None`; `to_dict()`/`from_dict()` round-trip them. All later tasks rely on these exact names.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_papers.py` (inside the existing test class; reuse its existing paper-construction helper if one exists, otherwise construct a `PaperRecord` inline like the one in `tests/test_org_signals.py:52-67`):

```python
    def test_from_dict_defaults_enrichment_fields_for_legacy_records(self):
        legacy = {
            "paper_id": "arxiv-2607.00001",
            "source": "arxiv",
            "source_id": "2607.00001",
            "title": "Legacy",
            "authors": ["Ada Lovelace"],
            "abstract": "Abstract.",
            "published_at": "2026-07-01T00:00:00Z",
            "updated_at": "2026-07-01T00:00:00Z",
            "categories": ["cs.LG"],
            "pdf_url": "https://arxiv.org/pdf/2607.00001",
            "abs_url": "https://arxiv.org/abs/2607.00001",
            "source_types": ["arxiv_recent"],
            "status": "candidate",
        }

        paper = PaperRecord.from_dict(legacy)

        self.assertEqual(paper.comment, "")
        self.assertEqual(paper.affiliation_source, "")
        self.assertEqual(paper.email_domains, ())
        self.assertEqual(paper.venue_acceptance, "")
        self.assertEqual(paper.hf_daily_date, "")
        self.assertIsNone(paper.hf_daily_upvotes)
        self.assertIsNone(paper.hf_github_stars)

    def test_enrichment_fields_round_trip_through_dict(self):
        paper = PaperRecord.from_dict(
            {
                "paper_id": "arxiv-2607.00002",
                "source": "arxiv",
                "source_id": "2607.00002",
                "title": "Enriched",
                "authors": ["Ada Lovelace"],
                "abstract": "Abstract.",
                "published_at": "2026-07-01T00:00:00Z",
                "updated_at": "2026-07-01T00:00:00Z",
                "categories": ["cs.LG"],
                "pdf_url": "https://arxiv.org/pdf/2607.00002",
                "abs_url": "https://arxiv.org/abs/2607.00002",
                "source_types": ["arxiv_recent"],
                "status": "candidate",
                "comment": "Accepted at ICML 2026",
                "affiliation_source": "html",
                "email_domains": ["google.com"],
                "venue_acceptance": "ICML 2026",
                "hf_daily_date": "2026-07-08",
                "hf_daily_upvotes": 79,
                "hf_github_stars": 1200,
            }
        )

        round_tripped = PaperRecord.from_dict(paper.to_dict())

        self.assertEqual(round_tripped, paper)
        self.assertEqual(round_tripped.email_domains, ("google.com",))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_papers -v`
Expected: FAIL with `TypeError: __init__() got an unexpected keyword argument` or `AttributeError: 'PaperRecord' object has no attribute 'comment'`.

- [ ] **Step 3: Implement**

In `paper_radio/records/papers.py`, add fields to the dataclass after `full_text_path` (papers.py:34):

```python
    comment: str = ""
    affiliation_source: str = ""
    email_domains: tuple[str, ...] = ()
    venue_acceptance: str = ""
    hf_daily_date: str = ""
    hf_daily_upvotes: int | None = None
    hf_github_stars: int | None = None
```

In `to_dict()`, add after the `"full_text_path"` entry:

```python
            "comment": self.comment,
            "affiliation_source": self.affiliation_source,
            "email_domains": list(self.email_domains),
            "venue_acceptance": self.venue_acceptance,
            "hf_daily_date": self.hf_daily_date,
            "hf_daily_upvotes": self.hf_daily_upvotes,
            "hf_github_stars": self.hf_github_stars,
```

In `from_dict()`, add after the `full_text_path=` line:

```python
            comment=str(data.get("comment", "")),
            affiliation_source=str(data.get("affiliation_source", "")),
            email_domains=tuple(str(domain) for domain in data.get("email_domains", [])),
            venue_acceptance=str(data.get("venue_acceptance", "")),
            hf_daily_date=str(data.get("hf_daily_date", "")),
            hf_daily_upvotes=int(data["hf_daily_upvotes"]) if data.get("hf_daily_upvotes") is not None else None,
            hf_github_stars=int(data["hf_github_stars"]) if data.get("hf_github_stars") is not None else None,
```

In `render_paper_markdown()`, after the `trusted_orgs` block (papers.py:138-139), add:

```python
    if paper.venue_acceptance:
        metadata_lines.append(f"- Venue acceptance: {paper.venue_acceptance}")
    if paper.hf_daily_upvotes is not None:
        metadata_lines.append(f"- HF daily upvotes: {paper.hf_daily_upvotes} ({paper.hf_daily_date})")
```

- [ ] **Step 4: Run the full suite**

Run: `uv run python -m unittest discover -s tests -v`
Expected: PASS. If any existing test asserts an exact `to_dict()` dictionary or exact markdown output, update its expected value to include the new keys/lines — the new fields are the intended behaviour.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/records/papers.py tests/test_papers.py
git commit -m "Add enrichment fields to PaperRecord

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: Capture the arXiv comment field

**Files:**
- Modify: `paper_radio/discovery/arxiv.py:227-260`
- Test: `tests/test_arxiv.py`

**Interfaces:**
- Consumes: `PaperRecord.comment` from Task 1.
- Produces: `parse_arxiv_atom()` populates `comment` from the Atom entry's `arxiv:comment` element (whitespace-normalized, `""` when absent).

- [ ] **Step 1: Write the failing test**

Append to the test class in `tests/test_arxiv.py` (match its existing fixture style; the namespaces are `http://www.w3.org/2005/Atom` and `http://arxiv.org/schemas/atom`):

```python
    def test_parse_arxiv_atom_captures_comment_when_present(self):
        xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2607.00003v1</id>
    <title>With Comment</title>
    <summary>Abstract text.</summary>
    <published>2026-07-01T00:00:00Z</published>
    <updated>2026-07-01T00:00:00Z</updated>
    <author><name>Ada Lovelace</name></author>
    <category term="cs.LG"/>
    <arxiv:comment>Accepted at
      NeurIPS 2026</arxiv:comment>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2607.00004v1</id>
    <title>Without Comment</title>
    <summary>Abstract text.</summary>
    <published>2026-07-01T00:00:00Z</published>
    <updated>2026-07-01T00:00:00Z</updated>
    <author><name>Ada Lovelace</name></author>
    <category term="cs.LG"/>
  </entry>
</feed>
"""

        papers = parse_arxiv_atom(xml_text, source_type="arxiv_recent")

        self.assertEqual(papers[0].comment, "Accepted at NeurIPS 2026")
        self.assertEqual(papers[1].comment, "")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run python -m unittest tests.test_arxiv -v`
Expected: FAIL — `papers[0].comment` is `""` (field exists from Task 1 but is never populated).

- [ ] **Step 3: Implement**

In `paper_radio/discovery/arxiv.py`, add next to `_entry_author_affiliations` (arxiv.py:218):

```python
def _entry_comment(entry: ElementTree.Element) -> str:
    value = entry.findtext("arxiv:comment", default="", namespaces=ATOM_NS)
    return " ".join(value.split())
```

In `parse_arxiv_atom` add `comment=_entry_comment(entry),` to the `PaperRecord(...)` constructor call (after `author_affiliations=...`, arxiv.py:249).

- [ ] **Step 4: Run tests**

Run: `uv run python -m unittest tests.test_arxiv -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/arxiv.py tests/test_arxiv.py
git commit -m "Capture arXiv comment field in Atom parsing

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: Trusted-org email domains, topic lineage, and expanded config

**Files:**
- Modify: `paper_radio/discovery/org_signals.py`
- Modify: `config/trusted-orgs.json`
- Test: `tests/test_org_signals.py`

**Interfaces:**
- Consumes: existing `TrustedOrg`, `load_trusted_orgs`, `match_trusted_orgs`.
- Produces:
  - `TrustedOrg` gains `email_domains: tuple[str, ...] = ()` and `topic_groups: tuple[str, ...] = ()`.
  - `load_trusted_org_registry(root: Path, config_path: Path = Path("config/trusted-orgs.json")) -> tuple[str, tuple[TrustedOrg, ...]]` returns the stable registry version plus organizations; missing config returns `("", ())`.
  - Existing `load_trusted_orgs(...) -> tuple[TrustedOrg, ...]` remains backward compatible by returning the organization tuple from `load_trusted_org_registry`.
  - New function `match_trusted_org_domains(email_domains: list[str] | tuple[str, ...], orgs: list[TrustedOrg] | tuple[TrustedOrg, ...]) -> tuple[str, ...]` performs domain matching. Task 8 uses the versioned loader and both matchers.

- [ ] **Step 1: Write the failing tests**

Append to `OrgSignalsTest` in `tests/test_org_signals.py`:

```python
    def test_domain_match_requires_dot_boundary_suffix(self):
        orgs = [TrustedOrg(name="Stanford University", aliases=("Stanford",), email_domains=("stanford.edu",))]

        self.assertEqual(match_trusted_org_domains(["cs.stanford.edu"], orgs), ("Stanford University",))
        self.assertEqual(match_trusted_org_domains(["stanford.edu"], orgs), ("Stanford University",))
        self.assertEqual(match_trusted_org_domains(["notstanford.edu"], orgs), ())

    def test_domain_match_is_case_insensitive_and_deduplicated(self):
        orgs = [TrustedOrg(name="Google", aliases=("Google",), email_domains=("google.com", "deepmind.com"))]

        matches = match_trusted_org_domains(["Google.COM", "research.google.com"], orgs)

        self.assertEqual(matches, ("Google",))

    def test_load_trusted_org_registry_reads_version_domains_and_topic_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / "config" / "trusted-orgs.json"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(
                json.dumps(
                    {
                        "registry_version": "2026-07-09-v1",
                        "default_topic_groups": ["frontier_ml"],
                        "trusted_orgs": [
                            {"name": "Lab", "aliases": ["Lab"], "email_domains": ["lab.ai"]},
                            {
                                "name": "NoDomains",
                                "aliases": ["NoDomains"],
                                "topic_groups": ["robotics"],
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )

            version, orgs = load_trusted_org_registry(root)

            self.assertEqual(version, "2026-07-09-v1")
            self.assertEqual(orgs[0].email_domains, ("lab.ai",))
            self.assertEqual(orgs[0].topic_groups, ("frontier_ml",))
            self.assertEqual(orgs[1].email_domains, ())
            self.assertEqual(orgs[1].topic_groups, ("robotics",))
```

Add `load_trusted_org_registry` and `match_trusted_org_domains` to the imports at the top of the test file.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_org_signals -v`
Expected: FAIL with `ImportError` for `load_trusted_org_registry` or `match_trusted_org_domains`.

- [ ] **Step 3: Implement**

In `paper_radio/discovery/org_signals.py`:

Add the field to `TrustedOrg` (org_signals.py:8-11):

```python
@dataclass(frozen=True)
class TrustedOrg:
    name: str
    aliases: tuple[str, ...]
    email_domains: tuple[str, ...] = ()
    topic_groups: tuple[str, ...] = ()
```

Replace `load_trusted_orgs` (org_signals.py:14-25) with a versioned loader and backward-compatible wrapper:

```python
def load_trusted_org_registry(
    root: Path,
    config_path: Path = Path("config/trusted-orgs.json"),
) -> tuple[str, tuple[TrustedOrg, ...]]:
    resolved_config_path = config_path if config_path.is_absolute() else root / config_path
    if not resolved_config_path.exists():
        return "", ()
    data = json.loads(resolved_config_path.read_text(encoding="utf-8"))
    default_topic_groups = tuple(str(group) for group in data.get("default_topic_groups", []))
    orgs = tuple(
        TrustedOrg(
            name=str(org["name"]),
            aliases=tuple(str(alias) for alias in org.get("aliases", [org["name"]])),
            email_domains=tuple(str(domain) for domain in org.get("email_domains", [])),
            topic_groups=tuple(str(group) for group in org.get("topic_groups", default_topic_groups)),
        )
        for org in data.get("trusted_orgs", [])
    )
    return str(data.get("registry_version", "")), orgs


def load_trusted_orgs(
    root: Path,
    config_path: Path = Path("config/trusted-orgs.json"),
) -> tuple[TrustedOrg, ...]:
    return load_trusted_org_registry(root, config_path)[1]
```

Add after `match_trusted_orgs`:

```python
def _domain_matches(domain: str, org_domain: str) -> bool:
    return domain == org_domain or domain.endswith("." + org_domain)


def match_trusted_org_domains(
    email_domains: list[str] | tuple[str, ...],
    orgs: list[TrustedOrg] | tuple[TrustedOrg, ...],
) -> tuple[str, ...]:
    normalized_domains = [domain.casefold().strip() for domain in email_domains if domain.strip()]
    matches: list[str] = []
    for org in orgs:
        org_domains = tuple(domain.casefold() for domain in org.email_domains)
        if any(
            _domain_matches(domain, org_domain)
            for domain in normalized_domains
            for org_domain in org_domains
        ):
            matches.append(org.name)
    return tuple(dict.fromkeys(matches))
```

- [ ] **Step 4: Run tests**

Run: `uv run python -m unittest tests.test_org_signals -v`
Expected: PASS.

- [ ] **Step 5: Replace `config/trusted-orgs.json` with the expanded list**

This list is an editorial prior the user may edit later; land it exactly as below. Note the two previous Google entries merge into one.

```json
{
  "registry_version": "2026-07-09-v1",
  "default_topic_groups": ["frontier_ml"],
  "trusted_orgs": [
    {"name": "OpenAI", "aliases": ["OpenAI"], "email_domains": ["openai.com"]},
    {"name": "Google (DeepMind / Research)", "aliases": ["Google DeepMind", "DeepMind", "Google Research", "Google"], "email_domains": ["google.com", "deepmind.com"]},
    {"name": "Anthropic", "aliases": ["Anthropic"], "email_domains": ["anthropic.com"]},
    {"name": "Meta AI", "aliases": ["Meta AI", "FAIR", "Meta Fundamental AI Research"], "email_domains": ["meta.com", "fb.com"]},
    {"name": "Microsoft Research", "aliases": ["Microsoft Research", "MSR"], "email_domains": ["microsoft.com"]},
    {"name": "NVIDIA", "aliases": ["NVIDIA", "NVIDIA Research"], "email_domains": ["nvidia.com"]},
    {"name": "Apple", "aliases": ["Apple", "Apple Machine Learning Research"], "email_domains": ["apple.com"]},
    {"name": "Amazon", "aliases": ["Amazon", "AWS AI", "Amazon Science"], "email_domains": ["amazon.com"]},
    {"name": "Mistral AI", "aliases": ["Mistral AI", "Mistral"], "email_domains": ["mistral.ai"]},
    {"name": "Cohere", "aliases": ["Cohere", "Cohere For AI"], "email_domains": ["cohere.com"]},
    {"name": "DeepSeek", "aliases": ["DeepSeek", "DeepSeek-AI"], "email_domains": ["deepseek.com"]},
    {"name": "Alibaba (Qwen)", "aliases": ["Alibaba", "Qwen Team", "Alibaba Group", "Tongyi Lab"], "email_domains": ["alibaba-inc.com"]},
    {"name": "ByteDance Seed", "aliases": ["ByteDance", "ByteDance Seed"], "email_domains": ["bytedance.com"]},
    {"name": "xAI", "aliases": ["xAI"], "email_domains": ["x.ai"]},
    {"name": "Hugging Face", "aliases": ["Hugging Face"], "email_domains": ["huggingface.co"]},
    {"name": "Allen Institute for AI", "aliases": ["Allen Institute for AI", "AI2"], "email_domains": ["allenai.org"]},
    {"name": "Stanford University", "aliases": ["Stanford University", "Stanford"], "email_domains": ["stanford.edu"]},
    {"name": "Massachusetts Institute of Technology", "aliases": ["Massachusetts Institute of Technology", "MIT"], "email_domains": ["mit.edu"]},
    {"name": "University of California, Berkeley", "aliases": ["University of California, Berkeley", "UC Berkeley", "Berkeley"], "email_domains": ["berkeley.edu"]},
    {"name": "Carnegie Mellon University", "aliases": ["Carnegie Mellon University", "CMU"], "email_domains": ["cmu.edu"]},
    {"name": "University of Oxford", "aliases": ["University of Oxford", "Oxford"], "email_domains": ["ox.ac.uk"]},
    {"name": "University of Cambridge", "aliases": ["University of Cambridge", "Cambridge"], "email_domains": ["cam.ac.uk"]},
    {"name": "ETH Zurich", "aliases": ["ETH Zurich", "ETH Zürich"], "email_domains": ["ethz.ch"]},
    {"name": "EPFL", "aliases": ["EPFL", "École Polytechnique Fédérale de Lausanne"], "email_domains": ["epfl.ch"]},
    {"name": "Mila / Université de Montréal", "aliases": ["Mila", "Université de Montréal", "University of Montreal"], "email_domains": ["mila.quebec", "umontreal.ca"]},
    {"name": "Tsinghua University", "aliases": ["Tsinghua University", "Tsinghua"], "email_domains": ["tsinghua.edu.cn"]},
    {"name": "Peking University", "aliases": ["Peking University"], "email_domains": ["pku.edu.cn"]},
    {"name": "Princeton University", "aliases": ["Princeton University", "Princeton"], "email_domains": ["princeton.edu"]},
    {"name": "New York University", "aliases": ["New York University", "NYU"], "email_domains": ["nyu.edu"]},
    {"name": "University of Washington", "aliases": ["University of Washington"], "email_domains": ["washington.edu"]},
    {"name": "University of Illinois Urbana-Champaign", "aliases": ["University of Illinois Urbana-Champaign", "UIUC"], "email_domains": ["illinois.edu"]},
    {"name": "University of Toronto / Vector Institute", "aliases": ["University of Toronto", "Vector Institute"], "email_domains": ["utoronto.ca", "vectorinstitute.ai"]},
    {"name": "Cornell University", "aliases": ["Cornell University", "Cornell"], "email_domains": ["cornell.edu"]},
    {"name": "Harvard University", "aliases": ["Harvard University", "Harvard"], "email_domains": ["harvard.edu"]},
    {"name": "Caltech", "aliases": ["Caltech", "California Institute of Technology"], "email_domains": ["caltech.edu"]},
    {"name": "KAIST", "aliases": ["KAIST"], "email_domains": ["kaist.ac.kr"]},
    {"name": "National University of Singapore", "aliases": ["National University of Singapore", "NUS"], "email_domains": ["nus.edu.sg"]},
    {"name": "Max Planck Society", "aliases": ["Max Planck", "Max Planck Institute", "MPI"], "email_domains": ["mpg.de"]}
  ]
}
```

- [ ] **Step 6: Run the full suite, lint, and types**

Run: `uv run python -m unittest discover -s tests -v && uv run ruff check . && uv run pyright`
Expected: PASS. (`load_trusted_orgs` and `match_trusted_orgs` behaviour is unchanged; the config keeps every old alias. Every expanded entry inherits `frontier_ml` unless a future entry supplies its own `topic_groups`.)

- [ ] **Step 7: Commit**

```bash
git add paper_radio/discovery/org_signals.py config/trusted-orgs.json tests/test_org_signals.py
git commit -m "Version trusted-org registry and add domain matching

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: Venue-acceptance parser

**Files:**
- Create: `paper_radio/discovery/enrichment.py`
- Test: `tests/test_enrichment.py` (new)

**Interfaces:**
- Consumes: nothing project-specific.
- Produces: `parse_venue_acceptance(comment: str) -> str` in `paper_radio.discovery.enrichment`. Returns a normalized venue string like `"ICML 2026"` or `"TMLR"`, or `""`. Task 8 calls it.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_enrichment.py`:

```python
import unittest

from paper_radio.discovery.enrichment import parse_venue_acceptance


class VenueAcceptanceTest(unittest.TestCase):
    def test_accepted_at_known_venue_returns_venue_and_year(self):
        self.assertEqual(parse_venue_acceptance("Accepted as oral at ICML 2026"), "ICML 2026")

    def test_to_appear_without_year_returns_bare_venue(self):
        self.assertEqual(parse_venue_acceptance("To appear in TMLR"), "TMLR")

    def test_submitted_to_is_not_acceptance(self):
        self.assertEqual(parse_venue_acceptance("Submitted to NeurIPS 2026"), "")

    def test_under_review_is_not_acceptance(self):
        self.assertEqual(parse_venue_acceptance("Under review at ICLR 2027"), "")

    def test_acceptance_marker_without_known_venue_returns_empty(self):
        self.assertEqual(parse_venue_acceptance("Accepted at the Workshop on Fun"), "")

    def test_marker_inside_larger_word_does_not_count(self):
        self.assertEqual(parse_venue_acceptance("Unaccepted draft mentioning ICML 2026"), "")

    def test_venue_name_inside_larger_word_does_not_match(self):
        self.assertEqual(parse_venue_acceptance("Accepted at NAACL 2026"), "NAACL 2026")

    def test_empty_comment_returns_empty(self):
        self.assertEqual(parse_venue_acceptance(""), "")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_enrichment -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'paper_radio.discovery.enrichment'`.

- [ ] **Step 3: Implement**

Create `paper_radio/discovery/enrichment.py`:

```python
import re

VENUE_NAMES: tuple[str, ...] = (
    "NeurIPS",
    "ICML",
    "ICLR",
    "NAACL",
    "EMNLP",
    "COLING",
    "AISTATS",
    "COLM",
    "TMLR",
    "JMLR",
    "TACL",
    "CVPR",
    "ICCV",
    "ECCV",
    "AAAI",
    "IJCAI",
    "SIGIR",
    "CoRL",
    "ICRA",
    "IROS",
    "KDD",
    "ACL",
    "UAI",
    "RSS",
    "CHI",
    "Nature",
    "Science",
)
_ACCEPTANCE_MARKERS: tuple[str, ...] = (
    "accepted",
    "to appear",
    "camera-ready",
    "camera ready",
    "oral",
    "spotlight",
    "poster",
    "published in",
    "published at",
)


def parse_venue_acceptance(comment: str) -> str:
    text = " ".join(comment.split())
    if not text:
        return ""
    lowered = text.casefold()
    if not any(re.search(rf"\b{re.escape(marker)}\b", lowered) for marker in _ACCEPTANCE_MARKERS):
        return ""
    for venue in VENUE_NAMES:
        match = re.search(rf"\b{re.escape(venue)}\b(?:[ '’]*(\d{{4}}))?", text)
        if match:
            year = match.group(1)
            return f"{venue} {year}" if year else venue
    return ""
```

Note the ordering constraint inside `VENUE_NAMES`: `NAACL` before `ACL` is not required for correctness (`\bACL\b` cannot match inside `NAACL`), but keep multi-word-safe names first anyway so future additions stay predictable.

- [ ] **Step 4: Run tests**

Run: `uv run python -m unittest tests.test_enrichment -v`
Expected: PASS (8 tests).

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/enrichment.py tests/test_enrichment.py
git commit -m "Add venue acceptance parser for arXiv comments

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: Author-block extraction from arXiv HTML and page-1 PDF

**Files:**
- Modify: `paper_radio/discovery/enrichment.py`
- Test: `tests/test_enrichment.py`

**Interfaces:**
- Consumes: `pypdf.PdfReader` (existing dependency); `fetch_text`, `ArxivApiError`, `ArxivThrottleError` from `paper_radio.discovery.arxiv`.
- Produces (Task 8 consumes all of these):
  - `AuthorBlock` frozen dataclass with `raw_text: str` and `email_domains: tuple[str, ...]`
  - `extract_author_block(html_text: str) -> AuthorBlock`
  - `extract_text_emails(text: str) -> tuple[str, ...]`
  - `extract_pdf_page1_text(pdf_bytes: bytes) -> str`
  - `fetch_arxiv_html(source_id: str) -> str | None` (None on HTTP 404; re-raises `ArxivThrottleError`)
  - `AUTHOR_BLOCK_MAX_CHARS = 1000`

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_enrichment.py`. The two fixtures mirror the real LaTeXML variants captured from live arXiv pages on 2026-07-09 (interleaved `ltx_personname` style, and `ltx_role_affiliation` style):

```python
from paper_radio.discovery.enrichment import (
    AUTHOR_BLOCK_MAX_CHARS,
    extract_author_block,
    extract_text_emails,
)

INTERLEAVED_STYLE_HTML = """
<article class="ltx_document ltx_authors_1line">
<h1 class="ltx_title ltx_title_document">Gen4U: Unifying Video Generation</h1>
<div class="ltx_authors">
<span class="ltx_creator ltx_role_author">
<span class="ltx_personname">Michael King
<br class="ltx_break">Google DeepMind
<br class="ltx_break">&amp;Aravindh Mahendran
<br class="ltx_break">Google DeepMind
</span><span class="ltx_author_notes">corresponding author
<span class="ltx_text ltx_font_typewriter">viorica@google.com</span></span></span>
</div>
<div id="abstract1" class="ltx_abstract">
<h6 class="ltx_title ltx_title_abstract">Abstract</h6>
<p class="ltx_p">Prior work suggests that Google DeepMind should not leak from here.</p>
</div>
</article>
"""

ROLE_AFFILIATION_STYLE_HTML = """
<article class="ltx_document">
<h1 class="ltx_title ltx_title_document">A Second Paper</h1>
<div class="ltx_authors">
<span class="ltx_creator ltx_role_author">
<span class="ltx_personname">Jane Doe</span>
<span class="ltx_contact ltx_role_affiliation">School of Informatics, University of Edinburgh</span>
<span class="ltx_contact ltx_role_email">j.doe@inf.ed.ac.uk</span>
</span>
</div>
<div id="abstract2" class="ltx_abstract"><p class="ltx_p">Abstract body.</p></div>
</article>
"""


class AuthorBlockTest(unittest.TestCase):
    def test_interleaved_style_captures_affiliation_text_and_emails(self):
        block = extract_author_block(INTERLEAVED_STYLE_HTML)

        self.assertIn("Google DeepMind", block.raw_text)
        self.assertIn("Michael King", block.raw_text)
        self.assertNotIn("should not leak", block.raw_text)
        self.assertEqual(block.email_domains, ("google.com",))

    def test_role_affiliation_style_captures_affiliation_text_and_emails(self):
        block = extract_author_block(ROLE_AFFILIATION_STYLE_HTML)

        self.assertIn("University of Edinburgh", block.raw_text)
        self.assertEqual(block.email_domains, ("inf.ed.ac.uk",))

    def test_page_without_author_block_returns_empty_raw_text(self):
        block = extract_author_block("<html><body><p>plain page a@b.co</p></body></html>")

        self.assertEqual(block.raw_text, "")
        self.assertEqual(block.email_domains, ("b.co",))

    def test_raw_text_is_capped(self):
        padding = "X" * 5000
        html_text = (
            '<div class="ltx_authors"><span class="ltx_personname">'
            + padding
            + '</span></div><div class="ltx_abstract">a</div>'
        )

        block = extract_author_block(html_text)

        self.assertEqual(len(block.raw_text), AUTHOR_BLOCK_MAX_CHARS)

    def test_email_domains_deduplicate_and_casefold(self):
        emails = extract_text_emails("a@Google.COM b@google.com c@cs.stanford.edu")

        self.assertEqual(emails, ("google.com", "cs.stanford.edu"))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_enrichment -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Implement**

Add to `paper_radio/discovery/enrichment.py` (imports go at the top of the file):

```python
import html as html_lib
from dataclasses import dataclass
from io import BytesIO
from urllib.error import HTTPError

from pypdf import PdfReader

from paper_radio.discovery.arxiv import ArxivApiError, ArxivThrottleError, fetch_text

AUTHOR_BLOCK_MAX_CHARS = 1000
_EMAIL_DOMAIN_RE = re.compile(r"[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})")
_EMAIL_SCAN_CHARS = 60000


@dataclass(frozen=True)
class AuthorBlock:
    raw_text: str
    email_domains: tuple[str, ...]


def extract_text_emails(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(match.group(1).casefold() for match in _EMAIL_DOMAIN_RE.finditer(text)))


def extract_author_block(html_text: str) -> AuthorBlock:
    start = html_text.find('class="ltx_authors"')
    end = html_text.find('class="ltx_abstract"', start) if start != -1 else -1
    segment = html_text[start:end] if start != -1 and end != -1 else ""
    plain = html_lib.unescape(re.sub(r"<[^>]+>", " ", segment))
    raw_text = " ".join(plain.split())[:AUTHOR_BLOCK_MAX_CHARS]
    head = html_lib.unescape(html_text[:_EMAIL_SCAN_CHARS])
    return AuthorBlock(raw_text=raw_text, email_domains=extract_text_emails(head))


def extract_pdf_page1_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(pdf_bytes))
    if not reader.pages:
        return ""
    return reader.pages[0].extract_text() or ""


def fetch_arxiv_html(source_id: str) -> str | None:
    url = f"https://arxiv.org/html/{source_id}v1"
    try:
        return fetch_text(url)
    except ArxivThrottleError:
        raise
    except ArxivApiError as error:
        cause = error.__cause__
        if isinstance(cause, HTTPError) and cause.code == 404:
            return None
        raise
```

Notes for the implementer:
- `fetch_text` (arxiv.py:166) already applies the 3s rate lock and raises `ArxivThrottleError` on HTTP 429; reusing it means HTML fetches share the API's rate budget, which is intended.
- `PaperRecord.source_id` is version-stripped (`normalize_arxiv_source_id`), so `v1` is hardcoded; fresh daily candidates are v1, and the PDF fallback covers the rest. (Deliberate simplification of the spec's "version from the Atom id".)
- `extract_pdf_page1_text` is three lines over `pypdf` with no branching worth unit-testing without a real PDF; it is exercised by the network smoke check in Task 12.
- The `class="ltx_authors"` probe cannot false-match the `<article class="ltx_document ltx_authors_1line">` wrapper because the wrapper's class attribute starts with `ltx_document`.

- [ ] **Step 4: Run tests**

Run: `uv run python -m unittest tests.test_enrichment -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/enrichment.py tests/test_enrichment.py
git commit -m "Add author-block extraction from arXiv HTML with PDF fallback helpers

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: Hugging Face daily-papers module with snapshot cache

**Files:**
- Create: `paper_radio/discovery/hf_daily.py`
- Test: `tests/test_hf_daily.py` (new)

**Interfaces:**
- Consumes: `read_json`, `write_json` from `paper_radio.core.io`; `normalize_arxiv_source_id` from `paper_radio.records.papers`.
- Produces (Tasks 8 and 11 consume):
  - `HFDailyEntry` frozen dataclass: `arxiv_source_id: str`, `upvotes: int | None`, `github_repo: str`, `github_stars: int | None`
  - `hf_daily_snapshot_path(root: Path, date: str) -> Path` → `data/triage/hf_daily/<date>.json`
  - `fetch_hf_daily(root: Path, date: str, *, fetch_json: Callable[[str], object] = _fetch_json) -> dict[str, HFDailyEntry]` — keys are version-stripped arXiv source IDs; caches the raw payload; cached dates are never refetched.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_hf_daily.py`:

```python
import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.discovery.hf_daily import fetch_hf_daily, hf_daily_snapshot_path

PAYLOAD = [
    {
        "title": "Entry",
        "paper": {"id": "2607.06559v2", "upvotes": 79, "githubRepo": "org/repo", "githubStars": 1200},
    },
    {"paper": {"id": "2607.06560"}},
    {"not_a_paper": True},
    "garbage",
]


class HFDailyTest(unittest.TestCase):
    def test_fetch_parses_entries_and_strips_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: PAYLOAD)

            self.assertEqual(entries["2607.06559"].upvotes, 79)
            self.assertEqual(entries["2607.06559"].github_repo, "org/repo")
            self.assertEqual(entries["2607.06559"].github_stars, 1200)
            self.assertIsNone(entries["2607.06560"].upvotes)
            self.assertEqual(set(entries), {"2607.06559", "2607.06560"})

    def test_fetch_writes_snapshot_and_never_refetches_cached_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: PAYLOAD)
            snapshot_path = hf_daily_snapshot_path(root, "2026-07-08")
            self.assertTrue(snapshot_path.exists())

            def explode(url: str) -> object:
                raise AssertionError("cached date must not be refetched")

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=explode)

            self.assertIn("2607.06559", entries)

    def test_non_list_payload_yields_empty_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: {"error": "nope"})

            self.assertEqual(entries, {})

    def test_corrupt_cached_snapshot_yields_empty_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot_path = hf_daily_snapshot_path(root, "2026-07-08")
            snapshot_path.parent.mkdir(parents=True)
            snapshot_path.write_text(json.dumps({"weird": "shape"}), encoding="utf-8")

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: PAYLOAD)

            self.assertEqual(entries, {})


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_hf_daily -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement**

Create `paper_radio/discovery/hf_daily.py`:

```python
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from paper_radio.core.io import read_json, write_json
from paper_radio.records.papers import normalize_arxiv_source_id

HF_DAILY_API_URL = "https://huggingface.co/api/daily_papers"
HF_USER_AGENT = "paper-radio/0.1"


@dataclass(frozen=True)
class HFDailyEntry:
    arxiv_source_id: str
    upvotes: int | None
    github_repo: str
    github_stars: int | None


def hf_daily_snapshot_path(root: Path, date: str) -> Path:
    return root / "data" / "triage" / "hf_daily" / f"{date}.json"


def _fetch_json(url: str) -> object:
    request = Request(url, headers={"User-Agent": HF_USER_AGENT})
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _int_or_none(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _parse_payload(payload: object) -> dict[str, HFDailyEntry]:
    if not isinstance(payload, list):
        return {}
    entries: dict[str, HFDailyEntry] = {}
    for item in payload:
        if not isinstance(item, dict):
            continue
        paper: Any = item.get("paper")
        if not isinstance(paper, dict) or not paper.get("id"):
            continue
        source_id = normalize_arxiv_source_id(str(paper["id"]))
        entries.setdefault(
            source_id,
            HFDailyEntry(
                arxiv_source_id=source_id,
                upvotes=_int_or_none(paper.get("upvotes")),
                github_repo=str(paper.get("githubRepo") or ""),
                github_stars=_int_or_none(paper.get("githubStars")),
            ),
        )
    return entries


def fetch_hf_daily(
    root: Path,
    date: str,
    *,
    fetch_json: Callable[[str], object] = _fetch_json,
) -> dict[str, HFDailyEntry]:
    snapshot_path = hf_daily_snapshot_path(root, date)
    if snapshot_path.exists():
        payload = read_json(snapshot_path)
    else:
        payload = fetch_json(f"{HF_DAILY_API_URL}?date={date}")
        write_json(snapshot_path, payload)
    return _parse_payload(payload)
```

- [ ] **Step 4: Run tests**

Run: `uv run python -m unittest tests.test_hf_daily -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/hf_daily.py tests/test_hf_daily.py
git commit -m "Add Hugging Face daily papers fetch with snapshot cache

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 7: Evidence record paths and IO

**Files:**
- Create: `paper_radio/records/evidence.py`
- Test: `tests/test_evidence.py` (new)

**Interfaces:**
- Consumes: `read_json`, `write_json` from `paper_radio.core.io`.
- Produces (Tasks 8 and 11 consume):
  - `evidence_path(root: Path, run_date: str, source: str) -> Path` → `data/triage/evidence/<run_date>/<source>.json`
  - `write_evidence_record(root: Path, run_date: str, source: str, record: dict[str, Any]) -> Path` (sorted keys for deterministic bytes)
  - `load_evidence_record(root: Path, run_date: str, source: str) -> dict[str, Any] | None` (None when absent)

- [ ] **Step 1: Write the failing test**

Create `tests/test_evidence.py`:

```python
import tempfile
import unittest
from pathlib import Path

from paper_radio.records.evidence import evidence_path, load_evidence_record, write_evidence_record


class EvidenceRecordTest(unittest.TestCase):
    def test_round_trip_and_deterministic_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = {"run_date": "2026-07-09", "source": "arxiv", "candidates": [{"paper_id": "arxiv-1"}]}

            path = write_evidence_record(root, "2026-07-09", "arxiv", record)
            first_bytes = path.read_bytes()
            write_evidence_record(root, "2026-07-09", "arxiv", record)

            self.assertEqual(path, evidence_path(root, "2026-07-09", "arxiv"))
            self.assertEqual(path.read_bytes(), first_bytes)
            self.assertEqual(load_evidence_record(root, "2026-07-09", "arxiv"), record)

    def test_load_missing_record_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(load_evidence_record(Path(tmp), "2026-07-09", "arxiv"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run python -m unittest tests.test_evidence -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement**

Create `paper_radio/records/evidence.py`:

```python
from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json, write_json


def evidence_path(root: Path, run_date: str, source: str) -> Path:
    return root / "data" / "triage" / "evidence" / run_date / f"{source}.json"


def write_evidence_record(root: Path, run_date: str, source: str, record: dict[str, Any]) -> Path:
    path = evidence_path(root, run_date, source)
    write_json(path, record, sort_keys=True)
    return path


def load_evidence_record(root: Path, run_date: str, source: str) -> dict[str, Any] | None:
    path = evidence_path(root, run_date, source)
    if not path.exists():
        return None
    loaded = read_json(path)
    return loaded if isinstance(loaded, dict) else None
```

- [ ] **Step 4: Run tests**

Run: `uv run python -m unittest tests.test_evidence -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/records/evidence.py tests/test_evidence.py
git commit -m "Add triage evidence record paths and IO

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 8: Enrichment orchestration

**Files:**
- Modify: `paper_radio/discovery/enrichment.py`
- Test: `tests/test_enrichment.py`

**Interfaces:**
- Consumes: everything produced by Tasks 1-7 — exact names: `PaperRecord` enrichment fields (Task 1), `match_trusted_orgs` / `match_trusted_org_domains` / `load_trusted_org_registry` (Task 3), `parse_venue_acceptance` / `extract_author_block` / `extract_text_emails` / `extract_pdf_page1_text` / `fetch_arxiv_html` (Tasks 4-5), `fetch_hf_daily` / `HFDailyEntry` (Task 6), `write_evidence_record` / `load_evidence_record` (Task 7), `download_pdf_bytes` from `paper_radio.discovery.source_fetch`.
- Produces (Task 10 consumes):
  - `EnrichmentSummary` frozen dataclass with `run_date: str`, `source: str`, `candidate_path: Path`, `evidence_path: Path`, `total: int`, `enriched: int`, `skipped: int`, `by_affiliation_source: dict[str, int]`, `trusted_org_count: int`, `venue_accepted_count: int`, `hf_matched_count: int`, `error_count: int`, and a `to_dict() -> dict[str, object]` method.
  - `enrich_candidate_batch(root: Path, candidate_path: Path, *, fresh: bool = False, include_hf: bool = True, fetch_html: Callable[[str], str | None] = fetch_arxiv_html, fetch_pdf_page1: Callable[[str], str] = _fetch_pdf_page1, fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]] = fetch_hf_daily) -> EnrichmentSummary`

**Behaviour contract (each bullet is a test):**
1. Candidate with `author_affiliations` from the Atom feed → `affiliation_source="atom"`, no artifact fetch.
2. Candidate without affiliations, HTML available → affiliations extracted from author block, `affiliation_source="html"`, `email_domains` set, `trusted_orgs` populated via alias match on the block text and domain match on emails.
3. HTML 404 (`fetch_html` returns None) → `fetch_pdf_page1` used, `affiliation_source="pdf_page1"`.
4. Both fetchers fail with an ordinary exception → `affiliation_source="none"`, `enrichment_error` recorded in the evidence row, remaining candidates still processed.
5. `ArxivThrottleError` mid-batch → partial progress written (candidate JSON + evidence), exception re-raised.
6. Already-enriched candidates (non-empty `affiliation_source`) are skipped unless `fresh=True`; a second run with exploding fetchers succeeds and leaves both files byte-identical.
7. HF entries annotate matching candidates (`hf_daily_date/upvotes/stars`); `include_hf=False` skips HF entirely; an HF fetch exception is swallowed (annotations stay empty).
8. `venue_acceptance` is computed from `comment` for every candidate, even skipped ones with empty stored venue but non-empty comment (venue parsing is cheap and deterministic — recompute every run).
9. Missing candidate file → `RuntimeError` naming the path.
10. Every newly matched evidence row records the current `registry_version` and the union of `organization_topic_groups` for its matched organizations. A skipped candidate preserves those fields from its previous evidence row so a later registry edit is not falsely attributed to an old match.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_enrichment.py`:

```python
import json
import tempfile
from pathlib import Path

from paper_radio.discovery.arxiv import ArxivThrottleError
from paper_radio.discovery.enrichment import enrich_candidate_batch
from paper_radio.discovery.hf_daily import HFDailyEntry
from paper_radio.records.evidence import load_evidence_record


def _candidate(source_id: str, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "paper_id": f"arxiv-{source_id}",
        "source": "arxiv",
        "source_id": source_id,
        "title": f"Paper {source_id}",
        "authors": ["Ada Lovelace"],
        "author_affiliations": [],
        "abstract": "An abstract.",
        "published_at": "2026-07-08T00:00:00Z",
        "updated_at": "2026-07-08T00:00:00Z",
        "categories": ["cs.LG"],
        "pdf_url": f"https://arxiv.org/pdf/{source_id}",
        "abs_url": f"https://arxiv.org/abs/{source_id}",
        "source_types": ["arxiv_recent"],
        "status": "candidate",
        "comment": "",
        "candidate_submitted_date": "2026-07-08",
    }
    base.update(overrides)
    return base


def _write_batch(root: Path, run_date: str, candidates: list[dict[str, object]]) -> Path:
    candidate_dir = root / "data" / "candidates" / run_date
    candidate_dir.mkdir(parents=True, exist_ok=True)
    path = candidate_dir / "arxiv.json"
    path.write_text(json.dumps(candidates, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _write_trusted_orgs(
    root: Path,
    *,
    version: str = "2026-07-09-test-v1",
    topic_groups: tuple[str, ...] = ("frontier_ml",),
) -> None:
    config_path = root / "config" / "trusted-orgs.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(
            {
                "registry_version": version,
                "default_topic_groups": list(topic_groups),
                "trusted_orgs": [
                    {
                        "name": "Google (DeepMind / Research)",
                        "aliases": ["Google DeepMind", "DeepMind"],
                        "email_domains": ["google.com"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


GOOGLE_HTML = (
    '<div class="ltx_authors"><span class="ltx_personname">Michael King '
    "Google DeepMind viorica@google.com</span></div>"
    '<div class="ltx_abstract">Abstract.</div>'
)


def _no_html(source_id: str) -> str | None:
    raise AssertionError(f"unexpected HTML fetch for {source_id}")


def _no_pdf(url: str) -> str:
    raise AssertionError(f"unexpected PDF fetch for {url}")


def _no_hf(root: Path, date: str) -> dict[str, HFDailyEntry]:
    return {}


class EnrichCandidateBatchTest(unittest.TestCase):
    def test_atom_affiliations_short_circuit_without_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.1", author_affiliations=["DeepMind"])])

            summary = enrich_candidate_batch(
                root, path, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "atom")
            self.assertEqual(candidates[0]["trusted_orgs"], ["Google (DeepMind / Research)"])
            self.assertEqual(summary.by_affiliation_source, {"atom": 1})

    def test_html_extraction_populates_affiliations_domains_and_trusted_orgs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.2")])

            summary = enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "html")
            self.assertEqual(candidates[0]["email_domains"], ["google.com"])
            self.assertEqual(candidates[0]["trusted_orgs"], ["Google (DeepMind / Research)"])
            self.assertEqual(summary.trusted_org_count, 1)
            evidence = load_evidence_record(root, "2026-07-09", "arxiv")
            assert evidence is not None
            self.assertIn("Google DeepMind", evidence["candidates"][0]["author_block_excerpt"])
            self.assertEqual(evidence["candidates"][0]["registry_version"], "2026-07-09-test-v1")
            self.assertEqual(evidence["candidates"][0]["organization_topic_groups"], ["frontier_ml"])

    def test_skipped_candidate_preserves_original_registry_lineage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.20")])
            enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )
            _write_trusted_orgs(root, version="2026-07-10-test-v2", topic_groups=("robotics",))

            enrich_candidate_batch(
                root,
                path,
                fetch_html=_no_html,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )

            evidence = load_evidence_record(root, "2026-07-09", "arxiv")
            assert evidence is not None
            self.assertEqual(evidence["candidates"][0]["registry_version"], "2026-07-09-test-v1")
            self.assertEqual(evidence["candidates"][0]["organization_topic_groups"], ["frontier_ml"])

    def test_html_404_falls_back_to_pdf_page1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.3")])

            enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: None,
                fetch_pdf_page1=lambda url: "Jane Doe, DeepMind, j@google.com",
                fetch_hf=_no_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "pdf_page1")
            self.assertEqual(candidates[0]["email_domains"], ["google.com"])

    def test_fetch_errors_mark_none_and_do_not_stop_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.4"), _candidate("2607.5")])

            def flaky_html(source_id: str) -> str | None:
                if source_id == "2607.4":
                    raise ValueError("boom")
                return GOOGLE_HTML

            summary = enrich_candidate_batch(
                root, path, fetch_html=flaky_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "none")
            self.assertEqual(candidates[1]["affiliation_source"], "html")
            self.assertEqual(summary.error_count, 1)
            evidence = load_evidence_record(root, "2026-07-09", "arxiv")
            assert evidence is not None
            self.assertIn("boom", evidence["candidates"][0]["enrichment_error"])

    def test_throttle_persists_partial_progress_then_reraises(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.6"), _candidate("2607.7")])

            def throttled_html(source_id: str) -> str | None:
                if source_id == "2607.7":
                    raise ArxivThrottleError("429")
                return GOOGLE_HTML

            with self.assertRaises(ArxivThrottleError):
                enrich_candidate_batch(
                    root, path, fetch_html=throttled_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
                )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "html")
            self.assertEqual(candidates[1]["affiliation_source"], "")

    def test_second_run_is_noop_with_identical_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.8")])
            enrich_candidate_batch(
                root, path, fetch_html=lambda s: GOOGLE_HTML, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )
            candidate_bytes = path.read_bytes()
            evidence_file = root / "data" / "triage" / "evidence" / "2026-07-09" / "arxiv.json"
            evidence_bytes = evidence_file.read_bytes()

            summary = enrich_candidate_batch(
                root, path, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            self.assertEqual(path.read_bytes(), candidate_bytes)
            self.assertEqual(evidence_file.read_bytes(), evidence_bytes)
            self.assertEqual(summary.skipped, 1)

    def test_fresh_re_enriches_already_enriched_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.9", affiliation_source="none")])

            summary = enrich_candidate_batch(
                root,
                path,
                fresh=True,
                fetch_html=lambda s: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "html")
            self.assertEqual(summary.enriched, 1)

    def test_hf_entries_annotate_matching_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.10"), _candidate("2607.11")])
            entry = HFDailyEntry(arxiv_source_id="2607.10", upvotes=42, github_repo="", github_stars=None)

            enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda s: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=lambda r, d: {"2607.10": entry} if d == "2026-07-08" else {},
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["hf_daily_upvotes"], 42)
            self.assertEqual(candidates[0]["hf_daily_date"], "2026-07-08")
            self.assertIsNone(candidates[1]["hf_daily_upvotes"])

    def test_hf_fetch_failure_is_swallowed_and_leaves_annotations_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.13")])

            def broken_hf(r: Path, d: str) -> dict[str, HFDailyEntry]:
                raise OSError("hf down")

            summary = enrich_candidate_batch(
                root, path, fetch_html=lambda s: GOOGLE_HTML, fetch_pdf_page1=_no_pdf, fetch_hf=broken_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0].get("hf_daily_date", ""), "")
            self.assertEqual(summary.hf_matched_count, 0)

    def test_venue_acceptance_computed_from_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.12", comment="Accepted at ICML 2026")])

            summary = enrich_candidate_batch(
                root, path, fetch_html=lambda s: GOOGLE_HTML, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["venue_acceptance"], "ICML 2026")
            self.assertEqual(summary.venue_accepted_count, 1)

    def test_missing_candidate_file_raises_runtime_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "data" / "candidates" / "2026-07-09" / "arxiv.json"

            with self.assertRaises(RuntimeError):
                enrich_candidate_batch(root, missing, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_enrichment -v`
Expected: FAIL with `ImportError: cannot import name 'enrich_candidate_batch'`.

- [ ] **Step 3: Implement**

Add to `paper_radio/discovery/enrichment.py` (new imports at top of file: `import json`, `from collections.abc import Callable`, `from pathlib import Path`, `from typing import Any`, plus the project imports shown):

```python
from paper_radio.discovery.hf_daily import HFDailyEntry, fetch_hf_daily
from paper_radio.discovery.org_signals import (
    TrustedOrg,
    load_trusted_org_registry,
    match_trusted_org_domains,
    match_trusted_orgs,
)
from paper_radio.discovery.source_fetch import download_pdf_bytes
from paper_radio.records.evidence import load_evidence_record, write_evidence_record

_CODE_LINK_RE = re.compile(r"\b(?:github\.com|gitlab\.com|huggingface\.co)/\S+", re.IGNORECASE)


@dataclass(frozen=True)
class EnrichmentSummary:
    run_date: str
    source: str
    candidate_path: Path
    evidence_path: Path
    total: int
    enriched: int
    skipped: int
    by_affiliation_source: dict[str, int]
    trusted_org_count: int
    venue_accepted_count: int
    hf_matched_count: int
    error_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "run_date": self.run_date,
            "source": self.source,
            "candidate_path": self.candidate_path.as_posix(),
            "evidence_path": self.evidence_path.as_posix(),
            "total": self.total,
            "enriched": self.enriched,
            "skipped": self.skipped,
            "by_affiliation_source": self.by_affiliation_source,
            "trusted_org_count": self.trusted_org_count,
            "venue_accepted_count": self.venue_accepted_count,
            "hf_matched_count": self.hf_matched_count,
            "error_count": self.error_count,
        }


def _fetch_pdf_page1(pdf_url: str) -> str:
    return extract_pdf_page1_text(download_pdf_bytes(pdf_url))


def _write_candidates(candidate_path: Path, candidates: list[dict[str, Any]]) -> None:
    candidate_path.write_text(json.dumps(candidates, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _topic_groups_for_matches(matched_orgs: list[str], orgs: tuple[TrustedOrg, ...]) -> list[str]:
    matched_names = set(matched_orgs)
    return sorted(
        {
            group
            for org in orgs
            if org.name in matched_names
            for group in org.topic_groups
        }
    )


def _evidence_row(
    candidate: dict[str, Any],
    excerpt: str,
    error: str,
    *,
    registry_version: str,
    organization_topic_groups: list[str],
) -> dict[str, Any]:
    comment = str(candidate.get("comment") or "")
    abstract = str(candidate.get("abstract") or "")
    return {
        "paper_id": str(candidate.get("paper_id", "")),
        "affiliation_source": str(candidate.get("affiliation_source") or ""),
        "author_block_excerpt": excerpt,
        "extracted_affiliations": list(candidate.get("author_affiliations") or []),
        "email_domains": list(candidate.get("email_domains") or []),
        "trusted_orgs": list(candidate.get("trusted_orgs") or []),
        "registry_version": registry_version,
        "organization_topic_groups": organization_topic_groups,
        "comment": comment,
        "venue_acceptance": str(candidate.get("venue_acceptance") or ""),
        "code_link": bool(_CODE_LINK_RE.search(comment) or _CODE_LINK_RE.search(abstract)),
        "hf_daily": (
            {
                "date": str(candidate.get("hf_daily_date") or ""),
                "upvotes": candidate.get("hf_daily_upvotes"),
                "github_stars": candidate.get("hf_github_stars"),
            }
            if candidate.get("hf_daily_date")
            else None
        ),
        "enrichment_error": error,
    }


def enrich_candidate_batch(
    root: Path,
    candidate_path: Path,
    *,
    fresh: bool = False,
    include_hf: bool = True,
    fetch_html: Callable[[str], str | None] = fetch_arxiv_html,
    fetch_pdf_page1: Callable[[str], str] = _fetch_pdf_page1,
    fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]] = fetch_hf_daily,
) -> EnrichmentSummary:
    if not candidate_path.exists():
        raise RuntimeError(f"Candidate batch not found: {candidate_path}")
    run_date = candidate_path.parent.name
    source = candidate_path.stem
    loaded = json.loads(candidate_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list):
        raise RuntimeError(f"Expected candidate list in {candidate_path}")
    candidates: list[dict[str, Any]] = [dict(candidate) for candidate in loaded]
    registry_version, orgs = load_trusted_org_registry(root)

    hf_entries: dict[str, tuple[str, HFDailyEntry]] = {}
    if include_hf:
        hf_dates = sorted(
            {str(candidate.get("candidate_submitted_date") or "") for candidate in candidates} - {""} | {run_date}
        )
        for hf_date in hf_dates:
            try:
                for source_id, entry in fetch_hf(root, hf_date).items():
                    hf_entries.setdefault(source_id, (hf_date, entry))
            except Exception:  # noqa: BLE001 - HF is optional; never fail the run on it
                continue

    previous_evidence = load_evidence_record(root, run_date, source)
    previous_rows: dict[str, dict[str, Any]] = {}
    if previous_evidence:
        for row in previous_evidence.get("candidates", []):
            if isinstance(row, dict) and row.get("paper_id"):
                previous_rows[str(row["paper_id"])] = row

    rows: list[dict[str, Any]] = []
    enriched = skipped = errors = 0
    by_affiliation_source: dict[str, int] = {}
    throttle: ArxivThrottleError | None = None

    for candidate in candidates:
        candidate["venue_acceptance"] = parse_venue_acceptance(str(candidate.get("comment") or ""))
        hf_hit = hf_entries.get(str(candidate.get("source_id") or ""))
        if hf_hit is not None:
            hf_date, entry = hf_hit
            candidate["hf_daily_date"] = hf_date
            candidate["hf_daily_upvotes"] = entry.upvotes
            candidate["hf_github_stars"] = entry.github_stars

        already_enriched = bool(str(candidate.get("affiliation_source") or ""))
        if already_enriched and not fresh:
            skipped += 1
            previous_row = previous_rows.get(str(candidate.get("paper_id", "")))
            excerpt = str(previous_row.get("author_block_excerpt", "")) if previous_row else ""
            error = str(previous_row.get("enrichment_error", "")) if previous_row else ""
            previous_registry_version = str(previous_row.get("registry_version", "")) if previous_row else ""
            previous_topic_groups = (
                [str(group) for group in previous_row.get("organization_topic_groups", [])]
                if previous_row
                else []
            )
            affiliation_source = str(candidate["affiliation_source"])
            by_affiliation_source[affiliation_source] = by_affiliation_source.get(affiliation_source, 0) + 1
            rows.append(
                _evidence_row(
                    candidate,
                    excerpt,
                    error,
                    registry_version=previous_registry_version,
                    organization_topic_groups=previous_topic_groups,
                )
            )
            continue

        excerpt = ""
        error = ""
        if throttle is not None:
            candidate["affiliation_source"] = ""
            rows.append(
                _evidence_row(
                    candidate,
                    "",
                    "",
                    registry_version=registry_version,
                    organization_topic_groups=[],
                )
            )
            continue
        if candidate.get("author_affiliations"):
            candidate["affiliation_source"] = "atom"
        else:
            try:
                html_text = fetch_html(str(candidate.get("source_id") or ""))
                if html_text is not None:
                    block = extract_author_block(html_text)
                    excerpt = block.raw_text
                    candidate["email_domains"] = list(block.email_domains)
                    candidate["affiliation_source"] = "html"
                else:
                    page1 = fetch_pdf_page1(str(candidate.get("pdf_url") or ""))
                    excerpt = " ".join(page1.split())[:AUTHOR_BLOCK_MAX_CHARS]
                    candidate["email_domains"] = list(extract_text_emails(page1))
                    candidate["affiliation_source"] = "pdf_page1"
            except ArxivThrottleError as caught:
                throttle = caught
                candidate["affiliation_source"] = ""
                rows.append(
                    _evidence_row(
                        candidate,
                        "",
                        "",
                        registry_version=registry_version,
                        organization_topic_groups=[],
                    )
                )
                continue
            except Exception as caught:  # noqa: BLE001 - a single paper must not kill the batch
                candidate["affiliation_source"] = "none"
                error = str(caught)
                errors += 1

        alias_texts = [*list(candidate.get("author_affiliations") or []), excerpt]
        matched = list(
            dict.fromkeys(
                [
                    *match_trusted_orgs([text for text in alias_texts if text], orgs),
                    *match_trusted_org_domains(list(candidate.get("email_domains") or []), orgs),
                ]
            )
        )
        candidate["trusted_orgs"] = matched
        organization_topic_groups = _topic_groups_for_matches(matched, orgs)
        enriched += 1
        affiliation_source = str(candidate["affiliation_source"])
        by_affiliation_source[affiliation_source] = by_affiliation_source.get(affiliation_source, 0) + 1
        rows.append(
            _evidence_row(
                candidate,
                excerpt,
                error,
                registry_version=registry_version,
                organization_topic_groups=organization_topic_groups,
            )
        )

    _write_candidates(candidate_path, candidates)
    record = {
        "run_date": run_date,
        "source": source,
        "candidate_path": f"data/candidates/{run_date}/{source}.json",
        "candidates": rows,
    }
    written_evidence_path = write_evidence_record(root, run_date, source, record)
    if throttle is not None:
        raise throttle

    return EnrichmentSummary(
        run_date=run_date,
        source=source,
        candidate_path=candidate_path,
        evidence_path=written_evidence_path,
        total=len(candidates),
        enriched=enriched,
        skipped=skipped,
        by_affiliation_source=by_affiliation_source,
        trusted_org_count=sum(1 for candidate in candidates if candidate.get("trusted_orgs")),
        venue_accepted_count=sum(1 for candidate in candidates if candidate.get("venue_acceptance")),
        hf_matched_count=sum(1 for candidate in candidates if candidate.get("hf_daily_date")),
        error_count=errors,
    )
```

Implementation notes:
- On throttle, remaining candidates keep `affiliation_source=""` so a rerun resumes exactly where this run stopped; partial candidate/evidence writes happen before the re-raise.
- The `_evidence_row` for HF uses `hf_daily_date` presence as the "matched" marker; idempotence holds because HF snapshots are cached by Task 6 (no refetch) — but stub `fetch_hf` in idempotence tests anyway, as done above.
- The batch `.md` file is deliberately not regenerated; it is a fetch-time human view, while the `.json` is the downstream contract. (Documented deviation — keep it.)

- [ ] **Step 4: Run tests, lint, and types**

Run: `uv run python -m unittest tests.test_enrichment -v && uv run ruff check . && uv run pyright`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/discovery/enrichment.py tests/test_enrichment.py
git commit -m "Add candidate batch enrichment orchestration with evidence records

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 9: Surface new signals in the shortlist prompt

**Files:**
- Modify: `paper_radio/prompts/shortlist.py:10-27` and the prompt body at `paper_radio/prompts/shortlist.py:82-89`
- Test: `tests/test_agent_jobs.py` or wherever `_compact_candidate`/`build_candidate_shortlist_prompt` is currently tested — search with `grep -rn "shortlist" tests/` and extend the matching test file; if none tests `_compact_candidate`, add the test below to a new class in `tests/test_enrichment.py`.

**Interfaces:**
- Consumes: candidate JSON fields written by Task 8.
- Produces: shortlist prompt sees `affiliation_source`, `venue_acceptance`, `hf_daily_upvotes` per candidate.

- [ ] **Step 1: Write the failing test**

```python
from paper_radio.prompts.shortlist import _compact_candidate


class CompactCandidateTest(unittest.TestCase):
    def test_compact_candidate_passes_enrichment_signal_fields_through(self):
        candidate = {
            "paper_id": "arxiv-2607.1",
            "title": "T",
            "abstract": "A",
            "authors": ["Ada"],
            "trusted_orgs": ["Google (DeepMind / Research)"],
            "affiliation_source": "html",
            "venue_acceptance": "ICML 2026",
            "hf_daily_upvotes": 42,
        }

        compact = _compact_candidate(candidate)

        self.assertEqual(compact["affiliation_source"], "html")
        self.assertEqual(compact["venue_acceptance"], "ICML 2026")
        self.assertEqual(compact["hf_daily_upvotes"], 42)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run python -m unittest tests.test_enrichment -v`
Expected: FAIL — the new keys are absent from the compact dict.

- [ ] **Step 3: Implement**

In `SHORTLIST_CANDIDATE_FIELDS` (shortlist.py:10-27), insert after `"trusted_orgs",`:

```python
    "affiliation_source",
    "venue_acceptance",
    "hf_daily_upvotes",
```

In the prompt body (after the "Penalize vague benchmark inflation..." bullet, shortlist.py:87-88), add one bullet:

```python
- Trusted-org matches and venue acceptance are quality priors, not gates; papers without them compete on equal terms.
  Treat hf_daily_upvotes as a popularity signal, not a quality signal.
```

- [ ] **Step 4: Run the full suite**

Run: `uv run python -m unittest discover -s tests -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add paper_radio/prompts/shortlist.py tests/
git commit -m "Surface enrichment signals in candidate shortlist prompt

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 10: enrich-candidates CLI command and daily-run integration

**Files:**
- Modify: `paper_radio/cli.py`
- Modify: `paper_radio/episodes/daily.py:294-364`
- Test: `tests/test_daily_run.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `enrich_candidate_batch`, `EnrichmentSummary` (Task 8).
- Produces: CLI `enrich-candidates --run-date DATE [--source arxiv] [--fresh] [--skip-hf]`; `run_daily(..., skip_enrichment: bool = False)`; CLI `daily-run --skip-enrichment` flag.

- [ ] **Step 1: Write the failing tests**

In `tests/test_daily_run.py`, add a wiring test. Follow the file's existing stub pattern (it uses `unittest.mock.patch` context managers around `run_daily`); patch enrichment with a fake that mutates the candidate file, then assert the durable side effect:

```python
    def test_daily_run_enriches_candidate_batch_before_shortlist(self):
        # Arrange exactly like the existing happy-path run_daily test in this file
        # (same patches for shortlist/selection/review/episode stages), but WITHOUT
        # skip_enrichment, and add:
        def fake_enrich(root, candidate_path, **kwargs):
            candidates = json.loads(candidate_path.read_text(encoding="utf-8"))
            for candidate in candidates:
                candidate["affiliation_source"] = "html"
            candidate_path.write_text(json.dumps(candidates), encoding="utf-8")

        with patch("paper_radio.episodes.daily.enrich_candidate_batch", side_effect=fake_enrich):
            ...  # run_daily(...) as in the existing happy-path test
        candidates = json.loads(candidate_path.read_text(encoding="utf-8"))
        self.assertEqual(candidates[0]["affiliation_source"], "html")
```

In `tests/test_cli.py`, add parser-wiring tests following that file's existing conventions:

```python
    def test_enrich_candidates_parser_defaults(self):
        args = build_parser().parse_args(["enrich-candidates", "--run-date", "2026-07-09"])

        self.assertEqual(args.run_date, "2026-07-09")
        self.assertEqual(args.source, "arxiv")
        self.assertFalse(args.fresh)
        self.assertFalse(args.skip_hf)

    def test_daily_run_parser_accepts_skip_enrichment(self):
        args = build_parser().parse_args(["daily-run", "--agent", "codex", "--skip-enrichment"])

        self.assertTrue(args.skip_enrichment)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_daily_run tests.test_cli -v`
Expected: FAIL (`AttributeError: ... 'enrich_candidate_batch'` on patch / `unrecognized arguments`).

- [ ] **Step 3: Implement the daily-run integration**

In `paper_radio/episodes/daily.py`:

Add the import:

```python
from paper_radio.discovery.enrichment import enrich_candidate_batch
```

Add the parameter `skip_enrichment: bool = False` to `run_daily(...)` (after `episode_paper_limit`, daily.py:308).

Insert the enrichment call immediately after the candidate-pool-size check (after daily.py:343, before `_ensure_candidate_shortlist`):

```python
    if not skip_enrichment:
        enrich_candidate_batch(root, resolved_candidate_path, fresh=fresh)
```

Then update every existing `run_daily(` call in `tests/test_daily_run.py` (lines ~236, 319, 408, 464, 557, 647, 678) to pass `skip_enrichment=True` — those tests exercise other stages and must not hit enrichment's network defaults. Only the new wiring test runs with enrichment patched.

- [ ] **Step 4: Implement the CLI command and flag**

In `paper_radio/cli.py`:

Add the import:

```python
from paper_radio.discovery.enrichment import enrich_candidate_batch
```

Add the command handler (near `cmd_candidate_preset`):

```python
def cmd_enrich_candidates(args: argparse.Namespace) -> None:
    run_date = args.run_date or date.today().isoformat()
    candidate_path = PROJECT_ROOT / "data" / "candidates" / run_date / f"{args.source}.json"
    summary = enrich_candidate_batch(
        PROJECT_ROOT,
        candidate_path,
        fresh=args.fresh,
        include_hf=not args.skip_hf,
    )
    print(json.dumps(summary.to_dict(), indent=2))
```

Register it in `build_parser()`:

```python
    enrich_parser = subparsers.add_parser("enrich-candidates")
    enrich_parser.add_argument("--run-date", help="Candidate batch date, defaults to today")
    enrich_parser.add_argument("--source", default="arxiv", help="Candidate source file stem, e.g. arxiv")
    enrich_parser.add_argument("--fresh", action="store_true", help="Re-enrich candidates that were already enriched")
    enrich_parser.add_argument("--skip-hf", action="store_true", help="Skip the Hugging Face daily-papers cross-reference")
    enrich_parser.set_defaults(func=cmd_enrich_candidates)
```

Add to the `daily-run` subparser:

```python
    daily_run_parser.add_argument(
        "--skip-enrichment",
        action="store_true",
        help="Skip candidate enrichment (affiliations, venue acceptance, HF daily cross-reference)",
    )
```

and pass `skip_enrichment=args.skip_enrichment` in `cmd_daily_run`'s `run_daily(...)` call.

- [ ] **Step 5: Run the full suite, lint, and types**

Run: `uv run python -m unittest discover -s tests -v && uv run ruff check . && uv run pyright`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add paper_radio/cli.py paper_radio/episodes/daily.py tests/test_daily_run.py tests/test_cli.py
git commit -m "Wire candidate enrichment into daily run and CLI

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 11: Retrospective triage report

**Files:**
- Create: `paper_radio/triage/__init__.py` (empty)
- Create: `paper_radio/triage/report.py`
- Modify: `paper_radio/cli.py`
- Test: `tests/test_triage_report.py` (new)

**Interfaces:**
- Consumes: candidate batches (`data/candidates/<date>/<source>.json`), evidence records (Task 7 loader), shortlists (`data/triage/shortlists/<date>/<source>.json` — shape: `{"selected_papers": [{"paper_id": ...}]}`), reviews (`data/reviews/<paper_id>.json` — shape per `REVIEW_SCHEMA`: `research_score`, `podcast_score`, `verdict`), `fetch_hf_daily` (Task 6).
- Produces:
  - `build_triage_report(root: Path, since: str, until: str, source: str = "arxiv", *, fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]] = fetch_hf_daily) -> dict[str, Any]`
  - `render_triage_report_markdown(report: dict[str, Any]) -> str`
  - `write_triage_report(root: Path, report: dict[str, Any]) -> Path` → `data/triage/reports/<since>__<until>__<source>.md`
  - CLI `triage-report --since DATE [--until DATE] [--source arxiv]`

**Report dict shape (exact contract):**

```python
{
    "since": "2026-07-09",
    "until": "2026-07-10",
    "source": "arxiv",
    "days": [
        {
            "run_date": "2026-07-09",
            "candidates": 3,
            "enriched_by_source": {"html": 2, "none": 1},
            "shortlisted": 2,
            "gaps": [],           # e.g. ["no evidence record", "no shortlist"]
            "recall": {
                "trusted_org": {"total": 2, "shortlisted": 1, "missed": [{"paper_id": "...", "title": "...", "signals": ["trusted_org:Google (DeepMind / Research)"]}]},
                "venue_accepted": {"total": 1, "shortlisted": 1, "missed": []},
                "hf_daily": {"total": 1, "shortlisted": 0, "missed": [{"paper_id": "...", "title": "...", "signals": ["hf_daily:2026-07-09"]}]},
            },
        }
    ],
    "gap_dates": ["2026-07-10"],  # dates in range with no candidate batch at all
    "precision": {
        "reviewed": 2,
        "research_scores": [8.0, 3.0],
        "podcast_scores": [7.0, 6.0],
        "low_research_reviews": 1,   # research_score < LOW_RESEARCH_SCORE (5.0)
        "verdicts": {"solid": 1, "weak": 1},
    },
}
```

**Rules:**
- Date range iterates calendar days from `since` to `until` inclusive (`datetime.date` arithmetic). A day with no candidate file goes to `gap_dates` and produces no `days` entry.
- Signal groups per candidate: `trusted_org` when `trusted_orgs` non-empty; `venue_accepted` when `venue_acceptance` non-empty; `hf_daily` when the candidate's `source_id` appears in any HF snapshot for `candidate_submitted_date` (falling back to `run_date`) through +3 days — the report calls `fetch_hf` for each date in that window (Task 6 caching makes repeat calls free), and an exception from `fetch_hf` adds `"hf fetch failed"` to that day's `gaps` and leaves HF recall at zero.
- Recall counts use the shortlist's `selected_papers` paper IDs. Missing shortlist file → `"no shortlist"` gap; recall totals still computed with `shortlisted: 0` and all signal papers listed as missed only when a shortlist exists — without one, leave `missed` empty (there was no decision to grade).
- Precision aggregates across all days: for every shortlisted paper with a review file, collect `research_score`, `podcast_score`, `verdict` (verdict casefolded for the histogram). `LOW_RESEARCH_SCORE = 5.0`, counted with `<` (strict).
- No LLM calls anywhere. Deterministic given files + HF snapshots.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_triage_report.py`:

```python
import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.triage.report import LOW_RESEARCH_SCORE, build_triage_report, render_triage_report_markdown, write_triage_report


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _candidate(source_id: str, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "paper_id": f"arxiv-{source_id}",
        "source_id": source_id,
        "title": f"Paper {source_id}",
        "trusted_orgs": [],
        "venue_acceptance": "",
        "affiliation_source": "html",
        "candidate_submitted_date": "2026-07-08",
    }
    base.update(overrides)
    return base


def _seed_day(root: Path, run_date: str) -> None:
    _write_json(
        root / "data" / "candidates" / run_date / "arxiv.json",
        [
            _candidate("2607.1", trusted_orgs=["Google (DeepMind / Research)"]),
            _candidate("2607.2", venue_acceptance="ICML 2026"),
            _candidate("2607.3"),
        ],
    )
    _write_json(
        root / "data" / "triage" / "evidence" / run_date / "arxiv.json",
        {"run_date": run_date, "source": "arxiv", "candidates": []},
    )
    _write_json(
        root / "data" / "triage" / "shortlists" / run_date / "arxiv.json",
        {"selected_papers": [{"paper_id": "arxiv-2607.2"}, {"paper_id": "arxiv-2607.3"}]},
    )
    _write_json(
        root / "data" / "reviews" / "arxiv-2607.2.json",
        {"paper_id": "arxiv-2607.2", "research_score": 8.0, "podcast_score": 7.0, "verdict": "Solid"},
    )
    _write_json(
        root / "data" / "reviews" / "arxiv-2607.3.json",
        {"paper_id": "arxiv-2607.3", "research_score": 3.0, "podcast_score": 6.0, "verdict": "weak"},
    )
    # Pre-cache HF snapshots for the +3-day window so no fetch is needed.
    for offset_date in ("2026-07-08", "2026-07-09", "2026-07-10", "2026-07-11"):
        payload = (
            [{"paper": {"id": "2607.1", "upvotes": 10}}] if offset_date == "2026-07-09" else []
        )
        _write_json(root / "data" / "triage" / "hf_daily" / f"{offset_date}.json", payload)


class TriageReportTest(unittest.TestCase):
    def test_recall_counts_and_missed_lists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")

            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            day = report["days"][0]
            self.assertEqual(day["candidates"], 3)
            self.assertEqual(day["recall"]["trusted_org"]["total"], 1)
            self.assertEqual(day["recall"]["trusted_org"]["shortlisted"], 0)
            self.assertEqual(day["recall"]["trusted_org"]["missed"][0]["paper_id"], "arxiv-2607.1")
            self.assertEqual(day["recall"]["venue_accepted"]["shortlisted"], 1)
            self.assertEqual(day["recall"]["venue_accepted"]["missed"], [])
            self.assertEqual(day["recall"]["hf_daily"]["total"], 1)
            self.assertEqual(day["recall"]["hf_daily"]["shortlisted"], 0)

    def test_precision_aggregates_reviews_of_shortlisted_papers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")

            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            precision = report["precision"]
            self.assertEqual(precision["reviewed"], 2)
            self.assertEqual(precision["low_research_reviews"], 1)
            self.assertEqual(precision["verdicts"], {"solid": 1, "weak": 1})
            self.assertLess(3.0, LOW_RESEARCH_SCORE)

    def test_dates_without_candidates_are_gap_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")

            report = build_triage_report(root, "2026-07-09", "2026-07-10")

            self.assertEqual(report["gap_dates"], ["2026-07-10"])
            self.assertEqual(len(report["days"]), 1)

    def test_missing_shortlist_is_reported_as_gap_not_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")
            (root / "data" / "triage" / "shortlists" / "2026-07-09" / "arxiv.json").unlink()

            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            day = report["days"][0]
            self.assertIn("no shortlist", day["gaps"])
            self.assertEqual(day["shortlisted"], 0)
            self.assertEqual(day["recall"]["trusted_org"]["missed"], [])

    def test_hf_fetch_failure_is_gap_and_zero_hf_recall(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")
            for snapshot in (root / "data" / "triage" / "hf_daily").glob("*.json"):
                snapshot.unlink()

            def broken(root_arg: Path, date: str) -> dict[str, object]:
                raise OSError("down")

            report = build_triage_report(root, "2026-07-09", "2026-07-09", fetch_hf=broken)

            day = report["days"][0]
            self.assertIn("hf fetch failed", day["gaps"])
            self.assertEqual(day["recall"]["hf_daily"]["total"], 0)

    def test_report_markdown_written_to_reports_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")
            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            path = write_triage_report(root, report)

            self.assertEqual(path, root / "data" / "triage" / "reports" / "2026-07-09__2026-07-09__arxiv.md")
            text = path.read_text(encoding="utf-8")
            self.assertIn("2026-07-09", text)
            self.assertIn("trusted_org", text)


if __name__ == "__main__":
    unittest.main()
```

Note: `_seed_day` pre-caches HF snapshots, so `build_triage_report` with the default `fetch_hf` never touches the network in these tests (Task 6 reads the cache first).

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m unittest tests.test_triage_report -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'paper_radio.triage'`.

- [ ] **Step 3: Implement**

Create empty `paper_radio/triage/__init__.py`, then `paper_radio/triage/report.py`:

```python
import json
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json
from paper_radio.discovery.hf_daily import HFDailyEntry, fetch_hf_daily

LOW_RESEARCH_SCORE = 5.0
HF_LOOKAHEAD_DAYS = 3


def _date_range(since: str, until: str) -> list[str]:
    start = date.fromisoformat(since)
    end = date.fromisoformat(until)
    if end < start:
        raise ValueError("until must not be before since")
    return [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days + 1)]


def _shortlisted_ids(root: Path, run_date: str, source: str) -> list[str] | None:
    path = root / "data" / "triage" / "shortlists" / run_date / f"{source}.json"
    if not path.exists():
        return None
    record = read_json(path)
    if not isinstance(record, dict) or not isinstance(record.get("selected_papers"), list):
        return None
    return [str(paper["paper_id"]) for paper in record["selected_papers"] if isinstance(paper, dict) and paper.get("paper_id")]


def _hf_source_ids(
    root: Path,
    base_dates: set[str],
    fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]],
) -> tuple[set[str], bool]:
    matched: set[str] = set()
    failed = False
    check_dates: set[str] = set()
    for base in base_dates:
        try:
            start = date.fromisoformat(base)
        except ValueError:
            continue
        for offset in range(HF_LOOKAHEAD_DAYS + 1):
            check_dates.add((start + timedelta(days=offset)).isoformat())
    for check_date in sorted(check_dates):
        try:
            matched.update(fetch_hf(root, check_date))
        except Exception:  # noqa: BLE001 - report degrades, never crashes, on HF failure
            failed = True
    return matched, failed


def _recall_group(
    members: list[dict[str, Any]],
    shortlisted: set[str] | None,
    signal_label: Callable[[dict[str, Any]], str],
) -> dict[str, Any]:
    total = len(members)
    if shortlisted is None:
        return {"total": total, "shortlisted": 0, "missed": []}
    hits = [candidate for candidate in members if str(candidate.get("paper_id")) in shortlisted]
    missed = [
        {
            "paper_id": str(candidate.get("paper_id")),
            "title": str(candidate.get("title", "")),
            "signals": [signal_label(candidate)],
        }
        for candidate in members
        if str(candidate.get("paper_id")) not in shortlisted
    ]
    return {"total": total, "shortlisted": len(hits), "missed": missed}


def build_triage_report(
    root: Path,
    since: str,
    until: str,
    source: str = "arxiv",
    *,
    fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]] = fetch_hf_daily,
) -> dict[str, Any]:
    days: list[dict[str, Any]] = []
    gap_dates: list[str] = []
    research_scores: list[float] = []
    podcast_scores: list[float] = []
    verdicts: dict[str, int] = {}
    reviewed = 0

    for run_date in _date_range(since, until):
        candidate_path = root / "data" / "candidates" / run_date / f"{source}.json"
        if not candidate_path.exists():
            gap_dates.append(run_date)
            continue
        loaded = read_json(candidate_path)
        candidates: list[dict[str, Any]] = [item for item in loaded if isinstance(item, dict)] if isinstance(loaded, list) else []
        gaps: list[str] = []
        evidence_path = root / "data" / "triage" / "evidence" / run_date / f"{source}.json"
        if not evidence_path.exists():
            gaps.append("no evidence record")

        shortlisted_list = _shortlisted_ids(root, run_date, source)
        if shortlisted_list is None:
            gaps.append("no shortlist")
        shortlisted = set(shortlisted_list) if shortlisted_list is not None else None

        base_dates = {str(candidate.get("candidate_submitted_date") or run_date) for candidate in candidates}
        hf_ids, hf_failed = _hf_source_ids(root, base_dates, fetch_hf)
        if hf_failed:
            gaps.append("hf fetch failed")

        trusted = [candidate for candidate in candidates if candidate.get("trusted_orgs")]
        venue = [candidate for candidate in candidates if candidate.get("venue_acceptance")]
        hf_members = [candidate for candidate in candidates if str(candidate.get("source_id")) in hf_ids]

        enriched_by_source: dict[str, int] = {}
        for candidate in candidates:
            key = str(candidate.get("affiliation_source") or "")
            enriched_by_source[key] = enriched_by_source.get(key, 0) + 1

        days.append(
            {
                "run_date": run_date,
                "candidates": len(candidates),
                "enriched_by_source": enriched_by_source,
                "shortlisted": len(shortlisted) if shortlisted is not None else 0,
                "gaps": gaps,
                "recall": {
                    "trusted_org": _recall_group(
                        trusted, shortlisted, lambda c: "trusted_org:" + ",".join(str(org) for org in c.get("trusted_orgs", []))
                    ),
                    "venue_accepted": _recall_group(
                        venue, shortlisted, lambda c: f"venue:{c.get('venue_acceptance', '')}"
                    ),
                    "hf_daily": _recall_group(hf_members, shortlisted, lambda c: f"hf_daily:{run_date}"),
                },
            }
        )

        for paper_id in shortlisted_list or []:
            review_path = root / "data" / "reviews" / f"{paper_id}.json"
            if not review_path.exists():
                continue
            review = read_json(review_path)
            if not isinstance(review, dict):
                continue
            reviewed += 1
            if isinstance(review.get("research_score"), int | float):
                research_scores.append(float(review["research_score"]))
            if isinstance(review.get("podcast_score"), int | float):
                podcast_scores.append(float(review["podcast_score"]))
            verdict = str(review.get("verdict", "")).casefold().strip()
            if verdict:
                verdicts[verdict] = verdicts.get(verdict, 0) + 1

    return {
        "since": since,
        "until": until,
        "source": source,
        "days": days,
        "gap_dates": gap_dates,
        "precision": {
            "reviewed": reviewed,
            "research_scores": research_scores,
            "podcast_scores": podcast_scores,
            "low_research_reviews": sum(1 for score in research_scores if score < LOW_RESEARCH_SCORE),
            "verdicts": verdicts,
        },
    }


def render_triage_report_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Triage Report {report['since']} to {report['until']} ({report['source']})",
        "",
    ]
    if report["gap_dates"]:
        lines.extend([f"Dates with no candidate batch: {', '.join(report['gap_dates'])}", ""])
    for day in report["days"]:
        lines.append(f"## {day['run_date']}")
        lines.append("")
        lines.append(f"- Candidates: {day['candidates']}")
        lines.append(f"- Shortlisted: {day['shortlisted']}")
        lines.append(f"- Enrichment sources: {json.dumps(day['enriched_by_source'], sort_keys=True)}")
        if day["gaps"]:
            lines.append(f"- Gaps: {', '.join(day['gaps'])}")
        for group_name, group in day["recall"].items():
            lines.append(f"- Recall {group_name}: {group['shortlisted']}/{group['total']} shortlisted")
            for missed in group["missed"]:
                lines.append(f"  - missed {missed['paper_id']}: {missed['title']} [{'; '.join(missed['signals'])}]")
        lines.append("")
    precision = report["precision"]
    lines.extend(
        [
            "## Precision (shortlisted papers with completed reviews)",
            "",
            f"- Reviewed: {precision['reviewed']}",
            f"- Low research-score reviews (< {LOW_RESEARCH_SCORE}): {precision['low_research_reviews']}",
            f"- Research scores: {precision['research_scores']}",
            f"- Podcast scores: {precision['podcast_scores']}",
            f"- Verdicts: {json.dumps(precision['verdicts'], sort_keys=True)}",
            "",
        ]
    )
    return "\n".join(lines)


def write_triage_report(root: Path, report: dict[str, Any]) -> Path:
    path = root / "data" / "triage" / "reports" / f"{report['since']}__{report['until']}__{report['source']}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_triage_report_markdown(report), encoding="utf-8")
    return path
```

- [ ] **Step 4: Wire the CLI command**

In `paper_radio/cli.py` add:

```python
from paper_radio.triage.report import build_triage_report, write_triage_report


def cmd_triage_report(args: argparse.Namespace) -> None:
    until = args.until or date.today().isoformat()
    report = build_triage_report(PROJECT_ROOT, args.since, until, args.source)
    path = write_triage_report(PROJECT_ROOT, report)
    print(json.dumps({"report_path": str(path), "gap_dates": report["gap_dates"], "days": len(report["days"])}, indent=2))
```

and in `build_parser()`:

```python
    triage_report_parser = subparsers.add_parser("triage-report")
    triage_report_parser.add_argument("--since", required=True, help="First run date (inclusive)")
    triage_report_parser.add_argument("--until", help="Last run date (inclusive), defaults to today")
    triage_report_parser.add_argument("--source", default="arxiv", help="Candidate source file stem")
    triage_report_parser.set_defaults(func=cmd_triage_report)
```

- [ ] **Step 5: Run tests, lint, and types**

Run: `uv run python -m unittest tests.test_triage_report -v && uv run ruff check . && uv run pyright`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add paper_radio/triage/ paper_radio/cli.py tests/test_triage_report.py
git commit -m "Add retrospective triage report command

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 12: Full quality gate and network smoke check

**Files:**
- No new files; verification only (plus fixes if anything surfaces).

- [ ] **Step 1: Run the full quality gate**

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: all pass with zero errors.

- [ ] **Step 2: Network smoke check (requires internet; per the repo testing skill, unit tests do not replace this)**

Create a throwaway candidate batch with two real arXiv IDs — one with HTML (a known Google DeepMind paper), one likely PDF-only path exercise is optional — then enrich it against the real repo root under a scratch run-date, inspect, and clean up:

```bash
uv run python - <<'EOF'
import json
from pathlib import Path
batch = [
    {
        "paper_id": "arxiv-2607.06856", "source": "arxiv", "source_id": "2607.06856",
        "title": "Gen4U", "authors": ["Michael King"], "author_affiliations": [],
        "abstract": "smoke", "published_at": "2026-07-07T00:00:00Z", "updated_at": "2026-07-07T00:00:00Z",
        "categories": ["cs.CV"], "pdf_url": "https://arxiv.org/pdf/2607.06856",
        "abs_url": "https://arxiv.org/abs/2607.06856", "source_types": ["arxiv_recent"],
        "status": "candidate", "comment": "", "candidate_submitted_date": "2026-07-07",
    }
]
path = Path("data/candidates/smoke-run/arxiv.json")
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(batch, indent=2) + "\n", encoding="utf-8")
EOF
uv run python -m paper_radio.cli enrich-candidates --run-date smoke-run
```

Expected: the summary JSON shows `"by_affiliation_source": {"html": 1}`, `"trusted_org_count": 1` (Google via author block and/or `google.com` email domain), and `data/triage/evidence/smoke-run/arxiv.json` contains a `Google DeepMind` author-block excerpt. Then verify idempotence and clean up:

```bash
uv run python -m paper_radio.cli enrich-candidates --run-date smoke-run   # expect skipped: 1, no network fetch delay
rm -rf data/candidates/smoke-run data/triage/evidence/smoke-run
```

- [ ] **Step 3: Verify no generated artifacts are staged**

```bash
git status --short
```

Expected: no entries under `data/candidates/`, `data/triage/`, or `data/papers/`. (`data/triage/hf_daily/` snapshots may exist locally from the smoke check — they must remain untracked; if `git status` shows them, they are covered by existing ignore rules for `data/`; do not add them.)

- [ ] **Step 4: Final commit if any fixes were needed, otherwise done**

```bash
git status
```

If the working tree is clean, the implementation is complete.

---

## Self-Review Notes

- Spec coverage: affiliation enrichment (Tasks 5+8), atom short-circuit (Task 8 test 1), trusted-org email domains + ~38-entry expansion + version/topic lineage (Tasks 3+8), venue acceptance (Tasks 2+4), HF daily with snapshot cache (Task 6), deterministic evidence records (Tasks 7+8), shortlist prompt signals with popularity-not-quality framing (Task 9), `daily-run` integration + `--skip-enrichment` + standalone `enrich-candidates --fresh/--skip-hf` (Task 10), `triage-report` with signal-recall/selected-review precision proxies, gaps, and report-time HF window fetching (Task 11), 429 partial-progress handling (Task 8 test 5), idempotence (Task 8 test 6).
- Deliberate deviations from the spec, all documented inline: no `enriched_at` timestamp in evidence files (byte-idempotence), HTML version hardcoded to `v1` (records are version-stripped; PDF fallback covers misses), candidate `.md` not regenerated on enrichment (the `.json` is the downstream contract).
- Phase 2 deferrals: multi-lane promotion, metadata-assessment batching, rejected-pool audits, counterfactual selection reporting, and production science-check routing. Their design depends on Phase 1 shadow reports and measured science-check token cost.
- Out of scope, per spec: title gates, OpenAlex, blog streams, and org-based hard filtering.
