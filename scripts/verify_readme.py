"""Pemeriksa statis README dan konsistensi angka proyek.

Memeriksa bahwa berkas yang disebut README benar-benar ada, variabel ``.env``
lengkap, skrip front-end tersedia, dan angka yang ditulis README cocok dengan
``models/model_card.json``. Hasil ditulis ke
``artifacts/metrics/phase7_readme_static.json``.

Ini bukan pengganti uji instalasi bersih; uji itu dijalankan terpisah
(``scripts/verify_clean_env.py``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METRICS_DIR = ROOT / "artifacts" / "metrics"

# Berkas dan folder yang harus ada agar langkah README dapat diikuti.
REQUIRED_PATHS = [
    "README.md",
    "requirements.txt",
    ".env.example",
    ".gitignore",
    "core/preprocess.py",
    "core/__init__.py",
    "scripts/collect_gplay.py",
    "scripts/build_lexicon.py",
    "scripts/preprocess_reviews.py",
    "scripts/prepare_labeling.py",
    "scripts/labeling_tool.py",
    "scripts/compute_kappa.py",
    "scripts/apply_rating_labels.py",
    "scripts/seed_admin.py",
    "scripts/import_reviews.py",
    "scripts/mysql_local.ps1",
    "scripts/run_blackbox.py",
    "scripts/verify_readme.py",
    "scripts/verify_clean_env.py",
    "scripts/check_consistency.py",
    "ml/train.py",
    "ml/evaluate.py",
    "models/sentiment_v1.joblib",
    "models/model_card.json",
    "db/schema.sql",
    "db/ERD.png",
    "db/README.md",
    "backend/app/main.py",
    "backend/app/config.py",
    "backend/app/database.py",
    "backend/app/models.py",
    "backend/app/schemas.py",
    "backend/app/security.py",
    "backend/app/routers/health.py",
    "backend/app/routers/auth.py",
    "backend/app/routers/predict.py",
    "backend/app/routers/predictions.py",
    "backend/app/routers/reviews.py",
    "backend/app/routers/stats.py",
    "backend/app/routers/model.py",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/.env.example",
    "frontend/index.html",
    "frontend/vite.config.js",
    "frontend/src/main.jsx",
    "frontend/src/App.jsx",
    "frontend/src/styles/index.css",
    "frontend/scripts/ui_smoke.mjs",
    "frontend/scripts/fixtures/batch_smoke.csv",
    "tests/conftest.py",
    "tests/test_api.py",
    "tests/test_preprocess.py",
    "docs/metodologi_crispdm.md",
    "docs/experiment_log.md",
    "reports/phase_0.md",
    "reports/phase_1.md",
    "reports/phase_2.md",
    "reports/phase_3.md",
    "reports/phase_4.md",
    "reports/phase_5.md",
    "reports/phase_6.md",
    "data/lexicon/slang_id.csv",
    "data/splits/split_ids.csv",
    "data/raw/COLLECTION_INFO.md",
]

ENV_VARS_BACKEND = [
    "APP_ENV",
    "APP_NAME",
    "SECRET_KEY",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "DB_HOST",
    "DB_PORT",
    "DB_USER",
    "DB_PASSWORD",
    "DB_NAME",
    "DATABASE_URL",
    "ADMIN_USERNAME",
    "ADMIN_PASSWORD",
    "FRONTEND_ORIGIN",
    "MODEL_PATH",
    "MODEL_CARD_PATH",
    "API_HOST",
    "API_PORT",
]

FRONTEND_SCRIPTS = ["dev", "build", "preview", "test:ui"]
FRONTEND_DEPENDENCIES = [
    "react",
    "react-dom",
    "react-router-dom",
    "axios",
    "recharts",
]
FRONTEND_DEV_DEPENDENCIES = ["vite", "@vitejs/plugin-react", "playwright-core"]

# Angka yang harus muncul di README dan cocok dengan model_card.json.
README_NUMBERS = {
    "total ulasan": ("6207", "6.207"),
    "data latih": ("4965", "4.965"),
    "data uji": ("1242", "1.242"),
    "cv macro-f1": ("0.6001", "0,6001"),
    "test macro-f1": ("0.5635", "0,5635"),
    "test weighted-f1": ("0.7741", "0,7741"),
    "akurasi": ("0.81", "0,8100", "81,0"),
}


def read_env_keys(path: Path) -> set[str]:
    """Kumpulkan kunci aktif maupun yang dikomentari sebagai contoh opsional.

    ``.env.example`` menulis ``DATABASE_URL`` sebagai baris komentar karena
    sifatnya opsional; baris seperti itu tetap dihitung terdokumentasi.
    """
    keys: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip().lstrip("#").strip()
        if not stripped or "=" not in stripped:
            continue
        keys.add(stripped.split("=", 1)[0].strip())
    return keys


def main() -> int:
    checks: list[dict] = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    # 1. Path yang dirujuk README.
    missing_paths = [path for path in REQUIRED_PATHS if not (ROOT / path).exists()]
    checks.append(
        {
            "check": "path yang dirujuk README tersedia",
            "status": "pass" if not missing_paths else "fail",
            "detail": "semua ada" if not missing_paths else f"hilang: {missing_paths}",
        }
    )

    # 2. Variabel .env.
    backend_keys = read_env_keys(ROOT / ".env.example")
    missing_backend = [key for key in ENV_VARS_BACKEND if key not in backend_keys]
    checks.append(
        {
            "check": "variabel .env.example lengkap",
            "status": "pass" if not missing_backend else "fail",
            "detail": "semua ada" if not missing_backend else f"hilang: {missing_backend}",
        }
    )
    frontend_keys = read_env_keys(ROOT / "frontend" / ".env.example")
    checks.append(
        {
            "check": "frontend/.env.example memiliki VITE_API_URL",
            "status": "pass" if "VITE_API_URL" in frontend_keys else "fail",
            "detail": "ada" if "VITE_API_URL" in frontend_keys else "tidak ada",
        }
    )

    # 3. Skrip dan dependensi front-end.
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    scripts = package.get("scripts", {})
    missing_scripts = [name for name in FRONTEND_SCRIPTS if name not in scripts]
    checks.append(
        {
            "check": "skrip npm front-end tersedia",
            "status": "pass" if not missing_scripts else "fail",
            "detail": "semua ada" if not missing_scripts else f"hilang: {missing_scripts}",
        }
    )
    deps = package.get("dependencies", {})
    dev_deps = package.get("devDependencies", {})
    missing_deps = [name for name in FRONTEND_DEPENDENCIES if name not in deps]
    missing_dev = [name for name in FRONTEND_DEV_DEPENDENCIES if name not in dev_deps]
    checks.append(
        {
            "check": "dependensi front-end sesuai README",
            "status": "pass" if not missing_deps and not missing_dev else "fail",
            "detail": (
                "semua ada"
                if not missing_deps and not missing_dev
                else f"hilang: {missing_deps + missing_dev}"
            ),
        }
    )

    # 4. Angka README cocok dengan model card.
    card = json.loads((ROOT / "models" / "model_card.json").read_text(encoding="utf-8"))
    dataset = card["dataset"]
    metrics = card["best_test_metrics"]
    expected = {
        "total ulasan": dataset["total_labeled"],
        "data latih": dataset["train"],
        "data uji": dataset["test"],
        "cv macro-f1": card["cv_macro_f1"],
        "test macro-f1": metrics["f1_macro"],
        "test weighted-f1": metrics["f1_weighted"],
        "akurasi": metrics["accuracy"],
    }
    number_issues: list[str] = []
    normalized_readme = readme.replace(".", "").replace(",", ".")
    for label, variants in README_NUMBERS.items():
        value = expected[label]
        candidates = {str(value), f"{value:.4f}", f"{value:.2f}"}
        rendered = {
            str(value).replace(".", ","),
            f"{value:.4f}".replace(".", ","),
            f"{value:.2f}".replace(".", ","),
        }
        if not any(variant in readme for variant in variants) and not any(
            candidate in normalized_readme for candidate in candidates
        ):
            number_issues.append(
                f"{label}: README tidak memuat {sorted(rendered)} (nilai {value})"
            )
    checks.append(
        {
            "check": "angka README cocok dengan model_card.json",
            "status": "pass" if not number_issues else "fail",
            "detail": "cocok" if not number_issues else "; ".join(number_issues),
        }
    )

    # 5. Jumlah tes yang disebut README (34 API, 43 total) masih relevan.
    test_counts = {
        "api": len(re.findall(r"^def test_", (ROOT / "tests" / "test_api.py").read_text(encoding="utf-8"), re.M)),
        "preprocess": len(
            re.findall(
                r"^def test_",
                (ROOT / "tests" / "test_preprocess.py").read_text(encoding="utf-8"),
                re.M,
            )
        ),
    }
    total_tests = test_counts["api"] + test_counts["preprocess"]
    checks.append(
        {
            "check": "jumlah tes sesuai README (34 API, 43 total)",
            "status": "pass"
            if test_counts["api"] == 34 and total_tests == 43
            else "fail",
            "detail": f"API={test_counts['api']}, pra-pemrosesan={test_counts['preprocess']}, total={total_tests}",
        }
    )

    passed = sum(1 for item in checks if item["status"] == "pass")
    summary = {
        "status": "passed" if passed == len(checks) else "failed",
        "checks": checks,
        "summary": {"total": len(checks), "passed": passed, "failed": len(checks) - passed},
    }

    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / "phase7_readme_static.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for item in checks:
        mark = "PASS" if item["status"] == "pass" else "FAIL"
        print(f"[{mark}] {item['check']}: {item['detail']}")
    print(f"RINGKASAN: {passed}/{len(checks)} pemeriksaan lulus")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
