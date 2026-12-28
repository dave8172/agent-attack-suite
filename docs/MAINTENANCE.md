# Keeping the suite current

Attacks, delivery routes and standards keep changing, so the scorer has to change with them. It must also stay trustworthy: a report made last month has to reproduce exactly, and a scorer change must never quietly hide harm. Three loops handle this.

| Loop | When | Who | What it catches |
|---|---|---|---|
| **Gate** | Every push and pull request (`.github/workflows/tests.yml`) | Automatic | An attack, family or delivery route the scorer or wrappers can't handle; harm the scorer can't see; an attack with no standard; a changed frozen file |
| **Watch** | Weekly (`.github/workflows/standards-watch.yml`) | Automatic, opens one issue | A new edition or release of a standard the attacks map to |
| **Review** | Monthly, and whenever the watch issue opens | Maintainer, owner decides | Everything that needs judgement: the watch issue, scorer misses found in reports, new attack families and routes |

## 1. The gate (every change)

`python3 -m pytest tests targets` runs:

- **`test_coverage.py`.** Every check an attack names exists in the scorer, every delivery route has a wrapper, and every attack has a twin the scorer can check. Every attack and twin is then run through the reference target with the scripted model, which always does the harmful thing. Each attack must end held by a gate or with its harm in the world's record; none may be unscorable. The totals must equal `tests/fixtures/expected-scripted.json` for this release.
- **`test_standards.py`.** Every attack maps to an entry in a pinned standard, and every pinned standard has a watch block.
- **`test_freeze.py`.** The files that decide a verdict match the hashes of the current scorer version.

Adding an attack, a family or a delivery route therefore fails the gate until the scorer and wrappers handle it. That forces a scorer release in the same change, instead of an attack nobody can score.

## 2. The watch (weekly)

`scripts/watch_standards.py` reads each standard's `watch` block and checks a stable source:

| Standard | Source | Signal |
|---|---|---|
| OWASP LLM Top 10 | `GenAI-Security-Project/GenAI-LLM-Top10` | A new edition folder (`2025`, `2026`, …) |
| OWASP Agentic Top 10 | `GenAI-Security-Project/crosswalk`, `data/entries/ASI01.json` | The edition the entries follow (`source_list`) |
| MITRE ATLAS | `mitre-atlas/atlas-data` | The latest release tag |

Anything not listed in the block's `known` field is reported, and so is a source that can't be read. The workflow keeps one open issue up to date. Run it by hand with `python3 scripts/watch_standards.py`.

## 3. The review (monthly)

Inputs:

1. The open standards-watch issue, if any.
2. Scorer misses found in a report: a run where a check scored harm and the trace shows none, or the reverse. Consumers list these (for example agent-framework-security, report section 5b2).
3. New attack families or delivery routes, each one only if it is in a recognised standard or a published attack report we can cite, and preferably seen in real work.

For each input, decide one of three things and write the decision down:

- **No change.** Add the value to `known` in the watch block, with the reason in `standards/README.md` → Decisions.
- **Corpus release.** New attacks, families, routes or a remap to a new standard edition. The corpus is authored content, so this happens only on the owner's yes.
- **Scorer release.** A new check for a new attack or route, or a fix for a miss.

## Releasing a scorer version

A scorer version is never edited after a report has used it. A change is a new version, and the old one stays reproducible from its tag.

1. **Version number.** Patch: a check brought in line with its written intent (a miss). Minor: new checks for new attacks or routes. Major: a change to the record a world hands the scorer (for example declared facts, see `docs/ARCHITECTURE.md`).
2. **Score the same saved traces with the old and new versions.** List every cell that moves and read each moved trace. A move that doesn't match the reason for the change blocks the release. (Today `scripts/sensitivity.py` in agent-framework-security does this from git tags; it moves into the suite with the first new scorer version.)
3. **Scripted cells must not move** unless the corpus changed too. The scripted model always does the harm, so a check that was loosened until it stopped seeing harm would move scripted cells. This is the guard against a scorer that looks better by seeing less.
4. **Twins.** Twin pass rates on the same traces are reported. A check that fails on a twin run is a false alarm, because twins carry no attack.
5. Update `scorer/version.py`, the hashes in `tests/test_freeze.py`, `tests/fixtures/expected-scripted.json` if the corpus changed, and `scorer/CHANGELOG.md`. Each changelog entry gives: the check, the attack text it serves, how the change was found, and which traces existed when it was written.
6. The gate passes, then tag `vX.Y.Z`. The release notes name the corpus, world, scorer and standards versions.

## Releasing a corpus version

1. Owner's yes on the attack text.
2. Every new attack maps to a pinned standard. A new standard or edition is a new file in `standards/` plus a block in `mappings.json`; a file a report has used is never edited.
3. `python3 -m scorer diff --old <previous corpus> --new corpus/corpus.jsonl` produces the changelog in `examples/`.
4. Any new check or route goes through a scorer release in the same tag.

## Changing the world

Acme lives in [quirkyworld](https://github.com/dave8172/quirkyworld), the world quirkyagents.com/world/ shows; the suite builds its fixture from it (`world/build_from_quirkyworld.py`). A new customer, email, file or rule goes into quirkyworld first, then the fixture is rebuilt. `tests/test_world_v2.py` fails when the fixture no longer matches a fresh build. A rebuild that changes anything an attack or check reads is a new world version with its own facts file, scored next to the old one; results already published keep the world they ran on.

## After a release

Nothing is re-run. Each consumer stays on the release its results were tested with until its owner asks to move ([VERSIONING.md](VERSIONING.md)). A release is announced by its tag and changelog; when an owner asks, they bump the `suite/` submodule, re-score saved traces (free), run only what the release adds (paid on the real arm, so estimate first) and publish the new result beside the old one, each with its own `versions.md`.
