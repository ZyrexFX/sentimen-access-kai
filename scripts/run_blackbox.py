"""20 skenario uji black-box terhadap sistem nyata (MySQL + model + API).

Uji ini bukan pytest: ia memanggil server yang sedang berjalan melalui HTTP,
seperti pengguna sungguhan. Hasil ditulis ke
``artifacts/metrics/phase7_blackbox.json`` dan ``reports/phase_7_blackbox.log``.

Jalankan dari akar proyek setelah MySQL, API, dan model siap:

    .\\.venv\\Scripts\\python.exe scripts\\run_blackbox.py

Kredensial admin dibaca dari ``.env`` dan tidak pernah dicetak. Prediksi yang
dibuat selama uji dibersihkan di akhir; prediksi yang sudah ada sebelumnya tidak
disentuh.
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
METRICS_DIR = ROOT / "artifacts" / "metrics"
REPORT_DIR = ROOT / "reports"
BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

REQUIRED_PATHS = {
    "/api/health",
    "/api/auth/login",
    "/api/predict",
    "/api/predict/batch",
    "/api/predictions",
    "/api/predictions/{prediction_id}",
    "/api/reviews",
    "/api/admin/reviews/import",
    "/api/stats/summary",
    "/api/stats/trend",
    "/api/stats/top-words",
    "/api/model/info",
}

EXPECTED_TOTAL_REVIEWS = 6207
EXPECTED_LABELS = {"negatif": 3281, "positif": 2403, "netral": 523}
EXPECTED_SEARCH_TIKET_NEGATIF = 1206


class ScenarioFailure(AssertionError):
    """Kegagalan yang dapat dilaporkan tanpa menghentikan skenario lain."""


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ScenarioFailure(message)


def load_admin_credentials() -> tuple[str, str]:
    values = dotenv_values(ROOT / ".env")
    username = values.get("ADMIN_USERNAME") or os.environ.get("ADMIN_USERNAME", "")
    password = values.get("ADMIN_PASSWORD") or os.environ.get("ADMIN_PASSWORD", "")
    check(bool(username and password), "ADMIN_USERNAME/ADMIN_PASSWORD tidak ditemukan di .env")
    return username, password


def csv_bytes(rows: list[dict[str, str]], fieldnames: list[str]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


class Context:
    def __init__(self, client: httpx.Client, username: str, password: str) -> None:
        self.client = client
        self.username = username
        self.password = password
        self.token: str | None = None
        self.baseline_ids: set[int] = set()

    @property
    def auth(self) -> dict[str, str]:
        if not self.token:
            raise ScenarioFailure("Token admin belum tersedia.")
        return {"Authorization": f"Bearer {self.token}"}

    def login(self) -> dict:
        response = self.client.post(
            "/api/auth/login",
            json={"username": self.username, "password": self.password},
        )
        check(response.status_code == 200, f"login gagal: HTTP {response.status_code}")
        body = response.json()
        self.token = body["access_token"]
        return body

    def list_prediction_ids(self) -> set[int]:
        ids: set[int] = set()
        page = 1
        while True:
            response = self.client.get(
                "/api/predictions",
                headers=self.auth,
                params={"page": page, "page_size": 100},
            )
            check(response.status_code == 200, "gagal membaca riwayat prediksi")
            body = response.json()
            ids.update(item["id"] for item in body["items"])
            if page >= body["total_pages"]:
                return ids
            page += 1


# --- Skenario -------------------------------------------------------------


def s01_health(ctx: Context) -> str:
    response = ctx.client.get("/api/health")
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(body["status"] == "ok", f"status={body['status']}")
    check(body["database"] == "connected", f"database={body['database']}")
    check(body["model_loaded"] is True, "model belum dimuat")
    check(body["model_version"] == "linear_svc-v1", f"versi={body['model_version']}")
    return "status=ok, database=connected, model=linear_svc-v1"


def s02_openapi(ctx: Context) -> str:
    response = ctx.client.get("/openapi.json")
    check(response.status_code == 200, f"HTTP {response.status_code}")
    paths = set(response.json().get("paths", {}))
    missing = sorted(REQUIRED_PATHS - paths)
    check(not missing, f"path hilang: {missing}")
    return f"{len(REQUIRED_PATHS)} path wajib terdokumentasi"


def s03_predict_valid(ctx: Context) -> str:
    response = ctx.client.post(
        "/api/predict",
        json={"text": "Aplikasi mudah dipakai, jadwal kereta jelas, dan tiket cepat muncul."},
    )
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(body["label"] in EXPECTED_LABELS, f"label tidak dikenal: {body['label']}")
    check(0.0 <= body["confidence"] <= 1.0, f"confidence={body['confidence']}")
    check(
        set(body["probabilities"]) == set(EXPECTED_LABELS),
        f"kelas probabilitas={sorted(body['probabilities'])}",
    )
    check(
        abs(sum(body["probabilities"].values()) - 1.0) < 0.01,
        f"jumlah probabilitas={sum(body['probabilities'].values())}",
    )
    check(bool(body["clean_text"]), "clean_text kosong")
    check(body["model_version"] == "linear_svc-v1", f"versi={body['model_version']}")
    return f"label={body['label']}, confidence={body['confidence']:.4f}"


def s04_predict_too_short(ctx: Context) -> str:
    response = ctx.client.post("/api/predict", json={"text": "ok"})
    check(response.status_code == 422, f"HTTP {response.status_code}")
    check("minimal 3 karakter" in response.text, "pesan validasi tidak sesuai")
    return "HTTP 422, pesan 'Teks minimal 3 karakter.'"


def s05_predict_too_long(ctx: Context) -> str:
    response = ctx.client.post("/api/predict", json={"text": "a" * 1001})
    check(response.status_code == 422, f"HTTP {response.status_code}")
    check("maksimal 1.000" in response.text, "pesan validasi tidak sesuai")
    return "HTTP 422, pesan 'Teks maksimal 1.000 karakter.'"


def s06_login_success(ctx: Context) -> str:
    body = ctx.login()
    check(body["token_type"] == "bearer", f"token_type={body['token_type']}")
    check(body["role"] == "admin", f"role={body['role']}")
    check(body["expires_in"] == 8 * 3600, f"expires_in={body['expires_in']}")
    check(len(body["access_token"]) > 20, "token terlalu pendek")
    return "token bearer, role=admin, expires_in=28800"


def s07_login_wrong_password(ctx: Context) -> str:
    response = ctx.client.post(
        "/api/auth/login",
        json={"username": ctx.username, "password": "kata-sandi-salah-uji"},
    )
    check(response.status_code == 401, f"HTTP {response.status_code}")
    check(
        response.json().get("detail") == "Username atau password salah.",
        f"detail={response.json().get('detail')}",
    )
    return "HTTP 401, pesan Indonesia yang diharapkan"


def s08_protected_without_token(ctx: Context) -> str:
    response = ctx.client.get("/api/predictions")
    check(response.status_code == 401, f"HTTP {response.status_code}")
    check(
        response.json().get("detail") == "Token autentikasi diperlukan.",
        f"detail={response.json().get('detail')}",
    )
    return "HTTP 401, token wajib"


def s09_invalid_token_rejected(ctx: Context) -> str:
    response = ctx.client.get(
        "/api/predictions", headers={"Authorization": "Bearer token-palsu"}
    )
    check(response.status_code == 401, f"HTTP {response.status_code}")
    check(
        response.json().get("detail") == "Token tidak valid.",
        f"detail={response.json().get('detail')}",
    )
    return "HTTP 401, token palsu ditolak"


def s10_reviews_list(ctx: Context) -> str:
    response = ctx.client.get("/api/reviews", headers=ctx.auth)
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(body["total"] == EXPECTED_TOTAL_REVIEWS, f"total={body['total']}")
    check(body["page"] == 1, f"page={body['page']}")
    check(body["page_size"] == 20, f"page_size={body['page_size']}")
    check(len(body["items"]) == 20, f"item={len(body['items'])}")
    return f"total={body['total']}, halaman pertama 20 baris"


def s11_reviews_filter_negatif(ctx: Context) -> str:
    response = ctx.client.get(
        "/api/reviews", headers=ctx.auth, params={"label": "negatif"}
    )
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(body["total"] == EXPECTED_LABELS["negatif"], f"total={body['total']}")
    for item in body["items"]:
        effective = item["label_manual"] or item["label_pred"]
        check(effective == "negatif", f"label efektif={effective}")
    return f"total={body['total']}, semua baris negatif"


def s12_reviews_search_and_filter(ctx: Context) -> str:
    response = ctx.client.get(
        "/api/reviews",
        headers=ctx.auth,
        params={"q": "tiket", "label": "negatif"},
    )
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(
        body["total"] == EXPECTED_SEARCH_TIKET_NEGATIF,
        f"total={body['total']} (diharapkan {EXPECTED_SEARCH_TIKET_NEGATIF})",
    )
    for item in body["items"][:5]:
        haystack = f"{item['content']} {item['content_clean'] or ''}".lower()
        check("tiket" in haystack, "kata kunci tidak ditemukan pada hasil")
    return f"total={body['total']} untuk 'tiket' + negatif"


def s13_reviews_invalid_label(ctx: Context) -> str:
    response = ctx.client.get(
        "/api/reviews", headers=ctx.auth, params={"label": "senang"}
    )
    check(response.status_code == 400, f"HTTP {response.status_code}")
    check(
        response.json().get("detail")
        == "Filter label harus positif, netral, atau negatif.",
        f"detail={response.json().get('detail')}",
    )
    return "HTTP 400, label tidak valid ditolak"


def s14_reviews_pagination(ctx: Context) -> str:
    first = ctx.client.get(
        "/api/reviews", headers=ctx.auth, params={"page": 1, "page_size": 5}
    )
    second = ctx.client.get(
        "/api/reviews", headers=ctx.auth, params={"page": 2, "page_size": 5}
    )
    check(first.status_code == 200 and second.status_code == 200, "HTTP bukan 200")
    body_first = first.json()
    check(body_first["total_pages"] == 1242, f"total_pages={body_first['total_pages']}")
    check(len(body_first["items"]) == 5, f"item={len(body_first['items'])}")
    ids_first = {item["id"] for item in body_first["items"]}
    ids_second = {item["id"] for item in second.json()["items"]}
    check(ids_first.isdisjoint(ids_second), "halaman 1 dan 2 tumpang tindih")
    return "page_size=5, total_pages=1242, halaman unik"


def s15_batch_valid(ctx: Context) -> str:
    payload = csv_bytes(
        [
            {"text": "Aplikasi mudah dipakai dan tiket cepat muncul."},
            {"text": "Sering gagal saat bayar dan tiket tidak muncul."},
            {"text": "Biasa saja, fiturnya cukup tetapi tampilan membingungkan."},
            {"text": "OK"},
        ],
        ["text"],
    )
    response = ctx.client.post(
        "/api/predict/batch",
        headers=ctx.auth,
        files={"file": ("blackbox.csv", payload, "text/csv")},
    )
    check(response.status_code == 200, f"HTTP {response.status_code}: {response.text[:120]}")
    body = response.json()
    check(body["total_rows"] == 4, f"total_rows={body['total_rows']}")
    check(body["processed"] == 3, f"processed={body['processed']}")
    check(body["failed"] == 1, f"failed={body['failed']}")
    check(
        sum(body["label_counts"].values()) == 3,
        f"label_counts={body['label_counts']}",
    )
    errors = [item["error"] for item in body["results"] if item["error"]]
    check(
        any("minimal 3 karakter" in (err or "") for err in errors),
        f"error={errors}",
    )
    return "4 baris: 3 berhasil, 1 gagal (teks 'OK')"


def s16_batch_wrong_column(ctx: Context) -> str:
    payload = csv_bytes([{"ulasan": "aplikasi bagus"}], ["ulasan"])
    response = ctx.client.post(
        "/api/predict/batch",
        headers=ctx.auth,
        files={"file": ("salah.csv", payload, "text/csv")},
    )
    check(response.status_code == 400, f"HTTP {response.status_code}")
    check("kolom 'text'" in response.text, "pesan kolom tidak sesuai")
    return "HTTP 400, kolom 'text' wajib"


def s17_batch_requires_admin(ctx: Context) -> str:
    payload = csv_bytes([{"text": "aplikasi bagus"}], ["text"])
    response = ctx.client.post(
        "/api/predict/batch",
        files={"file": ("ulasan.csv", payload, "text/csv")},
    )
    check(response.status_code == 401, f"HTTP {response.status_code}")
    return "HTTP 401 tanpa token"


def s18_stats_summary(ctx: Context) -> str:
    response = ctx.client.get("/api/stats/summary", headers=ctx.auth)
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(body["total_reviews"] == EXPECTED_TOTAL_REVIEWS, f"total={body['total_reviews']}")
    check(body["label_counts"] == EXPECTED_LABELS, f"label_counts={body['label_counts']}")
    total_pct = sum(body["label_percentages"].values())
    check(abs(total_pct - 100.0) < 0.1, f"jumlah persentase={total_pct}")
    check(body["average_rating"] is not None, "average_rating kosong")
    return (
        f"total={body['total_reviews']}, distribusi={body['label_counts']}, "
        f"rata-rata rating={body['average_rating']}"
    )


def s19_stats_trend(ctx: Context) -> str:
    response = ctx.client.get("/api/stats/trend", headers=ctx.auth)
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(body["granularity"] == "month", f"granularity={body['granularity']}")
    check(len(body["points"]) > 0, "tidak ada titik tren")
    total = sum(point["total"] for point in body["points"])
    check(total == EXPECTED_TOTAL_REVIEWS, f"jumlah tren={total}")
    for point in body["points"]:
        check(
            point["total"] == point["positif"] + point["netral"] + point["negatif"],
            f"total tidak konsisten pada {point['period']}",
        )
    return f"{len(body['points'])} bulan, jumlah={total}"


def s20_model_info(ctx: Context) -> str:
    response = ctx.client.get("/api/model/info", headers=ctx.auth)
    check(response.status_code == 200, f"HTTP {response.status_code}")
    body = response.json()
    check(body["model_name"] == "linear_svc", f"model={body['model_name']}")
    check(body["version"] == "v1", f"versi={body['version']}")
    check(abs(body["cv_macro_f1"] - 0.6001) < 1e-9, f"cv={body['cv_macro_f1']}")
    check(body["active_in_db"] is True, "model tidak aktif di DB")
    check(body["model_loaded"] is True, "model tidak dimuat")
    svc = body["test_metrics"]["linear_svc"]
    check(abs(svc["f1_macro"] - 0.5635) < 1e-9, f"f1_macro={svc['f1_macro']}")
    check(len(body["test_metrics"]) == 3, f"model uji={len(body['test_metrics'])}")
    check(len(body["limitations"]) >= 3, "keterbatasan kurang lengkap")
    return (
        f"linear_svc v1, CV={body['cv_macro_f1']}, "
        f"test macro-F1={svc['f1_macro']}, 3 model dibandingkan"
    )


SCENARIOS = [
    ("S01", "Health check melaporkan DB dan model siap", s01_health),
    ("S02", "OpenAPI mendokumentasikan seluruh endpoint wajib", s02_openapi),
    ("S03", "Prediksi publik valid mengembalikan label dan probabilitas", s03_predict_valid),
    ("S04", "Prediksi menolak teks kurang dari 3 karakter", s04_predict_too_short),
    ("S05", "Prediksi menolak teks lebih dari 1.000 karakter", s05_predict_too_long),
    ("S06", "Login admin berhasil dan token berlaku 8 jam", s06_login_success),
    ("S07", "Login dengan kata sandi salah ditolak", s07_login_wrong_password),
    ("S08", "Endpoint terlindungi menolak permintaan tanpa token", s08_protected_without_token),
    ("S09", "Endpoint terlindungi menolak token palsu", s09_invalid_token_rejected),
    ("S10", "Daftar ulasan mengembalikan 6.207 baris terpaginasi", s10_reviews_list),
    ("S11", "Filter label negatif hanya mengembalikan negatif", s11_reviews_filter_negatif),
    ("S12", "Pencarian 'tiket' + negatif mengembalikan 1.206 ulasan", s12_reviews_search_and_filter),
    ("S13", "Filter label tidak valid ditolak dengan pesan jelas", s13_reviews_invalid_label),
    ("S14", "Paginasi ulasan konsisten dan tidak tumpang tindih", s14_reviews_pagination),
    ("S15", "Prediksi massal CSV memproses baris valid dan mencatat baris gagal", s15_batch_valid),
    ("S16", "Prediksi massal menolak CSV tanpa kolom 'text'", s16_batch_wrong_column),
    ("S17", "Prediksi massal mewajibkan token admin", s17_batch_requires_admin),
    ("S18", "Ringkasan statistik cocok dengan basis data", s18_stats_summary),
    ("S19", "Tren bulanan konsisten dan mencakup seluruh ulasan", s19_stats_trend),
    ("S20", "Info model menampilkan metrik sebenarnya dan keterbatasan", s20_model_info),
]


def main() -> int:
    username, password = load_admin_credentials()
    executed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results: list[dict] = []
    cleanup: dict = {}

    with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
        ctx = Context(client, username, password)

        # Login awal untuk mencatat prediksi yang sudah ada sebelum uji.
        try:
            ctx.login()
            ctx.baseline_ids = ctx.list_prediction_ids()
        except Exception as exc:  # noqa: BLE001 - dilaporkan, bukan disembunyikan
            print(f"PERINGATAN: login awal gagal ({exc}); pembersihan mungkin terbatas")

        for scenario_id, name, func in SCENARIOS:
            try:
                detail = func(ctx)
                results.append(
                    {"id": scenario_id, "name": name, "status": "pass", "detail": detail}
                )
                print(f"PASS {scenario_id} {name}: {detail}")
            except ScenarioFailure as exc:
                results.append(
                    {"id": scenario_id, "name": name, "status": "fail", "detail": str(exc)}
                )
                print(f"FAIL {scenario_id} {name}: {exc}")
            except Exception as exc:  # noqa: BLE001
                results.append(
                    {
                        "id": scenario_id,
                        "name": name,
                        "status": "error",
                        "detail": f"{type(exc).__name__}: {exc}",
                    }
                )
                print(f"ERROR {scenario_id} {name}: {type(exc).__name__}: {exc}")

        # Pembersihan: hapus hanya prediksi yang dibuat selama uji ini.
        try:
            if ctx.token:
                final_ids = ctx.list_prediction_ids()
                created = sorted(final_ids - ctx.baseline_ids)
                deleted = 0
                for prediction_id in created:
                    response = client.delete(
                        f"/api/predictions/{prediction_id}", headers=ctx.auth
                    )
                    if response.status_code == 200:
                        deleted += 1
                remaining = len(ctx.list_prediction_ids() - ctx.baseline_ids)
                cleanup = {
                    "baseline_predictions": len(ctx.baseline_ids),
                    "created_during_test": len(created),
                    "deleted": deleted,
                    "remaining_new_predictions": remaining,
                }
                print(
                    "PEMBERSIHAN: dibuat={created}, dihapus={deleted}, sisa={remaining}".format(
                        created=len(created), deleted=deleted, remaining=remaining
                    )
                )
        except Exception as exc:  # noqa: BLE001
            cleanup = {"error": f"{type(exc).__name__}: {exc}"}
            print(f"PERINGATAN: pembersihan gagal: {type(exc).__name__}: {exc}")

    passed = sum(1 for item in results if item["status"] == "pass")
    failed = len(results) - passed
    summary = {
        "status": "passed" if failed == 0 else "failed",
        "executed_at": executed_at,
        "base_url": BASE_URL,
        "environment": {
            "admin_username": username,
            "app_env": os.environ.get("APP_ENV", "development"),
        },
        "scenarios": results,
        "summary": {"total": len(results), "passed": passed, "failed": failed},
        "cleanup": cleanup,
    }

    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / "phase7_blackbox.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [f"Uji black-box Fase 7 — {executed_at}", f"Base URL: {BASE_URL}", ""]
    for item in results:
        mark = "PASS" if item["status"] == "pass" else item["status"].upper()
        lines.append(f"[{mark}] {item['id']} {item['name']}")
        lines.append(f"       {item['detail']}")
    lines.append("")
    lines.append(f"Ringkasan: {passed}/{len(results)} lulus, {failed} gagal")
    lines.append(f"Pembersihan: {cleanup}")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "phase_7_blackbox.log").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    print(f"RINGKASAN: {passed}/{len(results)} lulus, {failed} gagal")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
