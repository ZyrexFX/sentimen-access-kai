-- Skema basis data Sistem Analisis Sentimen Ulasan Access by KAI
-- Target: MySQL 8.0.16+ (CHECK constraint ditegakkan sejak 8.0.16)
-- Jalankan: mysql -u root -p --default-character-set=utf8mb4 < db\schema.sql
--
-- Skema ini adalah sumber kebenaran untuk basis data. Model ORM di
-- backend/app/models.py dibuat konsisten dengan berkas ini (nama tabel,
-- kolom, enum, indeks, dan CHECK). Skrip ini idempoten: tabel yang sudah ada
-- tidak dibuat ulang dan data tidak dihapus.

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS sentimen_kai
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE sentimen_kai;

-- ---------------------------------------------------------------------------
-- users: akun admin/pengguna. Kata sandi selalu berupa hash bcrypt.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id            INT          NOT NULL AUTO_INCREMENT,
    username      VARCHAR(50)  NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('admin', 'user') NOT NULL DEFAULT 'user',
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_username (username)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COLLATE = utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------------
-- models: registri versi model. Hanya satu baris yang boleh is_active = 1
-- (dijaga oleh aplikasi, bukan oleh constraint, agar mudah dirotasi).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS models (
    id           INT          NOT NULL AUTO_INCREMENT,
    name         VARCHAR(100) NOT NULL,
    version      VARCHAR(30)  NOT NULL,
    file_path    VARCHAR(255) NOT NULL,
    metrics_json JSON         NULL,
    is_active    TINYINT(1)   NOT NULL DEFAULT 0,
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_models_name_version (name, version)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COLLATE = utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------------
-- reviews: ulasan yang sudah dibersihkan dan diberi label.
-- Catatan etika: tidak ada nama pengguna, foto profil, atau pengenal pribadi.
-- source_review_id adalah id ulasan dari Google Play, bukan identitas pengulas.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reviews (
    id               INT          NOT NULL AUTO_INCREMENT,
    source           ENUM('gplay', 'appstore') NOT NULL DEFAULT 'gplay',
    source_review_id VARCHAR(100) NOT NULL,
    content          TEXT         NOT NULL,
    content_clean    TEXT         NULL,
    rating           TINYINT      NULL,
    review_date      DATETIME     NULL,
    app_version      VARCHAR(30)  NULL,
    label_manual     ENUM('positif', 'netral', 'negatif') NULL,
    label_pred       ENUM('positif', 'netral', 'negatif') NULL,
    confidence       FLOAT        NULL,
    model_id         INT          NULL,
    split            ENUM('train', 'test', 'none') NOT NULL DEFAULT 'none',
    PRIMARY KEY (id),
    UNIQUE KEY uq_reviews_source_review_id (source_review_id),
    KEY idx_reviews_date (review_date),
    KEY idx_reviews_pred (label_pred),
    CONSTRAINT fk_reviews_model
        FOREIGN KEY (model_id) REFERENCES models (id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT chk_reviews_rating
        CHECK (rating IS NULL OR (rating BETWEEN 1 AND 5)),
    CONSTRAINT chk_reviews_confidence
        CHECK (confidence IS NULL OR (confidence BETWEEN 0 AND 1))
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COLLATE = utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------------
-- predictions: riwayat prediksi dari API. user_id NULL berarti prediksi
-- publik (tanpa login); tidak ada identitas pengulas yang disimpan.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS predictions (
    id          INT        NOT NULL AUTO_INCREMENT,
    user_id     INT        NULL,
    input_text  TEXT       NOT NULL,
    clean_text  TEXT       NULL,
    label       ENUM('positif', 'netral', 'negatif') NOT NULL,
    confidence  FLOAT      NOT NULL,
    model_id    INT        NOT NULL,
    created_at  DATETIME   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_predictions_created (created_at),
    CONSTRAINT fk_predictions_user
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_predictions_model
        FOREIGN KEY (model_id) REFERENCES models (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_predictions_confidence
        CHECK (confidence BETWEEN 0 AND 1)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COLLATE = utf8mb4_unicode_ci;
