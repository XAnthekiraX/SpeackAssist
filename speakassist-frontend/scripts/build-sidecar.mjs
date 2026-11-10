#!/usr/bin/env node
// Ensures the backend sidecar binary exists and is up to date before Tauri
// builds or dev-runs the app (docs/backend/DEPLOYMENT.md, "Sidecar Build").
//
// The binary is generated from the Python backend and placed under
// src-tauri/binaries/ with the Rust target triple suffix that `externalBin`
// expects. It is not versioned, so this script builds it on demand.
//
// Usage: node scripts/build-sidecar.mjs [--force]

import { execFileSync } from "node:child_process";
import { existsSync, readdirSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(here, "..");
const repoRoot = resolve(frontendRoot, "..");
const backendRoot = join(repoRoot, "speakassist-backend");
const binariesDir = join(frontendRoot, "src-tauri", "binaries");
const BINARY_NAME = "speakassist-backend";

const force = process.argv.includes("--force");

function targetTriple() {
  try {
    const output = execFileSync("rustc", ["-vV"], { encoding: "utf8" });
    const host = output.split("\n").find((line) => line.startsWith("host:"));
    if (host) return host.split(":")[1].trim();
  } catch {
    // rustc not on PATH: fall back to the common Linux triples.
  }
  const arch = process.arch === "arm64" ? "aarch64" : "x86_64";
  return `${arch}-unknown-linux-gnu`;
}

const target = join(binariesDir, `${BINARY_NAME}-${targetTriple()}`);

function newestMtime(directory) {
  let newest = 0;
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    if (entry.name === "__pycache__" || entry.name.endsWith(".egg-info")) continue;
    const full = join(directory, entry.name);
    if (entry.isDirectory()) {
      newest = Math.max(newest, newestMtime(full));
    } else if (entry.isFile()) {
      newest = Math.max(newest, statSync(full).mtimeMs);
    }
  }
  return newest;
}

function backendMtime() {
  const sources = newestMtime(join(backendRoot, "src"));
  const pyproject = statSync(join(backendRoot, "pyproject.toml")).mtimeMs;
  return Math.max(sources, pyproject);
}

function pythonBinary() {
  const venv = join(backendRoot, ".venv", "bin", "python");
  return existsSync(venv) ? venv : "python3";
}

if (!force && existsSync(target) && statSync(target).mtimeMs >= backendMtime()) {
  console.log(`[sidecar] up to date: ${target}`);
  process.exit(0);
}

const python = pythonBinary();
console.log(`[sidecar] building with ${python} -> ${target}`);
try {
  execFileSync(python, [join(backendRoot, "scripts", "build_sidecar.py")], {
    cwd: backendRoot,
    stdio: "inherit",
  });
} catch {
  console.error(
    "[sidecar] build failed. Install the build dependencies once with:\n" +
      "  cd speakassist-backend && uv pip install --python .venv/bin/python '.[build]'",
  );
  process.exit(1);
}
