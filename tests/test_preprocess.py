"""Tes unit untuk core/preprocess.py.

Fokus tes sesuai PRD Fase 2: huruf berulang ternormalisasi, negasi dipertahankan
dan digabung, URL/emoji terhapus, slang terkonversi, dan teks kosong tidak galat.
"""

from core.preprocess import (
    NEGATION_WORDS,
    clean_text,
    clean_to_tokens,
    normalize_repeated_letters,
)


def test_huruf_berulang_ternormalisasi():
    assert normalize_repeated_letters("bagusss") == "bagus"
    assert normalize_repeated_letters("mantapppp") == "mantap"
    assert clean_text("bagusss mantapppp") == "bagus mantap"


def test_negasi_dipertahankan_dan_digabung():
    assert clean_text("tidak bisa login") == "tidak_bisa login"
    assert clean_text("aplikasi ini tidak bisa dibuka") == "aplikasi tidak_bisa buka"
    tokens = clean_to_tokens("tidak bisa login")
    assert "tidak_bisa" in tokens


def test_semua_kata_negasi_tidak_terbuang():
    for word in NEGATION_WORDS:
        assert clean_text(word) == word, f"kata negasi '{word}' ikut terhapus"


def test_url_mention_hashtag_emoji_terhapus():
    hasil = clean_text("Cek https://kai.id @kai #promo \U0001F62D bagus")
    assert "http" not in hasil
    assert "@" not in hasil
    assert "#" not in hasil
    assert "\U0001F62D" not in hasil
    assert "bagus" in hasil


def test_angka_dan_tanda_baca_terhapus():
    hasil = clean_text("harga 100.000,00!!")
    assert "100" not in hasil
    assert "." not in hasil
    assert "," not in hasil
    assert "!" not in hasil


def test_slang_terkonversi():
    assert clean_text("gk bisa login") == "tidak_bisa login"
    assert clean_text("apk bagus") == "aplikasi bagus"
    assert clean_text("gak ada tiket") == "tidak_ada tiket"


def test_stopword_dihapus_tetapi_kata_bermakna_bertahan():
    assert clean_text("saya sangat suka aplikasi ini") == "suka aplikasi"


def test_teks_kosong_tidak_membuat_galat():
    assert clean_text("") == ""
    assert clean_text(None) == ""
    assert clean_text(float("nan")) == ""
    assert clean_to_tokens("") == []


def test_huruf_kecil():
    assert clean_text("APLIKASI BAGUS") == "aplikasi bagus"
