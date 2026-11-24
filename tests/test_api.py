"""Tes API Fase 4 (SQLite in-memory, model nyata)."""

from __future__ import annotations

import csv
import io

import pytest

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


def _csv_bytes(rows: list[dict], fieldnames: list[str]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


# --- Kesehatan dan dokumentasi ------------------------------------------


def test_health_reports_database_and_model(client, seeded):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["model_loaded"] is True
    assert body["model_version"] == "linear_svc-v1"


def test_openapi_documents_all_required_paths(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert REQUIRED_PATHS.issubset(set(response.json()["paths"]))


def test_docs_page_is_open(client):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "swagger" in response.text.lower()


# --- Autentikasi ---------------------------------------------------------


def test_login_success(client, seeded):
    response = client.post(
        "/api/auth/login", json={"username": "admin", "password": "rahasia123"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "admin"
    assert body["expires_in"] == 8 * 3600
    assert body["access_token"]


def test_login_wrong_password(client, seeded):
    response = client.post(
        "/api/auth/login", json={"username": "admin", "password": "salah-sekali"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Username atau password salah."


def test_login_unknown_user(client, seeded):
    response = client.post(
        "/api/auth/login", json={"username": "tidak-ada", "password": "rahasia123"}
    )
    assert response.status_code == 401


def test_admin_endpoint_requires_token(client, seeded):
    response = client.get("/api/predictions")
    assert response.status_code == 401
    assert "Token" in response.json()["detail"]


def test_admin_endpoint_rejects_non_admin(client, seeded, user_headers):
    response = client.get("/api/predictions", headers=user_headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Akses hanya untuk admin."


def test_invalid_token_is_rejected(client, seeded):
    response = client.get(
        "/api/predictions", headers={"Authorization": "Bearer token-palsu"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Token tidak valid."


# --- Prediksi tunggal ----------------------------------------------------


def test_predict_valid_text(client, seeded):
    response = client.post("/api/predict", json={"text": "aplikasi bagus dan mudah"})
    assert response.status_code == 200
    body = response.json()
    assert body["label"] in {"positif", "netral", "negatif"}
    assert 0.0 <= body["confidence"] <= 1.0
    assert set(body["probabilities"]) == {"positif", "netral", "negatif"}
    assert abs(sum(body["probabilities"].values()) - 1.0) < 0.001
    assert body["clean_text"]
    assert body["model_version"] == "linear_svc-v1"


def test_predict_empty_text(client, seeded):
    response = client.post("/api/predict", json={"text": "   "})
    assert response.status_code == 422
    assert "minimal 3 karakter" in response.json()["detail"]


def test_predict_too_long(client, seeded):
    response = client.post("/api/predict", json={"text": "a" * 1001})
    assert response.status_code == 422
    assert "maksimal 1.000" in response.json()["detail"]


def test_predict_missing_field(client, seeded):
    response = client.post("/api/predict", json={})
    assert response.status_code == 422
    assert "wajib diisi" in response.json()["detail"]


def test_predict_is_recorded(client, seeded, admin_headers):
    client.post("/api/predict", json={"text": "tiket kereta cepat dan nyaman"})
    response = client.get("/api/predictions", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["input_text"] == "tiket kereta cepat dan nyaman"


# --- Prediksi massal -----------------------------------------------------


def test_batch_prediction(client, seeded, admin_headers):
    payload = _csv_bytes(
        [
            {"text": "aplikasi bagus dan mudah"},
            {"text": "aplikasi sering error"},
        ],
        ["text"],
    )
    response = client.post(
        "/api/predict/batch",
        headers=admin_headers,
        files={"file": ("ulasan.csv", payload, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["processed"] == 2
    assert body["failed"] == 0
    assert sum(body["label_counts"].values()) == 2
    assert len(body["results"]) == 2


def test_batch_rejects_wrong_column(client, seeded, admin_headers):
    payload = _csv_bytes([{"ulasan": "aplikasi bagus"}], ["ulasan"])
    response = client.post(
        "/api/predict/batch",
        headers=admin_headers,
        files={"file": ("salah.csv", payload, "text/csv")},
    )
    assert response.status_code == 400
    assert "kolom 'text'" in response.json()["detail"]


def test_batch_rejects_empty_file(client, seeded, admin_headers):
    response = client.post(
        "/api/predict/batch",
        headers=admin_headers,
        files={"file": ("kosong.csv", b"", "text/csv")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Berkas CSV kosong."


def test_batch_requires_admin(client, seeded):
    payload = _csv_bytes([{"text": "aplikasi bagus"}], ["text"])
    response = client.post(
        "/api/predict/batch",
        files={"file": ("ulasan.csv", payload, "text/csv")},
    )
    assert response.status_code == 401


# --- Riwayat prediksi ----------------------------------------------------


def test_delete_prediction_history(client, seeded, admin_headers):
    client.post("/api/predict", json={"text": "aplikasi bagus sekali"})
    listing = client.get("/api/predictions", headers=admin_headers).json()
    prediction_id = listing["items"][0]["id"]

    deleted = client.delete(f"/api/predictions/{prediction_id}", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True, "id": prediction_id}

    missing = client.delete(f"/api/predictions/{prediction_id}", headers=admin_headers)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Riwayat prediksi tidak ditemukan."


# --- Ulasan --------------------------------------------------------------


def test_reviews_list_and_total(client, seeded, admin_headers):
    response = client.get("/api/reviews", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 4
    assert body["total_pages"] == 1


def test_reviews_filter_by_label(client, seeded, admin_headers):
    response = client.get(
        "/api/reviews", headers=admin_headers, params={"label": "negatif"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert {item["source_review_id"] for item in body["items"]} == {"r2", "r3"}


def test_reviews_filter_by_search_and_rating(client, seeded, admin_headers):
    search = client.get(
        "/api/reviews", headers=admin_headers, params={"q": "error"}
    ).json()
    assert search["total"] == 2

    rating = client.get(
        "/api/reviews", headers=admin_headers, params={"rating": 5}
    ).json()
    assert rating["total"] == 1
    assert rating["items"][0]["source_review_id"] == "r1"


def test_reviews_pagination(client, seeded, admin_headers):
    response = client.get(
        "/api/reviews",
        headers=admin_headers,
        params={"page": 2, "page_size": 2},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 4
    assert body["total_pages"] == 2
    assert len(body["items"]) == 2


def test_reviews_invalid_label_filter(client, seeded, admin_headers):
    response = client.get(
        "/api/reviews", headers=admin_headers, params={"label": "senang"}
    )
    assert response.status_code == 400
    assert "positif, netral, atau negatif" in response.json()["detail"]


def test_reviews_import_csv(client, seeded, admin_headers):
    payload = _csv_bytes(
        [
            {
                "source_review_id": "r1",
                "content": "duplikat",
                "rating": "5",
                "review_date": "2026-10-01",
                "label_manual": "positif",
                "split": "train",
            },
            {
                "source_review_id": "r9",
                "content": "ulasan baru untuk impor",
                "rating": "4",
                "review_date": "2026-10-02",
                "label_manual": "positif",
                "split": "test",
            },
        ],
        ["source_review_id", "content", "rating", "review_date", "label_manual", "split"],
    )
    response = client.post(
        "/api/admin/reviews/import",
        headers=admin_headers,
        files={"file": ("reviews.csv", payload, "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["inserted"] == 1
    assert body["skipped_duplicates"] == 1
    assert body["skipped_invalid"] == 0


def test_reviews_import_missing_columns(client, seeded, admin_headers):
    payload = _csv_bytes([{"id": "x", "isi": "contoh"}], ["id", "isi"])
    response = client.post(
        "/api/admin/reviews/import",
        headers=admin_headers,
        files={"file": ("reviews.csv", payload, "text/csv")},
    )
    assert response.status_code == 400
    assert "source_review_id" in response.json()["detail"]
    assert "content" in response.json()["detail"]


# --- Statistik -----------------------------------------------------------


def test_stats_summary(client, seeded, admin_headers):
    response = client.get("/api/stats/summary", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_reviews"] == 4
    assert body["label_counts"] == {"positif": 1, "netral": 1, "negatif": 2}
    assert body["label_percentages"]["negatif"] == 50.0
    assert body["average_rating"] == 2.75


def test_stats_trend(client, seeded, admin_headers):
    response = client.get("/api/stats/trend", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["granularity"] == "month"
    assert [point["period"] for point in body["points"]] == ["2026-09", "2026-10"]
    assert body["points"][0]["total"] == 2


def test_stats_top_words(client, seeded, admin_headers):
    response = client.get(
        "/api/stats/top-words", headers=admin_headers, params={"label": "negatif"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "negatif"
    assert body["total_reviews"] == 2
    words = {item["word"]: item["count"] for item in body["words"]}
    assert words["error"] == 2
    assert words["aplikasi"] == 2


def test_stats_top_words_invalid_label(client, seeded, admin_headers):
    response = client.get(
        "/api/stats/top-words", headers=admin_headers, params={"label": "marah"}
    )
    assert response.status_code == 422


# --- Info model ----------------------------------------------------------


def test_model_info(client, seeded, admin_headers):
    response = client.get("/api/model/info", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["model_name"] == "linear_svc"
    assert body["cv_macro_f1"] == 0.6001
    assert body["active_in_db"] is True
    assert body["model_loaded"] is True
    assert body["test_metrics"]


# --- Galat seragam -------------------------------------------------------


def test_unknown_path_returns_indonesian_404(client):
    response = client.get("/api/tidak-ada")
    assert response.status_code == 404
    assert response.json() == {"detail": "Sumber daya tidak ditemukan."}


def test_wrong_method_returns_indonesian_405(client):
    response = client.get("/api/predict")
    assert response.status_code == 405
    assert response.json() == {"detail": "Metode HTTP tidak diizinkan."}


def test_cors_allows_configured_frontend(client):
    response = client.options(
        "/api/predict",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
