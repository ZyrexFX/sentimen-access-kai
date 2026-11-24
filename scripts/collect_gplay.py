"""Mengumpulkan ulasan Google Play Access by KAI dan menyaring data awal.

Alur (PRD Fase 1):
1. Verifikasi package id dan pengembang aplikasi.
2. Ambil ulasan berbahasa Indonesia sampai 10.000 atau habis.
3. Simpan hanya kolom yang diizinkan (tanpa identitas penulis).
4. Tulis data/raw/gplay_raw.csv dan data/raw/COLLECTION_INFO.md.
5. Buang duplikat, ulasan kosong, ulasan < 3 kata, dan ulasan non-Indonesia.
6. Simpan hasil ke data/interim/gplay_filtered.csv.

Contoh pemakaian:
    python scripts/collect_gplay.py
    python scripts/collect_gplay.py --max-reviews 10000
    python scripts/collect_gplay.py --filter-only
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import matplotlib

# Backend non-interaktif supaya bisa jalan di server/headless.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from google_play_scraper import Sort, app, reviews, search
from langdetect import DetectorFactory, LangDetectException, detect_langs

# Seed tetap agar hasil deteksi bahasa dan jeda acak dapat diulang.
DetectorFactory.seed = 0
random.seed(42)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
INTERIM_DIR = PROJECT_ROOT / "data" / "interim"
FIGURE_DIR = PROJECT_ROOT / "artifacts" / "figures"
DOCS_FIGURE_DIR = PROJECT_ROOT / "docs" / "figures"

RAW_PATH = RAW_DIR / "gplay_raw.csv"
AMBIGUOUS_PATH = RAW_DIR / "review_ambiguous_lang.csv"
COLLECTION_INFO_PATH = RAW_DIR / "COLLECTION_INFO.md"
FILTERED_PATH = INTERIM_DIR / "gplay_filtered.csv"
STATS_PATH = PROJECT_ROOT / "artifacts" / "metrics" / "phase1_dataset_stats.json"

# Package id hasil verifikasi Fase 0. Dugaan awal PRD (com.kai.appkaiaccess) 404.
APP_ID = "com.kai.kaiticketing"
EXPECTED_DEVELOPER = "PT. Kereta Api Indonesia"
ALLOWED_COLUMNS = ["reviewId", "content", "score", "at", "thumbsUpCount", "appVersion"]


def log(message: str) -> None:
    """Cetak pesan dengan stempel waktu lokal."""
    stamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def token_to_dict(token) -> dict | None:
    """Ubah _ContinuationToken menjadi dict agar bisa disimpan ke JSON."""
    if token is None:
        return None
    return {
        "token": token.token,
        "lang": token.lang,
        "country": token.country,
        "sort": token.sort,
        "count": token.count,
        "filter_score_with": token.filter_score_with,
        "filter_device_with": token.filter_device_with,
    }


def token_from_dict(data: dict | None):
    """Bangun ulang objek token dari checkpoint (cukup punya atribut yang sama)."""
    if not data or data.get("token") is None:
        return None
    return SimpleNamespace(**data)


def verify_app() -> dict:
    """Pastikan package id benar dan pengembangnya PT Kereta Api Indonesia."""
    log(f"Memverifikasi aplikasi {APP_ID} ...")
    info = app(APP_ID, lang="id", country="id")
    title = info.get("title", "")
    developer = info.get("developer", "")
    log(f"  Judul     : {title}")
    log(f"  Pengembang: {developer}")
    log(f"  Skor      : {info.get('score')}")

    # search() dipakai sebagai pemeriksaan tambahan, tetapi appId dari search()
    # bisa None pada google-play-scraper 1.2.7, jadi app() tetap sumber utama.
    try:
        hits = search("Access by KAI", lang="id", country="id", n_hits=5)
        found = any(h.get("title") == "Access by KAI" for h in hits)
        log(f"  Pencarian  : {'ditemukan' if found else 'tidak ditemukan'} di 5 hasil teratas")
    except Exception as exc:  # pencarian gagal tidak menghalangi koleksi
        log(f"  Pencarian  : gagal ({type(exc).__name__}: {exc})")

    if EXPECTED_DEVELOPER.lower() not in developer.lower():
        raise SystemExit(
            f"Pengembang tidak sesuai. Diharapkan '{EXPECTED_DEVELOPER}', "
            f"ditemukan '{developer}'. Koleksi dihentikan."
        )
    return info


def fetch_batch(count: int, token: str | None, max_retries: int = 5):
    """Ambil satu batch ulasan dengan percobaan ulang saat gagal."""
    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            result, new_token = reviews(
                APP_ID,
                lang="id",
                country="id",
                sort=Sort.NEWEST,
                count=count,
                continuation_token=token,
            )
            return result, new_token
        except Exception as exc:
            last_error = exc
            wait = min(2 ** attempt + random.uniform(0, 1), 30)
            log(f"  Percobaan {attempt}/{max_retries} gagal: {type(exc).__name__}: {exc}")
            log(f"  Menunggu {wait:.1f} detik lalu mencoba lagi ...")
            time.sleep(wait)
    raise RuntimeError(f"Gagal mengambil ulasan setelah {max_retries} percobaan: {last_error}")


def collect(max_reviews: int, batch_size: int, fresh: bool) -> pd.DataFrame:
    """Kumpulkan ulasan dan tulis CSV mentah secara bertahap."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)

    start_time = datetime.now().astimezone()
    info = verify_app()

    existing = pd.DataFrame(columns=ALLOWED_COLUMNS)
    token = None
    if not fresh and RAW_PATH.exists():
        existing = pd.read_csv(RAW_PATH, dtype={"reviewId": str})
        checkpoint_path = RAW_DIR / ".collect_checkpoint.json"
        if checkpoint_path.exists():
            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            token = token_from_dict(checkpoint.get("continuation_token"))
        log(f"Melanjutkan koleksi: {len(existing)} ulasan sudah ada, token={'ada' if token else 'tidak ada'}")
    else:
        log("Memulai koleksi baru.")

    rows = existing.to_dict("records")
    seen_ids = {str(row["reviewId"]) for row in rows}
    new_count = 0
    page = 0

    while len(rows) < max_reviews:
        page += 1
        log(f"Permintaan ke-{page}: minta {batch_size} ulasan (total {len(rows)}) ...")
        batch, token = fetch_batch(batch_size, token)
        if not batch:
            log("Tidak ada ulasan baru. Koleksi selesai.")
            break

        added = 0
        for review in batch:
            review_id = str(review.get("reviewId"))
            if review_id in seen_ids:
                continue
            seen_ids.add(review_id)
            rows.append(
                {
                    "reviewId": review_id,
                    "content": review.get("content"),
                    "score": review.get("score"),
                    "at": review.get("at"),
                    "thumbsUpCount": review.get("thumbsUpCount"),
                    "appVersion": review.get("appVersion"),
                }
            )
            added += 1
            if len(rows) >= max_reviews:
                break

        new_count += added
        log(f"  Diterima {len(batch)}, baru {added}. Total {len(rows)}.")

        # Tulis checkpoint setiap batch agar data tidak hilang bila proses berhenti.
        pd.DataFrame(rows, columns=ALLOWED_COLUMNS).to_csv(RAW_PATH, index=False, encoding="utf-8")
        (RAW_DIR / ".collect_checkpoint.json").write_text(
            json.dumps(
                {"continuation_token": token_to_dict(token), "total": len(rows)},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        if token is None:
            log("Token habis: seluruh ulasan yang tersedia sudah diambil.")
            break

        # Jeda 1-2 detik sesuai PRD agar tidak membebani server.
        time.sleep(random.uniform(1.0, 2.0))

    end_time = datetime.now().astimezone()
    raw_df = pd.DataFrame(rows, columns=ALLOWED_COLUMNS)
    raw_df.to_csv(RAW_PATH, index=False, encoding="utf-8")
    log(f"Selesai. {len(raw_df)} ulasan mentah disimpan di {RAW_PATH}")

    write_collection_info(info, raw_df, start_time, end_time, new_count)
    return raw_df


def write_collection_info(info: dict, raw_df: pd.DataFrame, start_time, end_time, new_count: int) -> None:
    """Catat tanggal, jam, sumber, dan metode pengumpulan."""
    dates = pd.to_datetime(raw_df["at"], errors="coerce")
    content = f"""# Informasi Pengumpulan Data

| Keterangan | Isi |
| --- | --- |
| Sumber | Google Play Store |
| Aplikasi | {info.get('title')} |
| Package id | `{APP_ID}` |
| Pengembang | {info.get('developer')} |
| URL | https://play.google.com/store/apps/details?id={APP_ID} |
| Tanggal pengumpulan | {start_time.strftime('%Y-%m-%d')} |
| Waktu mulai | {start_time.strftime('%Y-%m-%d %H:%M:%S %Z')} |
| Waktu selesai | {end_time.strftime('%Y-%m-%d %H:%M:%S %Z')} |
| Metode | `google-play-scraper` (`reviews`, `Sort.NEWEST`, `lang=id`, `country=id`) |
| Target maksimum | 10.000 ulasan |
| Jumlah mentah tersimpan | {len(raw_df)} |
| Jumlah baru pada eksekusi ini | {new_count} |
| Rentang tanggal ulasan | {dates.min()} s/d {dates.max()} |
| Kolom disimpan | {', '.join(ALLOWED_COLUMNS)} |

## Catatan

- Nama pengguna, foto profil, dan balasan pengembang **tidak disimpan**.
- Data hanya mencakup ulasan publik berbahasa Indonesia di locale Indonesia.
- Duplikat berdasarkan `reviewId`, ulasan kosong, ulasan kurang dari 3 kata, dan
  ulasan non-Indonesia disaring oleh skrip yang sama; hasilnya di
  `data/interim/gplay_filtered.csv`.
- Ulasan yang bahasanya meragukan (campuran) tidak dibuang diam-diam, melainkan
  disimpan di `data/raw/review_ambiguous_lang.csv` untuk diperiksa manual.
- Package id `com.kai.kaiticketing` diverifikasi lewat `google_play_scraper.app()`;
  dugaan awal PRD `com.kai.appkaiaccess` tidak ditemukan (HTTP 404).
"""
    COLLECTION_INFO_PATH.write_text(content, encoding="utf-8")
    log(f"Informasi pengumpulan ditulis ke {COLLECTION_INFO_PATH}")


def detect_language(text: str) -> tuple[str | None, float]:
    """Deteksi bahasa dominan dan peluang bahasa Indonesia."""
    try:
        candidates = detect_langs(str(text))
    except LangDetectException:
        return None, 0.0
    if not candidates:
        return None, 0.0
    top = candidates[0]
    id_prob = next((c.prob for c in candidates if c.lang == "id"), 0.0)
    return top.lang, float(id_prob)


def filter_reviews() -> pd.DataFrame:
    """Saring data mentah dan simpan hasilnya ke data/interim/."""
    if not RAW_PATH.exists():
        raise SystemExit(f"Berkas mentah tidak ditemukan: {RAW_PATH}. Jalankan koleksi dulu.")

    raw = pd.read_csv(RAW_PATH, dtype={"reviewId": str})
    stats = {"raw": len(raw)}
    log(f"Membaca {len(raw)} ulasan mentah dari {RAW_PATH}")

    # 1. Buang duplikat berdasarkan reviewId.
    df = raw.drop_duplicates(subset="reviewId", keep="first").copy()
    stats["after_dedupe"] = len(df)
    stats["duplicates_removed"] = len(raw) - len(df)

    # 2. Buang ulasan kosong.
    df["content"] = df["content"].fillna("").astype(str).str.strip()
    df = df[df["content"] != ""].copy()
    stats["after_empty_removed"] = len(df)
    stats["empty_removed"] = stats["after_dedupe"] - len(df)

    # 3. Buang ulasan kurang dari 3 kata.
    df["word_count"] = df["content"].str.split().str.len()
    df = df[df["word_count"] >= 3].copy()
    stats["after_short_removed"] = len(df)
    stats["short_removed"] = stats["after_empty_removed"] - len(df)

    # 4. Filter bahasa. Ulasan pendek (< 5 kata) yang terdeteksi bukan Indonesia
    #    dianggap ambigu, bukan dibuang, karena deteksi bahasa pada teks pendek
    #    tidak andal.
    kept_rows = []
    ambiguous_rows = []
    non_id_count = 0
    for row in df.to_dict("records"):
        top_lang, id_prob = detect_language(row["content"])
        row["detected_lang"] = top_lang
        row["id_probability"] = round(id_prob, 4)
        if top_lang == "id":
            kept_rows.append(row)
        elif id_prob >= 0.20 or row["word_count"] < 5:
            ambiguous_rows.append(row)
        else:
            non_id_count += 1

    kept = pd.DataFrame(kept_rows, columns=ALLOWED_COLUMNS + ["word_count", "detected_lang", "id_probability"])
    ambiguous = pd.DataFrame(ambiguous_rows, columns=ALLOWED_COLUMNS + ["word_count", "detected_lang", "id_probability"])
    stats["kept"] = len(kept)
    stats["ambiguous"] = len(ambiguous)
    stats["non_indonesian_removed"] = non_id_count

    # Simpan ulasan ambigu untuk dicek manual, bukan dibuang diam-diam.
    ambiguous_columns = ALLOWED_COLUMNS + ["word_count", "detected_lang", "id_probability"]
    if len(ambiguous) > 0:
        ambiguous[ambiguous_columns].to_csv(AMBIGUOUS_PATH, index=False, encoding="utf-8")
        log(f"{len(ambiguous)} ulasan ambigu disimpan di {AMBIGUOUS_PATH}")
    else:
        ambiguous[ambiguous_columns].to_csv(AMBIGUOUS_PATH, index=False, encoding="utf-8")
        log("Tidak ada ulasan ambigu.")

    kept = kept[ALLOWED_COLUMNS].copy()
    kept["at"] = pd.to_datetime(kept["at"], errors="coerce")
    kept = kept.sort_values("at", ascending=False, na_position="last").reset_index(drop=True)
    kept.to_csv(FILTERED_PATH, index=False, encoding="utf-8")
    log(f"{len(kept)} ulasan lolos filter disimpan di {FILTERED_PATH}")

    write_phase1_stats(kept, stats)
    return kept


def write_phase1_stats(df: pd.DataFrame, stats: dict) -> None:
    """Hitung statistik dataset dan buat grafik distribusi rating."""
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    STATS_PATH.parent.mkdir(parents=True, exist_ok=True)

    dates = pd.to_datetime(df["at"], errors="coerce")
    ratings = df["score"].dropna().astype(int)
    rating_counts = {int(k): int(v) for k, v in ratings.value_counts().sort_index().items()}
    word_counts = df["content"].astype(str).str.split().str.len()
    version_counts = df["appVersion"].fillna("(tidak diketahui)").value_counts()

    summary = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "raw_count": stats.get("raw"),
        "after_dedupe": stats.get("after_dedupe"),
        "duplicates_removed": stats.get("duplicates_removed"),
        "empty_removed": stats.get("empty_removed"),
        "short_removed": stats.get("short_removed"),
        "non_indonesian_removed": stats.get("non_indonesian_removed"),
        "ambiguous_count": stats.get("ambiguous"),
        "final_count": int(len(df)),
        "date_min": str(dates.min()),
        "date_max": str(dates.max()),
        "rating_counts": rating_counts,
        "rating_mean": round(float(ratings.mean()), 4) if len(ratings) else None,
        "word_count_mean": round(float(word_counts.mean()), 2),
        "word_count_median": float(word_counts.median()),
        "word_count_max": int(word_counts.max()),
        "top_versions": {str(k): int(v) for k, v in version_counts.head(10).items()},
    }
    STATS_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"Statistik dataset ditulis ke {STATS_PATH}")

    # Grafik distribusi rating.
    fig, ax = plt.subplots(figsize=(7, 4.5))
    labels = [1, 2, 3, 4, 5]
    values = [rating_counts.get(r, 0) for r in labels]
    bars = ax.bar([str(r) for r in labels], values, color="#4C72B0")
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{value}",
                ha="center", va="bottom", fontsize=9)
    ax.set_title("Distribusi Rating Ulasan Access by KAI")
    ax.set_xlabel("Rating (bintang)")
    ax.set_ylabel("Jumlah ulasan")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    figure_path = FIGURE_DIR / "distribusi_rating.png"
    fig.savefig(figure_path, dpi=150)
    # Salinan untuk aset skripsi (penomoran menyusul di Fase 7).
    fig.savefig(DOCS_FIGURE_DIR / "fig-01_distribusi-rating.png", dpi=150)
    plt.close(fig)
    log(f"Grafik distribusi rating disimpan di {figure_path}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Kumpulkan dan saring ulasan Google Play Access by KAI.")
    parser.add_argument("--max-reviews", type=int, default=10_000, help="Batas maksimum ulasan (default 10.000).")
    parser.add_argument("--batch-size", type=int, default=200, help="Jumlah ulasan per permintaan (default 200).")
    parser.add_argument("--fresh", action="store_true", help="Mulai koleksi baru, abaikan checkpoint.")
    parser.add_argument("--filter-only", action="store_true", help="Hanya saring CSV mentah yang sudah ada.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.filter_only:
        collect(args.max_reviews, args.batch_size, args.fresh)
    filter_reviews()
    return 0


if __name__ == "__main__":
    sys.exit(main())
