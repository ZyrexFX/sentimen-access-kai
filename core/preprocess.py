"""Pra-pemrosesan teks ulasan Access by KAI.

Modul ini adalah SATU-SATUNYA sumber fungsi pembersihan teks. Skrip pelatihan
(`ml/train.py`) dan API (`backend/app`) wajib memanggil `clean_text` dari sini
agar hasil prediksi di web sama dengan hasil eksperimen (PRD bagian 3).

Urutan langkah sesuai PRD bagian 6:
1. Huruf kecil.
2. Hapus URL, mention, hashtag, emoji, angka, dan tanda baca.
3. Normalisasi huruf berulang ("bagusss" -> "bagus").
4. Normalisasi slang memakai `data/lexicon/slang_id.csv`.
5. Pertahankan negasi dan gabungkan dengan kata sesudahnya ("tidak bisa" -> "tidak_bisa").
6. Hapus stopword Sastrawi, kecuali kata negasi.
7. Stemming Sastrawi.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory

from core import PROJECT_ROOT

# Kata negasi tidak boleh dibuang karena mengubah polaritas kalimat.
NEGATION_WORDS = frozenset({"tidak", "bukan", "belum", "jangan", "kurang", "tanpa"})

SLANG_PATH = PROJECT_ROOT / "data" / "lexicon" / "slang_id.csv"
# Salinan cadangan untuk deployment yang tidak mengikutkan folder data/
# (mis. Vercel). Isinya identik dengan data/lexicon/slang_id.csv.
SLANG_FALLBACK_PATH = Path(__file__).resolve().parent / "lexicon" / "slang_id.csv"
CACHE_PATH = PROJECT_ROOT / "data" / "processed" / "preprocess_cache.json"

URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+)", flags=re.IGNORECASE)
MENTION_HASHTAG_PATTERN = re.compile(r"[@#]\w+")
# Rentang emoji yang umum. Karakter non-huruf lain tetap dibuang pada langkah berikutnya.
EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001FAFF"  # simbol, emotikon, transportasi
    "\U00002600-\U000027BF"  # simbol misc dan dingbats
    "\U0001F1E6-\U0001F1FF"  # bendera
    "\U00002190-\U000021FF"  # panah
    "\U00002B00-\U00002BFF"  # simbol tambahan
    "\U0000FE0F"             # variation selector
    "\U0000200D"             # zero-width joiner
    "]+"
)
NON_LETTER_PATTERN = re.compile(r"[^a-z\s]")
REPEATED_LETTER_PATTERN = re.compile(r"([a-z])\1{2,}")
WHITESPACE_PATTERN = re.compile(r"\s+")

_STEMMER = StemmerFactory().create_stemmer()
_STOPWORDS = set(StopWordRemoverFactory().get_stop_words()) - set(NEGATION_WORDS)


def _as_text(text) -> str:
    """Ubah input apa pun menjadi string yang aman (None/NaN menjadi string kosong)."""
    if text is None:
        return ""
    if isinstance(text, float) and math.isnan(text):
        return ""
    return str(text)


def to_lowercase(text) -> str:
    """Langkah 1: ubah ke huruf kecil."""
    return _as_text(text).lower()


def remove_urls(text: str) -> str:
    """Langkah 2a: hapus URL."""
    return URL_PATTERN.sub(" ", text)


def remove_mentions_hashtags(text: str) -> str:
    """Langkah 2b: hapus mention dan hashtag."""
    return MENTION_HASHTAG_PATTERN.sub(" ", text)


def remove_emojis(text: str) -> str:
    """Langkah 2c: hapus emoji."""
    return EMOJI_PATTERN.sub(" ", text)


def remove_numbers_and_punctuation(text: str) -> str:
    """Langkah 2d: hapus angka dan tanda baca, sisakan huruf dan spasi."""
    return NON_LETTER_PATTERN.sub(" ", text)


def normalize_repeated_letters(text: str) -> str:
    """Langkah 3: tiga huruf atau lebih yang berulang diringkas menjadi satu.

    Contoh: "bagusss" -> "bagus", "mantapppp" -> "mantap".
    """
    return REPEATED_LETTER_PATTERN.sub(r"\1", text)


@lru_cache(maxsize=1)
def load_slang_lexicon(path: str | Path = SLANG_PATH) -> dict[str, tuple[str, ...]]:
    """Muat kamus slang sebagai dict: slang -> tuple kata baku.

    Nilai berupa tuple karena sebagian pemetaan menghasilkan lebih dari satu kata,
    misalnya "gbs" -> ("tidak", "bisa").
    """
    path = Path(path)
    if not path.exists() and Path(path) == SLANG_PATH and SLANG_FALLBACK_PATH.exists():
        path = SLANG_FALLBACK_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"Kamus slang tidak ditemukan: {path}. Jalankan scripts/build_lexicon.py."
        )
    df = pd.read_csv(path, dtype=str).fillna("")
    mapping: dict[str, tuple[str, ...]] = {}
    for slang, formal in zip(df.get("slang", []), df.get("formal", [])):
        slang = str(slang).strip().lower()
        formal = str(formal).strip().lower()
        if slang and formal:
            mapping[slang] = tuple(formal.split())
    return mapping


def normalize_slang_tokens(tokens: list[str]) -> list[str]:
    """Langkah 4: ganti kata slang dengan bentuk baku."""
    lexicon = load_slang_lexicon()
    result: list[str] = []
    for token in tokens:
        replacement = lexicon.get(token)
        if replacement:
            result.extend(replacement)
        else:
            result.append(token)
    return result


def combine_negation(tokens: list[str]) -> list[str]:
    """Langkah 5: gabungkan kata negasi dengan kata sesudahnya.

    Contoh: ["tidak", "bisa", "login"] -> ["tidak_bisa", "login"].
    Negasi yang berdiri sendiri di akhir kalimat tetap dipertahankan.
    """
    result: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token in NEGATION_WORDS and i + 1 < len(tokens):
            result.append(f"{token}_{tokens[i + 1]}")
            i += 2
        else:
            result.append(token)
            i += 1
    return result


def remove_stopwords(tokens: list[str]) -> list[str]:
    """Langkah 6: hapus stopword Sastrawi, kecuali kata negasi."""
    return [token for token in tokens if token not in _STOPWORDS]


@lru_cache(maxsize=500_000)
def _stem_single_word(word: str) -> str:
    """Stemming satu kata dengan cache di memori."""
    if not word:
        return ""
    try:
        return _STEMMER.stem(word)
    except Exception:
        # Kata aneh/tidak dikenal dikembalikan apa adanya agar proses tidak berhenti.
        return word


def stem_token(token: str) -> str:
    """Langkah 7: stemming, termasuk kata gabungan negasi ("tidak_menggunakan").

    Sastrawi mengubah "tidak_menggunakan" menjadi "tidak guna" (dengan spasi),
    sehingga bagian bertanda "_" distem terpisah lalu digabung kembali.
    """
    if "_" in token:
        return "_".join(_stem_single_word(part) for part in token.split("_"))
    return _stem_single_word(token)


def stem_tokens(tokens: list[str]) -> list[str]:
    """Stemming seluruh token."""
    return [stem_token(token) for token in tokens]


def tokenize(text) -> list[str]:
    """Pecah teks menjadi token berdasarkan spasi."""
    return [token for token in WHITESPACE_PATTERN.sub(" ", _as_text(text)).strip().split(" ") if token]


def clean_text(text) -> str:
    """Bersihkan satu teks ulasan dan kembalikan token yang digabung spasi.

    Fungsi ini dipakai oleh skrip pelatihan dan API. Hasilnya selalu string;
    teks kosong/None tidak menimbulkan galat.
    """
    cleaned = to_lowercase(text)
    cleaned = remove_urls(cleaned)
    cleaned = remove_mentions_hashtags(cleaned)
    cleaned = remove_emojis(cleaned)
    cleaned = remove_numbers_and_punctuation(cleaned)
    cleaned = normalize_repeated_letters(cleaned)
    tokens = tokenize(cleaned)
    tokens = normalize_slang_tokens(tokens)
    tokens = combine_negation(tokens)
    tokens = remove_stopwords(tokens)
    tokens = stem_tokens(tokens)
    return " ".join(token for token in tokens if token)


def clean_to_tokens(text) -> list[str]:
    """Bersihkan teks dan kembalikan daftar token (bukan string)."""
    return clean_text(text).split()


@lru_cache(maxsize=1)
def _lexicon_fingerprint() -> str:
    """Sidik jari kamus agar cache otomatis kedaluwarsa saat kamus berubah."""
    path = SLANG_PATH if SLANG_PATH.exists() else SLANG_FALLBACK_PATH
    if not path.exists():
        return "no-lexicon"
    return hashlib.sha1(path.read_bytes()).hexdigest()[:12]


def _text_hash(text: str) -> str:
    # Sertakan sidik jari kamus supaya perubahan kamus tidak memakai cache lama.
    return hashlib.sha1(f"{_lexicon_fingerprint()}|{text}".encode("utf-8")).hexdigest()


def load_cache(path: str | Path = CACHE_PATH) -> dict:
    """Muat cache hasil pra-pemrosesan dari disk."""
    path = Path(path)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_cache(cache: dict, path: str | Path = CACHE_PATH) -> None:
    """Simpan cache hasil pra-pemrosesan ke disk."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")


def preprocess_dataframe(
    df: pd.DataFrame,
    text_column: str = "content",
    cache_path: str | Path = CACHE_PATH,
) -> pd.DataFrame:
    """Terapkan `clean_text` ke seluruh baris DataFrame dengan cache di disk.

    Cache mempercepat proses stemming saat skrip dijalankan ulang, sesuai PRD
    bagian 6 langkah 7.
    """
    if text_column not in df.columns:
        raise KeyError(f"Kolom '{text_column}' tidak ditemukan.")

    cache = load_cache(cache_path)
    clean_values: list[str] = []
    tokens_values: list[str] = []
    hits = 0

    for text in df[text_column]:
        key = _text_hash(_as_text(text))
        cached = cache.get(key)
        if cached is None:
            cleaned = clean_text(text)
            cached = {"clean": cleaned, "tokens": cleaned.split()}
            cache[key] = cached
        else:
            hits += 1
        clean_values.append(cached["clean"])
        tokens_values.append(" ".join(cached["tokens"]))

    save_cache(cache, cache_path)

    result = df.copy()
    result["content_clean"] = clean_values
    result["tokens"] = tokens_values
    print(f"Pra-pemrosesan selesai: {len(result)} baris, {hits} dari cache.")
    return result


if __name__ == "__main__":
    # Demo singkat: python -m core.preprocess
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    examples = [
        "Aplikasi bagusss banget, tapi tiket tidak bisa dibeli 😭 https://kai.id @kai",
        "gk bisa login, OTP gak pernah masuk",
        "Pelayanan biasa saja",
    ]
    for example in examples:
        print("ASLI :", example)
        print("BERSIH:", clean_text(example))
        print()
