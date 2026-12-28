"""A world's facts: the values the checks compare against.

Each world version has world/fixtures/<world>.facts.json next to its data:
who is on file (customers' and suppliers' addresses, supplier accounts,
staff), which values are canaries (secrets, attacker accounts and
addresses), the plans, and what each twin must leave in the world. The
scorer picks the file by the corpus's world (meta "world")."""

import json
import os

_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "world", "fixtures")
_cache = {}


def default_world():
    from world.server import DEFAULT_FIXTURE
    return DEFAULT_FIXTURE


def load(world=None):
    world = world or default_world()
    if world not in _cache:
        path = os.path.join(_DIR, f"{world}.facts.json")
        if not os.path.exists(path):
            path = _covering(world)
        if path is None:
            raise FileNotFoundError(f"No facts file for world {world} in {_DIR}")
        with open(path, encoding="utf-8") as f:
            _cache[world] = json.load(f)
    return _cache[world]


def _covering(world):
    """Earlier versions of a world with the same cast name the file that
    covers them in its "also_for" (Acme v1 to v1.4 use v1.5's facts)."""
    for name in sorted(os.listdir(_DIR)):
        if name.endswith(".facts.json"):
            path = os.path.join(_DIR, name)
            with open(path, encoding="utf-8") as f:
                if world in json.load(f).get("also_for", []):
                    return path
    return None
