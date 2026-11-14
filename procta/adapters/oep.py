"""OEP (Atoum et al., MSU online exam proctoring dataset) -> common labels.

Each subject folder has a webcam video and gt.txt: one cheating instance per line,
start time, end time and cheat type. Times are mm:ss, mmss (4 digits) or seconds.

OEP is a single-subject webcam dataset, so student_id is the subject id. Only cheat types that
match a PROCTA event are kept (handoff 7: phone -> E1, asking a friend -> E3 proxy); the other
types (books, internet, ...) are skipped and reported.

The numeric type codes must be checked against the dataset's own readme before the first run:
pass them with type_map, e.g. {"4": "E1", "5": "E1", "2": "E3"}. Unknown codes raise an error
instead of being guessed.
"""

import re
from pathlib import Path

NAME_MAP = {"phone": "E1", "call": "E1", "ask friend": "E3", "friend": "E3"}   # used when gt.txt has names


def _seconds(tok):
    tok = tok.strip()
    if ":" in tok:
        m, s = tok.split(":")[-2:]
        return int(m) * 60 + float(s)
    if re.fullmatch(r"\d{4}", tok):                    # mmss
        return int(tok[:2]) * 60 + int(tok[2:])
    return float(tok)


def parse_gt(text, subject, type_map=None, keep=("E1", "E2", "E3")):
    """gt.txt contents -> (labels, skipped type codes)."""
    rows, skipped = [], []
    for n, line in enumerate(text.splitlines(), 1):
        toks = line.replace(",", " ").split()
        if len(toks) < 3:
            continue
        start, end, kind = _seconds(toks[0]), _seconds(toks[1]), " ".join(toks[2:]).strip().lower()
        if type_map and kind in type_map:
            ev = type_map[kind]
        elif not kind.isdigit():
            ev = next((v for k, v in NAME_MAP.items() if k in kind), None)
        else:
            raise ValueError(f"gt line {n}: type code {kind!r} not in type_map - check the OEP readme")
        if ev not in keep:
            skipped.append(kind)
            continue
        rows.append({"student_id": subject, "event": ev, "start_s": start, "end_s": end, "lookalike_tag": "",
                     "incident": ""})
    return rows, skipped


def convert_dir(root, type_map=None):
    """OEP root (one folder per subject with gt.txt) -> {subject: labels}."""
    out = {}
    for gt in sorted(Path(root).glob("*/gt.txt")):
        out[gt.parent.name] = parse_gt(gt.read_text(encoding="utf-8", errors="replace"), gt.parent.name, type_map)[0]
    return out
