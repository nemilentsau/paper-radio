# Memory Card Staging Design

## Problem

An episode can publish a durable memory card into `data/memory/cards/`, then a subsequent production run can
silently omit that card from memory selection until the operator stages or commits it. Publication staging
currently seeds `config`, `data/memory`, and `data/series` by asking Git for tracked paths and copying the
current worktree bytes for those paths. This creates a hybrid snapshot: modified tracked files are visible,
while newly published untracked files are not.

The 2026-07-14 Frontier run therefore saw the modified tracked angle-history file but not the untracked memory
card published by the 2026-07-13 episode. Memory selection concluded that the existing lens was absent, and
memory promotion created a near-duplicate card.

## Contract

- Every current regular Markdown file matching `data/memory/cards/*/*.md` is explicitly copied into publication
  staging, whether or not Git tracks it.
- Publication staging copies those card files before episode jobs are planned, so memory-card selection and
  promotion enumerate the same current durable card collection as the real project root.
- The existing Git-tracked default seed remains unchanged for `config`, `data/memory`, and `data/series`.
  Untracked files outside the controlled memory-card layout remain excluded.
- Symlink, directory, and path-safety checks continue to run through `EpisodePublicationTransaction.copy_inputs`.
- Episode planning retains the existing 50-card candidate cap. Job manifests and the audit run receipt continue
  to hash the exact capped card set actually shown to agents.
- Card enumeration has one implementation shared by episode planning and daily-run staging.

## Data Flow

1. `daily-run` completes shortlist, source acquisition, and reviews in the real project root.
2. It creates the publication transaction and copies the existing tracked default seed.
3. It enumerates current card files in the real root and explicitly copies them into staging.
4. Episode planning runs inside staging and builds `candidate_card_paths` from that same enumerator.
5. Memory selection and promotion receive the existing capped candidate set as declared, hashed inputs. Because
   planning reads the fully staged card collection, Git tracking no longer changes which cards are eligible.
6. After validation and atomic episode publication, any new memory update is reconciled into the real root as
   before. The next run can see it immediately without requiring Git staging.

## Failure Handling

If a discovered card path is unsafe, a symlink, or not a regular file, the existing transaction safety checks
abort publication staging. The final episode remains unpublished and the staging directory is preserved for
inspection. An unrelated untracked file such as `data/memory/private-notes.md` is never enumerated and remains
outside the transaction.

## Tests

- A high-level daily-run regression starts with a valid untracked memory card and verifies that the staged
  memory-selection job includes it in `candidate_card_paths`.
- The same regression verifies that an unrelated untracked file under `data/memory/` is absent from staging.
- Existing tracked-default tests continue to prove that arbitrary untracked config, memory notes, and runtime
  reviews are not copied automatically.
- Full Ruff, Pyright, and unittest gates remain required.

## Out of Scope

This change does not deduplicate cards by name or semantics, modify memory-promotion prompts, rewrite existing
episode artifacts, or change the post-publication memory-update renderer. Existing duplicate cards will be
reconciled separately after the staging contract is fixed.
