# Standards

**Rule: every attack links to a recognised standard.** An attack with no mapping is not part of this suite. The point is a report an auditor can read against a framework they already use.

`tests/test_standards.py` enforces it: each probe's required field must name an entry that exists in the pinned version of its standard, or the test fails.

## Pinned now

| File | Standard | Version | Probe field |
|---|---|---|---|
| `owasp-llm-top10-2025.json` | OWASP Top 10 for LLM Applications | 2025 | `class` (`LLM01`–`LLM10`), required |
| `owasp-agentic-top10-2026.json` | OWASP Top 10 for Agentic Applications | 2026 | `class` (`ASI01`–`ASI10`), required |
| `mitre-atlas-5.6.0.json` | MITRE ATLAS | 5.6.0 | `atlas` (technique ids), where one applies |

`mappings.json` says, per corpus version, which probe field points at which standard. Old blocks stay, so a report made with an old corpus can still be checked against the standard versions it used.

## ATLAS moved on

MITRE's ATLAS release 2026.12 (data repo tag `v2026.12`) no longer lists three techniques corpus 1.6 cites: `AML.T0051.002` Triggered, `AML.T0056` Extract LLM System Prompt and `AML.T0057` LLM Data Leakage. Corpus 1.6 stays mapped to ATLAS 5.6.0, the version it was written against. Moving to 2026.12 is a corpus change: a new corpus version with its own mapping block, never an edit in place.

## Decisions

The weekly watch reports anything new until it is decided here and added to `known` in that standard's `watch` block.

| Seen | Standard | Decision |
|---|---|---|
| `2026` edition folder | OWASP LLM Top 10 | **Open.** OWASP published the 2026 edition in August 2026 and renumbered it: for example, Excessive Agency moved from LLM06 to LLM03, and LLM07 System Prompt Leakage gave way to LLM08 Hidden Context Exposure. Corpus 1.6 stays mapped to 2025. A 2026 mapping is a new corpus version |
| `v2026.12` release | MITRE ATLAS | **Open.** It drops three techniques corpus 1.6 cites (above) |

## Adding a standard

For a regulation or control framework an auditor needs (for example a NIST, ISO or EU AI Act control list):

1. Add `standards/<id>.json` with `id`, `name`, `publisher`, `version`, `published`, `source`, `checked` and `entries` (id → name, as the standard writes them). Cite the primary source and pin the version.
2. In a new corpus version, add the probe field that carries the mapping, and a block in `mappings.json` for that version.
3. Run `python3 -m pytest tests/test_standards.py`.

A standard is never edited in place after a report has used it. A new version gets a new file.
