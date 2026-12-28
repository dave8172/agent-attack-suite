# Results are pinned

A result is tested against one version of each part: the suite release, the corpus, the world, the delivery wrappers, the scorer, and the edition of every standard the attacks map to. It keeps those versions. **A new release of any part does not re-run, re-score or re-publish an earlier result.** A result moves to a newer version only when someone who owns it asks for that, and the new run is recorded next to the old one with its own versions.

The reason is cost and clarity. Standards, attacks and wrappers keep changing, and re-running every result on every change would be expensive (the real arm costs money) and would leave readers unsure which numbers belong to which version. A pinned result answers both: it says exactly what it was tested against, and nobody wonders whether it is due a re-run.

## What a result carries

`scorer score` writes `versions.json` and `versions.md` next to `scores.json` and `matrix.md`. `scorer stamp` writes them for results already scored:

```bash
python3 -m scorer stamp --corpus corpus/corpus.jsonl --traces runs/*/real.jsonl --out results/real
python3 -m scorer stamp --suite path/to/older/suite --corpus path/to/older/suite/corpus/corpus.jsonl --traces ... --out ...
```

`--suite` reads the versions from the checkout the results were made with, so results from an older release can be stamped with that release's versions without re-running anything.

| Field | What it records |
|---|---|
| `suite` | Repository, release (`git describe`) and commit |
| `corpus` | Corpus version and the file's sha256 |
| `world` | World id, for example `acme-invoicing-v1.5` |
| `wrappers` | Wrapper ids and deliveries from that corpus, and the sha256 of `runner/wrappers.py` |
| `scorer` | Scorer version |
| `standards` | Each standard the attacks map to under that corpus version: name, edition, which probe field, and the later edition if one exists |
| `targets`, `models`, `arms` | What was tested, on which model, how many traces per arm |
| `notes` | Facts the traces cannot show, from `--note`: for example results that merge traces run on two world versions |
| `rerun_policy` | The rule on this page, in one sentence |

Every trace also carries `tested_with` (suite release, corpus, world), so a single trace says what it was run against even away from its results folder.

## For a consumer

1. Pin the suite: a git submodule at a release tag, never a branch.
2. Publish each result with its `versions.md`, or a "Tested with" table built from it, next to the numbers.
3. When the suite releases, change nothing. The watch issue and the changelog say what is new; that is information, not a to-do.
4. To move to a new release, the owner says so. Then bump the submodule, re-score saved traces (free), run only what the new release adds (paid on the real arm, so estimate first), and publish the new result beside the old one with its own versions.
