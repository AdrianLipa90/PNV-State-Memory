#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import time

SCHEMA = "QCRUZER-LIVE-SURFACE/0.1"
DEFAULT_LIVE_ROOT = Path("/dev/shm/ciel_noema/qcruzer")


def is_mountpoint(path: Path) -> bool:
    try:
        return path.is_mount()
    except OSError:
        return False


def main() -> int:
    p = argparse.ArgumentParser(description="Prepare the canonical QCRUZER live surface under /dev/shm.")
    p.add_argument("--live-root", default=str(DEFAULT_LIVE_ROOT))
    p.add_argument("--source", default=os.environ.get("QCRUZER_DEVICE_ROOT"), help="Optional host-visible Cruzer root to bind-mount into /dev/shm.")
    p.add_argument("--no-bind", action="store_true", help="Create only the /dev/shm surface; do not attempt a bind mount.")
    args = p.parse_args()

    live = Path(args.live_root)
    live.parent.mkdir(parents=True, exist_ok=True)
    live.mkdir(parents=True, exist_ok=True)

    source = Path(args.source).resolve() if args.source else None
    bind_active = False

    if source is not None and not args.no_bind:
        if not source.exists() or not source.is_dir():
            raise SystemExit(f"QCRUZER source does not exist or is not a directory: {source}")
        if not is_mountpoint(live):
            result = subprocess.run(["mount", "--bind", str(source), str(live)], text=True, capture_output=True)
            if result.returncode != 0:
                raise SystemExit("bind mount failed: " + (result.stderr.strip() or result.stdout.strip() or str(result.returncode)))
        bind_active = is_mountpoint(live)

    marker = {
        "schema": SCHEMA,
        "live_root": str(live),
        "source_bound": None if source is None else str(source),
        "bind_active": bind_active,
        "created_unix_ns": time.time_ns(),
        "runtime_rule": "ALL_QCRUZER_IO_THROUGH_DEV_SHM",
    }
    marker_path = live / ".qcruzer_surface.json"
    tmp = live / ".qcruzer_surface.json.tmp"
    tmp.write_text(json.dumps(marker, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, marker_path)
    print(json.dumps(marker, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
