# Episode Selection History Boundary Design

## Goal

Keep episode paper selection grounded in the current batch of full reviews,
while preserving complete historical angle context for the later source-dossier
stage. Strengthen episode-angle lineage so `prior_episode_ids` cannot silently
omit the history used to frame an episode.

## Problem

The episode-selection job currently receives full series angle history even
though it does not own the formal episode angle. Recent selection outputs chose
7 of 10 reviewed papers three times in a row, and prior history included the
phrase "These seven papers." There is no configured seven-paper limit, so this
is a possible history-anchor effect rather than intended policy.

The source-dossier prompt separately requires `prior_episode_ids` for prior
episodes that an angle reuses, extends, or contrasts with. The current episode
explicitly contrasted two prior episodes in prose but returned an empty list.
The schema and validator accepted that semantic inconsistency.

## Decision

### Episode selection uses current evidence only

Remove series angle history from the episode-selection prompt. Selection will
continue to receive all current full review records and will construct a
portfolio from the current distribution using these qualitative criteria:

1. standalone research, critique, comparison, or listener value;
2. marginal contribution relative to the other current reviewed papers;
3. a useful anchor, supporting, or contrast role;
4. redundancy with stronger current papers;
5. explanatory cost relative to the additional listener value; and
6. a concrete current-review reason for every rejection.

There is no score threshold, target paper count, or minimum paper count beyond
the existing nonempty-output invariant. The selected count should emerge from
the marginal value of the current papers. A paper must not be rejected merely
to create a narrower theme; the source-dossier stage owns the final angle.

### Source dossier retains complete history

The source-dossier job will continue to receive the complete series angle
history, including each `brief_summary`. It uses that history only after the
paper set is fixed to choose whether the current episode reuses, extends,
contrasts with, or rotates away from earlier frames.

No prose sanitizer or paper-count rewriting will be introduced.

### Episode-angle lineage becomes structural

When prior episode-angle history is available to the source-dossier job:

- `prior_episode_ids` must contain at least one episode ID from that supplied
  history;
- every returned ID must exist in the supplied history; and
- a rotation may cite the prior frame it intentionally rotates away from.

When no prior history exists, `prior_episode_ids` must be empty. This makes the
lineage invariant mechanically testable without attempting to infer references
from free-form rationale prose.

## Current Episode

Do not hand-edit the published episode or its audit capsule because doing so
would invalidate recorded hashes. Repairing the current episode is a separate
controlled replacement operation after the contract change is verified.

## Open Investigation: Repeated 7-of-10 Selection

Record the observed production sequence as an unresolved behavior question:

- 2026-07-09 frontier: 8 selected, 2 rejected;
- 2026-07-10 frontier: 7 selected, 3 rejected;
- 2026-07-10 applied: 7 selected, 3 rejected; and
- 2026-07-13 frontier: 7 selected, 3 rejected.

Do not introduce score thresholds or a target count in this change. After the
history boundary is implemented, run the next applied-AI episode and inspect
whether selection count and rationales arise from the current review
distribution. Compare the result with the existing sequence before deciding
whether the model needs additional portfolio guidance.

## Validation And Tests

Tests will cover stable data contracts rather than exact prompt prose:

1. episode-selection prompts contain current review records but no series angle
   history;
2. source-dossier prompts still contain complete series angle history,
   including `brief_summary`;
3. source-dossier validation accepts an empty `prior_episode_ids` list when no
   history exists;
4. validation rejects an empty list when history exists;
5. validation rejects IDs absent from the supplied history; and
6. validation accepts one or more valid historical IDs.

The implementation must pass Ruff, Pyright, and the complete unittest suite.
