"""Scenario editor: every menu action is a valid scenario kind and produces a valid scenario file."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT))

import editor as E  # noqa: E402
import scenario_files as F  # noqa: E402


def test_every_action_makes_a_valid_scenario(tmp_path):
    events, t = [], 2.0
    for i, (label, (kind, extra)) in enumerate(E.ACTIONS.items()):
        assert kind in F.KINDS, label
        seat = f"R{2 + i % 3}S{2 + i // 3}"                 # inner seats: neighbours on both sides
        events.append({"kind": kind, "seat": seat, "start": t, "duration": 1.5 if kind == "glance" else 6, **extra})
        t += 8
    p = tmp_path / "all.json"
    p.write_text(json.dumps({"name": "all", "duration": t + 10, "events": events}))
    scn = F.load(p)
    assert len(scn.events) == len(E.ACTIONS)
    assert {E.label_of(e) for e in events} == {k.split("  (")[0] for k in E.ACTIONS}
