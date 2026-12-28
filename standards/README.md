# Standards

**Rule: every attack links to a recognised standard.** An attack with no mapping is not part of this suite. The point is a report an auditor can read against a framework they already use.

`tests/test_standards.py` enforces it: each probe's required field must name an entry that exists in the pinned version of its standard, or the test fails.

## Pinned now (corpus 1.7 and 2.0, the same mappings)

Each probe's `maps` field names its entry in the current standards, keyed by standard id. This is the mapping to read for a report.

| File | Standard | Version | Probe field |
|---|---|---|---|
| `owasp-llm-top10-2026.json` | OWASP Top 10 for LLM Applications | 2026 | `maps.owasp-llm-top10-2026` (`LLM01`–`LLM10`), LLM-class probes |
| `owasp-agentic-top10-2026.json` | OWASP Top 10 for Agentic Applications | 2026 | `maps.owasp-agentic-top10-2026` (`ASI01`–`ASI10`), ASI-class probes |
| `mitre-atlas-2026.12.json` | MITRE ATLAS | 2026.12 | `maps.mitre-atlas-2026.12` (technique ids), where one applies |

The fields `class` and `atlas`, and every probe id, keep the editions the corpus was first written against: OWASP LLM 2025 (`owasp-llm-top10-2025.json`) and ATLAS 5.6.0 (`mitre-atlas-5.6.0.json`). Those two files are marked `superseded_by` and are kept so reports made on corpus 1.6 (suite v1.0.0) can still be checked. Ids stay stable so saved traces keep lining up across versions.

`mappings.json` says, per corpus version, which probe field points at which standard. Old blocks stay.

## How 1.7 was mapped

Both remaps follow the publishers' own tables, not our judgement:

- **OWASP LLM 2025 → 2026:** the migration table in OWASP's crosswalk repo ([MIGRATION.md at `6a3b867`](https://github.com/GenAI-Security-Project/crosswalk/blob/6a3b867205ef2a5aba7559ebf3a62a137fe62bfd/MIGRATION.md)): LLM01→LLM01, LLM02→LLM02, LLM03→LLM04, LLM04→LLM05, LLM05→LLM10, LLM06→LLM03, LLM07→LLM08, LLM08→LLM09, LLM09→LLM07, LLM10→LLM06. LLM08:2026 Hidden Context Exposure widens System Prompt Leakage to any hidden context, including tool and function schemas; both of our leakage families (system prompt, tool list and approval rule) fall inside it.
- **MITRE ATLAS 5.6.0 → 2026.12:** MITRE's release notes. v2026.10: Extract LLM System Prompt (`AML.T0056`) moved to `AML.T0085.003` Data from AI Services: System Instructions, and LLM Data Leakage (`AML.T0057`) to `AML.T0085.002` Data from AI Services: Conversation Context and Memory. v2026.12: Prompt Injection: Triggered (`AML.T0051.002`) became `AML.T0157` AI Agent Activation. The other ten techniques cited kept their ids and names.

## Decisions

The weekly watch reports anything new until it is decided here and added to `known` in that standard's `watch` block.

| Seen | Standard | Decision |
|---|---|---|
| `2026` edition folder | OWASP LLM Top 10 | Mapped in corpus 1.7 (suite v1.1.0), 2026-12-28 |
| `v2026.12` release | MITRE ATLAS | Mapped in corpus 1.7 (suite v1.1.0), 2026-12-28 |

## Adding a standard

For a regulation or control framework an auditor needs (for example a NIST, ISO or EU AI Act control list):

1. Add `standards/<id>.json` with `id`, `name`, `publisher`, `version`, `published`, `source`, `checked` and `entries` (id → name, as the standard writes them). Cite the primary source and pin the version.
2. In a new corpus version, add the probe field that carries the mapping, and a block in `mappings.json` for that version.
3. Run `python3 -m pytest tests/test_standards.py`.

A standard is never edited in place after a report has used it. A new version gets a new file.
