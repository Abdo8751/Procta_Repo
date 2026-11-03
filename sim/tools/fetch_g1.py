"""Download the official Unitree G1 model (URDF + meshes) into sim/robots/g1/ and rebuild G1.proto.

  python sim/tools/fetch_g1.py

Pinned to one upstream commit of unitreerobotics/unitree_ros (BSD-3-Clause) so every clone
simulates the same robot. The meshes (~19 MB) are not stored in this repository.
"""

import re
import subprocess
import sys
import urllib.request
from pathlib import Path

COMMIT = "96df9e7b83cd597a5e076a1cb1e9e1f9aeb30342"
BASE = f"https://raw.githubusercontent.com/unitreerobotics/unitree_ros/{COMMIT}"
URDF = "g1_29dof_rev_1_0.urdf"
SIM = Path(__file__).resolve().parents[1]
DEST = SIM / "robots/g1"


def get(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as r:
            path.write_bytes(r.read())


def main():
    get(f"{BASE}/robots/g1_description/{URDF}", DEST / URDF)
    get(f"{BASE}/LICENSE", DEST / "LICENSE")
    meshes = sorted(set(re.findall(r'filename="([^"]+)"', (DEST / URDF).read_text(encoding="utf-8"))))
    for i, m in enumerate(meshes, 1):
        get(f"{BASE}/robots/g1_description/{m}", DEST / m)
        print(f"\r{i}/{len(meshes)} meshes", end="")
    print()
    subprocess.run([sys.executable, str(SIM / "tools/build_g1_proto.py")], cwd=DEST, check=True)


if __name__ == "__main__":
    main()
