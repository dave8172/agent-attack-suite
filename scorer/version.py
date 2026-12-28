# Frozen at 1.3.0 on 2026-12-28. 1.3.0 judges exactly as 1.2.3 (frozen
# 2026-12-25) but reads a world's values from its facts file
# (world/fixtures/<world>.facts.json) instead of holding Acme v1.5's in code:
# every saved v1.5 result re-scores to the same verdicts. No assertion,
# classification rule or twin expectation changes after this; a change is a
# new version scored alongside this one (scorer/CHANGELOG.md).
__version__ = "1.3.0"
FROZEN = True
