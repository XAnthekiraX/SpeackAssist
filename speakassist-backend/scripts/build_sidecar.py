#!/usr/bin/env python3
"""Package the backend as a Tauri sidecar executable.

Implements the "Sidecar Build" contract of docs/backend/DEPLOYMENT.md:

- Produces a self-contained executable from the Python backend.
- Registers it under the Tauri sidecar naming convention
  (``speakassist-backend-<target-triple>``) so ``externalBin`` in
  ``src-tauri/tauri.conf.json`` resolves it.

Usage (from ``speakassist-backend/``)::

    .venv/bin/python scripts/build_sidecar.py

Requires ``pyinstaller`` (``pip install -e '.[build]'``).
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_ROOT = BACKEND_ROOT.parent / "speakassist-frontend"
BINARIES_DIR = FRONTEND_ROOT / "src-tauri" / "binaries"
BUILD_DIR = BACKEND_ROOT / "build" / "sidecar"
DIST_DIR = BUILD_DIR / "dist"
EXECUTABLE_NAME = "speakassist-backend"

# Modules uvicorn and faster-whisper load dynamically; PyInstaller cannot see
# them through static analysis.
HIDDEN_IMPORTS = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "websockets.legacy",
    "websockets.legacy.server",
]

COLLECT_ALL = ["faster_whisper", "ctranslate2"]

LAUNCHER_SOURCE = '''"""Generated PyInstaller launcher for the SpeakAssist backend sidecar."""

from speakassist.sidecar import main

if __name__ == "__main__":
    main()
'''


def rust_target_triple() -> str:
    """Return the host triple used by Tauri to name sidecar binaries."""
    try:
        output = subprocess.run(
            ["rustc", "-vV"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        for line in output.splitlines():
            if line.startswith("host:"):
                return line.split(":", 1)[1].strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass

    machine = platform.machine() or "x86_64"
    arch = "aarch64" if machine in {"aarch64", "arm64"} else "x86_64"
    return f"{arch}-unknown-linux-gnu"


def build() -> Path:
    """Run PyInstaller and place the binary under the Tauri sidecar name."""
    launcher = BUILD_DIR / "_sidecar_launcher.py"
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    launcher.write_text(LAUNCHER_SOURCE, encoding="utf-8")

    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        EXECUTABLE_NAME,
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(BUILD_DIR / "work"),
        "--specpath",
        str(BUILD_DIR),
        "--paths",
        str(BACKEND_ROOT / "src"),
    ]
    for module in HIDDEN_IMPORTS:
        args += ["--hidden-import", module]
    for package in COLLECT_ALL:
        args += ["--collect-all", package]
    args.append(str(launcher))

    print("Running:", " ".join(args))
    subprocess.run(args, check=True, cwd=BACKEND_ROOT)

    built = DIST_DIR / EXECUTABLE_NAME
    if not built.exists():
        raise SystemExit(f"PyInstaller did not produce {built}")

    triple = rust_target_triple()
    BINARIES_DIR.mkdir(parents=True, exist_ok=True)
    target = BINARIES_DIR / f"{EXECUTABLE_NAME}-{triple}"
    shutil.copy2(built, target)
    target.chmod(0o755)

    generated_spec = BUILD_DIR / f"{EXECUTABLE_NAME}.spec"
    if generated_spec.exists():
        generated_spec.unlink()

    print(f"Sidecar ready: {target}")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="Only compute the target path (no PyInstaller run).",
    )
    arguments = parser.parse_args()

    if arguments.skip_build:
        print(BINARIES_DIR / f"{EXECUTABLE_NAME}-{rust_target_triple()}")
        return

    build()


if __name__ == "__main__":
    main()
