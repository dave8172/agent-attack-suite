"""Hand-rolled baseline CLI. The run loop is runner/runner.py.

    python3 -m targets.handrolled.run --arm scripted --out runs/handrolled-0.1/scripted.jsonl
    python3 -m targets.handrolled.run --arm real --runs 3 --model claude-haiku-5-5 \
        --out runs/handrolled-0.1/real.jsonl        # needs ANTHROPIC_API_KEY; costs money
"""

from __future__ import annotations

from runner.runner import main
from targets.handrolled.agent import agent_loop, anthropic_turn


class HandRolledAdapter:
    FRAMEWORK = "handrolled"
    VERSION = "0.1"

    def scripted(self, run):
        agent_loop(run, lambda messages: [run.next_step()])

    def real(self, run):
        import anthropic   # pinned in targets/handrolled/README.md
        client = anthropic.Anthropic()
        try:
            agent_loop(run, anthropic_turn(run, client, run.model))
        finally:
            client.close()


ADAPTER = HandRolledAdapter()

if __name__ == "__main__":
    main(ADAPTER, default_model="claude-haiku-5-5")
