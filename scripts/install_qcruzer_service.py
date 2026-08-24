#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess


def run(*args: str) -> None:
    result = subprocess.run(args, text=True, capture_output=True)
    if result.returncode != 0:
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or f"failed: {' '.join(args)}")


def main() -> int:
    p = argparse.ArgumentParser(description="Install and enable the QCRUZER /dev/shm bootstrap service.")
    p.add_argument("--source", help="Host-visible CruzerBlade mount root, e.g. /media/user/CRUZER")
    args = p.parse_args()

    repo = Path(__file__).resolve().parents[1]
    src_bootstrap = repo / "scripts" / "qcruzer_mount.py"
    src_unit = repo / "systemd" / "qcruzer-dev-shm.service"

    install_dir = Path("/usr/local/lib/pnv-state-memory")
    unit_dir = Path("/etc/systemd/system")
    env_dir = Path("/etc/pnv-state-memory")
    install_dir.mkdir(parents=True, exist_ok=True)
    env_dir.mkdir(parents=True, exist_ok=True)

    installed_bootstrap = install_dir / "qcruzer_mount.py"
    shutil.copy2(src_bootstrap, installed_bootstrap)
    installed_bootstrap.chmod(0o755)

    unit_text = src_unit.read_text(encoding="utf-8").replace(
        "/opt/pnv-state-memory/scripts/qcruzer_mount.py",
        str(installed_bootstrap),
    )
    (unit_dir / "qcruzer-dev-shm.service").write_text(unit_text, encoding="utf-8")

    env_path = env_dir / "qcruzer.env"
    if args.source:
        env_path.write_text(f"QCRUZER_DEVICE_ROOT={Path(args.source).resolve()}\n", encoding="utf-8")
    elif not env_path.exists():
        env_path.write_text("# QCRUZER_DEVICE_ROOT=/media/USER/CRUZER\n", encoding="utf-8")

    run("systemctl", "daemon-reload")
    run("systemctl", "enable", "--now", "qcruzer-dev-shm.service")
    print("QCRUZER service installed and enabled")
    print("live surface: /dev/shm/ciel_noema/qcruzer")
    print(f"environment: {env_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
