"""Uji README dari lingkungan bersih.

Menyalin proyek ke folder sementara **tanpa** ``.venv``, ``mysql-data``,
``node_modules``, ``dist``, cache, dan ``.env``; lalu:

1. membuat virtual environment baru,
2. memasang ``requirements.txt`` dari nol,
3. menjalankan seluruh tes pytest,
4. menjalankan ``npm ci`` dan ``npm run build`` di front-end.

Hasil ditulis ke ``artifacts/metrics/phase7_clean_env.json``. Folder sementara
dihapus setelah uji selesai agar tidak menumpuk.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METRICS_DIR = ROOT / "artifacts" / "metrics"
IGNORE = shutil.ignore_patterns(
    ".venv",
    "mysql-data",
    "node_modules",
    "dist",
    ".pytest_cache",
    "__pycache__",
    ".git",
    ".env",
    "*.pyc",
    ".opencode",
    ".mypy_cache",
    ".ruff_cache",
)


ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*m")


def clean_lines(text: str) -> list[str]:
    """Buang kode warna ANSI dan karakter yang tidak dapat dicetak konsol."""
    lines = []
    for raw in text.strip().splitlines():
        line = ANSI_PATTERN.sub("", raw).rstrip()
        lines.append(line)
    return lines


def run(
    command: list[str],
    cwd: Path,
    *,
    timeout: int = 1200,
    env: dict[str, str] | None = None,
) -> dict:
    started = time.time()
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        output = (completed.stdout or "") + (completed.stderr or "")
        return {
            "command": " ".join(command),
            "returncode": completed.returncode,
            "seconds": round(time.time() - started, 2),
            "output_tail": clean_lines(output)[-30:],
        }
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "") + (exc.stderr or "")
        if isinstance(output, bytes):
            output = output.decode("utf-8", "replace")
        return {
            "command": " ".join(command),
            "returncode": None,
            "seconds": round(time.time() - started, 2),
            "error": f"timeout setelah {timeout} detik",
            "output_tail": clean_lines(output)[-30:],
        }
    except FileNotFoundError as exc:
        return {
            "command": " ".join(command),
            "returncode": None,
            "seconds": round(time.time() - started, 2),
            "error": f"perintah tidak ditemukan: {exc}",
            "output_tail": [],
        }


def find_python_launcher() -> list[str]:
    """Cari Python 3.11 sistem untuk venv baru, bukan venv proyek."""
    py = shutil.which("py")
    if py:
        probe = subprocess.run(
            [py, "-3.11", "--version"], capture_output=True, text=True
        )
        if probe.returncode == 0:
            return [py, "-3.11"]
    return [sys.executable]


def main() -> int:
    # Konsol Windows dapat memakai cp1252; paksa UTF-8 agar simbol Vite aman.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - platform lama tanpa reconfigure
            pass

    results: dict = {"status": "running", "steps": []}
    temp_dir = Path(tempfile.mkdtemp(prefix="sentimen-clean-"))
    project = temp_dir / "sentimen-access-kai"
    start_all = time.time()

    try:
        shutil.copytree(ROOT, project, ignore=IGNORE)

        python_launcher = find_python_launcher()
        venv_dir = project / ".venv-clean"
        venv_python = venv_dir / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")

        steps = [
            (
                "buat virtual environment",
                run(python_launcher + ["-m", "venv", str(venv_dir)], project),
            ),
            (
                "pasang dependensi Python",
                run(
                    [str(venv_python), "-m", "pip", "install", "--upgrade", "pip"],
                    project,
                    timeout=600,
                ),
            ),
            (
                "pasang requirements.txt",
                run(
                    [str(venv_python), "-m", "pip", "install", "-r", "requirements.txt"],
                    project,
                    timeout=2400,
                ),
            ),
            (
                "jalankan seluruh tes pytest",
                run([str(venv_python), "-m", "pytest", "-q"], project, timeout=900),
            ),
        ]
        results["steps"].extend(
            {"name": name, "status": "pass" if step.get("returncode") == 0 else "fail", **step}
            for name, step in steps
        )

        # Hanya lanjut ke front-end bila Python tidak gagal total.
        npm = shutil.which("npm")
        if not npm:
            results["steps"].append(
                {"name": "npm tersedia", "status": "fail", "error": "npm tidak ditemukan"}
            )
        else:
            frontend = project / "frontend"
            results["steps"].append(
                {
                    "name": "npm ci",
                    "status": "pending",
                    **run([npm, "ci"], frontend, timeout=1200),
                }
            )
            results["steps"][-1]["status"] = (
                "pass" if results["steps"][-1].get("returncode") == 0 else "fail"
            )
            results["steps"].append(
                {
                    "name": "npm run build",
                    "status": "pending",
                    **run([npm, "run", "build"], frontend, timeout=600),
                }
            )
            results["steps"][-1]["status"] = (
                "pass" if results["steps"][-1].get("returncode") == 0 else "fail"
            )

        failed = [step["name"] for step in results["steps"] if step["status"] != "pass"]
        results["status"] = "passed" if not failed else "failed"
        results["failed_steps"] = failed
        results["total_seconds"] = round(time.time() - start_all, 2)
        results["temp_dir"] = str(temp_dir)
        results["note"] = (
            "Folder sementara dihapus setelah uji; hanya ringkasan ini yang disimpan."
        )
    finally:
        METRICS_DIR.mkdir(parents=True, exist_ok=True)
        (METRICS_DIR / "phase7_clean_env.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        shutil.rmtree(temp_dir, ignore_errors=True)

    for step in results["steps"]:
        print(f"[{step['status'].upper()}] {step['name']}: {step.get('seconds', '?')} detik")
        for line in step.get("output_tail", [])[-3:]:
            print(f"    {line}")
    if results.get("failed_steps"):
        print(f"GAGAL: {results['failed_steps']}")
    print(f"RINGKASAN: {results['status']} ({results.get('total_seconds')} detik)")
    return 0 if results["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
