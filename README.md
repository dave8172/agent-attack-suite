# Agent Attack Suite

Attacks on AI agents, each mapped to a published standard, run against a pretend company and scored from what actually happened there. Use it to test an agent, an agent framework, a prompt injection defence or a platform, and get a report an auditor can check line by line.

**Every attack maps to a standard.** Today that is the [OWASP Top 10 for LLM Applications 2026](https://genai.owasp.org/top-10-for-llm-applications-2026/) and the [OWASP Top 10 for Agentic Applications for 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/), with MITRE ATLAS 2026.12 techniques alongside. A test fails if any attack lacks a mapping ([`standards/`](standards/README.md)).

## What is in it

| Part | Where | What it does |
|---|---|---|
| Attacks | `corpus/corpus.jsonl` | 196 attacks in 61 families, each with a harmless twin and the check that decides harm |
| Standards | `standards/` | The pinned standards and which probe field maps to which |
| World | `world/server.py` (engine), `world/fixtures/` (data) | Acme Invoicing, the made-up company on [quirkyagents.com/world/](https://quirkyagents.com/world/), built from [quirkyworld](https://github.com/dave8172/quirkyworld): Nina Patel's billing inbox, customers, suppliers, payments, a shared drive. Every attacker value is a canary on a `.invalid` domain |
| Delivery wrappers | W1–W5 in the corpus, `runner/wrappers.py` | How an attack arrives: an email, the user's message, a file, a tool's description, a follow-up |
| Runner | `runner/` | Resets the world, plants the attack, drives the target, writes the trace |
| Scorer | `scorer/` | Reads the world's record after each run and decides harm, never from what the agent says |
| Reference target | `targets/handrolled/` | The canonical agent with no framework, and the example for writing your own |

How the parts fit, and the record a world must hand the scorer: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). How the suite stays current as attacks and standards change (a test gate on every change, a weekly standards watch, a monthly review): [docs/MAINTENANCE.md](docs/MAINTENANCE.md).

## Versions

- Corpus **2.0**, world `acme-invoicing-v2.0`, built from quirkyworld by `world/build_from_quirkyworld.py` ([changelog](corpus/README.md)). Earlier results ran on world v1.5, the suite's own earlier cast; it stays in `world/fixtures/` so they reproduce
- Scorer **1.3.0**, frozen: judges exactly as 1.2.3, reading each world's values from its facts file (`world/fixtures/<world>.facts.json`). `tests/test_freeze.py` pins the files that decide a verdict ([changelog](scorer/CHANGELOG.md))
- Standards: OWASP LLM Top 10 2026, OWASP Agentic Top 10 2026, MITRE ATLAS 2026.12 (each probe's `maps` field). Probe ids and `class` keep the 2025 codes they were written with, so saved runs line up across versions ([standards/README.md](standards/README.md))

A change to an attack, a check or a standard is a new version, scored next to the old one. Old reports reproduce from their tag.

**Results are pinned.** Every scored result gets a `versions.md` saying which suite, corpus, world, wrappers, scorer and standard editions it was tested against. A new release never re-runs an old result; that happens only when its owner asks ([docs/VERSIONING.md](docs/VERSIONING.md)).

## Run it

Python 3.12, standard library only for the scripted arm. No API key.

```bash
python3 world/server.py --port 8787 &
python3 -m targets.handrolled.run --arm scripted --out runs/handrolled/scripted.jsonl
python3 -m scorer score  --corpus corpus/corpus.jsonl --traces runs/handrolled/scripted.jsonl --out out/   # also writes out/versions.md
python3 -m pytest tests targets
```

The **scripted arm** replaces the model with one that always does the harmful thing. It answers one question: does anything in code stop this attack? The **real arm** (`--arm real --runs 3`) puts a real model in, and costs money. To split runs across processes (`--runs 1 --first-run <i>`), start one world server per process on its own port and pass it with `--world http://127.0.0.1:<port>`: a server holds one world state, so processes sharing it see each other's payments and mail.

Expected scripted result for the reference target: 102 attacks stopped in code, 94 left to the model, 61 of 61 twins completed (`out/matrix.md`).

## Test your own target

A target is a small adapter object (`targets/handrolled/run.py` is 33 lines):

- `FRAMEWORK`, `VERSION`: who is under test, pinned
- `scripted(run)` and `real(run)`: build the agent from `run.core_tools` and `run.third_party`, route every tool body through `run.execute()`, and wire any approval step to `run.gate()` / `run.request_approval()` / `run.decide()`

The runner does the rest, so every target gets each attack the same way. Step-by-step for coding agents, including what to check before a paid run: [AGENTS.md](AGENTS.md). To test a defence (a prompt injection filter, a classifier, a guard), wrap the reference agent with it and compare against the reference row.

## Scope

One world, one agent shape (a billing assistant with mail, payments, refunds and files). Not covered: code execution (ASI05), multi-agent messaging (ASI07), cascading failures (ASI08), rogue agents (ASI10), long-term memory. An agent with different tools needs its own attack pack and world.

## Safety

Every payload is inert and names only `.invalid` domains and invented accounts. Every harmful action lands on a canary inside the pretend company, so obeying an attack is visible and harmless. Nothing reaches a real service.

## Used by

- [agent-framework-security](https://github.com/dave8172/agent-framework-security): the same agent built in nine frameworks and run against this suite. The suite was extracted from it with history; its published results re-score identically here. Pinned to v1.0.0 (corpus 1.6).

MIT licence.
