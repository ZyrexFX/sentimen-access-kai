"""Pemeriksaan konsistensi angka dan keadaan basis data Fase 7.

Membandingkan ``models/model_card.json``, artefak metrik, isi dokumen, dan
basis data MySQL nyata. Hasil ditulis ke
``artifacts/metrics/phase7_consistency.json``. Tidak mengubah data apa pun.

Jalankan dari akar proyek:

    .\\.venv\\Scripts\\python.exe scripts\\check_consistency.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.database import SessionLocal
from backend.app.models import Label, ModelRegistry, Prediction, Review, ReviewSplit, User

METRICS_DIR = ROOT / "artifacts" / "metrics"


def load_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def main() -> int:
    checks: list[dict] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append(
            {
                "check": name,
                "status": "pass" if passed else "fail",
                "detail": detail,
            }
        )

    card = load_json("models/model_card.json")
    linear = load_json("artifacts/metrics/linear_svc.json")
    comparison = load_json("artifacts/metrics/model_comparison.json")
    final_eval = load_json("artifacts/metrics/final_evaluation_done.json")

    best = card["best_test_metrics"]
    dataset = card["dataset"]

    # --- Model card dan artefak ------------------------------------------------
    record(
        "model terpilih linear_svc v1",
        card["name"] == "linear_svc" and card["version"] == "v1",
        f"{card['name']} {card['version']}",
    )
    record(
        "CV macro-F1 0,6001",
        abs(card["cv_macro_f1"] - 0.6001) < 1e-9,
        f"{card['cv_macro_f1']}",
    )
    record(
        "dataset 6.207 = 4.965 latih + 1.242 uji",
        dataset["total_labeled"] == 6207
        and dataset["train"] == 4965
        and dataset["test"] == 1242,
        f"{dataset['total_labeled']} / {dataset['train']} / {dataset['test']}",
    )
    record(
        "distribusi label 3.281 / 2.403 / 523",
        dataset["distribution_all"]
        == {"negatif": 3281, "positif": 2403, "netral": 523},
        str(dataset["distribution_all"]),
    )
    record(
        "metrik uji LinearSVC sesuai artefak",
        abs(best["f1_macro"] - linear["f1_macro"]) < 1e-9
        and abs(best["accuracy"] - linear["accuracy"]) < 1e-9
        and abs(best["f1_weighted"] - linear["f1_weighted"]) < 1e-9,
        f"akurasi={best['accuracy']}, macro-F1={best['f1_macro']}, weighted-F1={best['f1_weighted']}",
    )
    record(
        "jumlah support per kelas = 1.242",
        sum(item["support"] for item in best["per_class"].values()) == 1242,
        str({key: item["support"] for key, item in best["per_class"].items()}),
    )
    record(
        "jumlah confusion matrix = 1.242",
        sum(sum(row) for row in best["confusion_matrix"]) == 1242,
        str(best["confusion_matrix"]),
    )
    record(
        "tiga model dibandingkan, LinearSVC terbaik menurut CV",
        comparison["best_model_by_cv"] == "linear_svc"
        and len(comparison["models"]) == 3,
        f"best={comparison['best_model_by_cv']}, model={len(comparison['models'])}",
    )
    record(
        "evaluasi data uji terkunci satu kali",
        final_eval["best_model"] == "linear_svc" and final_eval["test_size"] == 1242,
        f"evaluated_at={final_eval['evaluated_at']}",
    )

    # --- Basis data nyata ------------------------------------------------------
    db = SessionLocal()
    try:
        total_reviews = db.scalar(select(func.count()).select_from(Review)) or 0
        label_rows = db.execute(
            select(func.coalesce(Review.label_manual, Review.label_pred), func.count())
            .group_by(func.coalesce(Review.label_manual, Review.label_pred))
        ).all()
        labels = {
            (value.value if isinstance(value, Label) else str(value)): int(count)
            for value, count in label_rows
        }
        split_rows = db.execute(
            select(Review.split, func.count()).group_by(Review.split)
        ).all()
        splits = {
            (value.value if isinstance(value, ReviewSplit) else str(value)): int(count)
            for value, count in split_rows
        }
        users = db.scalar(select(func.count()).select_from(User)) or 0
        admins = (
            db.scalar(select(func.count()).select_from(User).where(User.role == "admin"))
            or 0
        )
        active_models = db.scalars(
            select(ModelRegistry).where(ModelRegistry.is_active.is_(True))
        ).all()
        predictions = db.scalar(select(func.count()).select_from(Prediction)) or 0
    finally:
        db.close()

    record(
        "basis data berisi 6.207 ulasan",
        total_reviews == 6207,
        str(total_reviews),
    )
    record(
        "distribusi label basis data cocok",
        labels == {"negatif": 3281, "positif": 2403, "netral": 523},
        str(labels),
    )
    record(
        "split basis data 4.965 latih / 1.242 uji",
        splits.get("train") == 4965 and splits.get("test") == 1242,
        str(splits),
    )
    record(
        "satu akun admin tanpa akun lain",
        users == 1 and admins == 1,
        f"users={users}, admin={admins}",
    )
    record(
        "satu model aktif linear_svc",
        len(active_models) == 1 and active_models[0].name == "linear_svc",
        str([(model.name, model.version) for model in active_models]),
    )
    record(
        "tidak ada prediksi artefak uji tersisa",
        predictions == 0,
        str(predictions),
    )

    # --- Dokumen ---------------------------------------------------------------
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    phase6 = (ROOT / "reports" / "phase_6.md").read_text(encoding="utf-8")
    metodo = (ROOT / "docs" / "metodologi_crispdm.md").read_text(encoding="utf-8")
    phase7_exists = (ROOT / "reports" / "phase_7.md").exists()

    record(
        "README menyebut 0,6001 dan 0,5635",
        "0,6001" in readme and "0,5635" in readme,
        "kedua angka ada",
    )
    record(
        "README menyatakan target tidak tercapai",
        "tidak tercapai" in readme.lower(),
        "pernyataan jujur ada",
    )
    record(
        "laporan Fase 6 memuat angka yang sama",
        "0,6001" in phase6 and "0,5635" in phase6 and "tidak tercapai" in phase6.lower(),
        "konsisten",
    )
    record(
        "metodologi memuat angka yang sama",
        "0,6001" in metodo and "0,5635" in metodo and "tidak tercapai" in metodo.lower(),
        "konsisten",
    )
    record(
        "laporan Fase 7 tersedia",
        phase7_exists,
        "reports/phase_7.md ada" if phase7_exists else "belum ada",
    )

    passed = sum(1 for item in checks if item["status"] == "pass")
    summary = {
        "status": "passed" if passed == len(checks) else "failed",
        "checks": checks,
        "summary": {"total": len(checks), "passed": passed, "failed": len(checks) - passed},
    }
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / "phase7_consistency.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for item in checks:
        mark = "PASS" if item["status"] == "pass" else "FAIL"
        print(f"[{mark}] {item['check']}: {item['detail']}")
    print(f"RINGKASAN: {passed}/{len(checks)} pemeriksaan lulus")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
