"""Generate the ERD image for the MySQL schema (db/ERD.png).

The diagram is derived from db/schema.sql. It is intentionally simple: four
entities, their important columns, keys, and the three foreign-key relations.
Run from the repository root:

    python db/generate_erd.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUTPUT = Path(__file__).resolve().parent / "ERD.png"

ENTITIES: dict[str, dict[str, object]] = {
    "users": {
        "x": 0.7,
        "y": 7.9,
        "columns": [
            ("id", "INT PK"),
            ("username", "VARCHAR(50) UQ"),
            ("password_hash", "VARCHAR(255)"),
            ("role", "ENUM(admin,user)"),
            ("created_at", "DATETIME"),
        ],
    },
    "models": {
        "x": 8.5,
        "y": 7.4,
        "columns": [
            ("id", "INT PK"),
            ("name", "VARCHAR(100)"),
            ("version", "VARCHAR(30)"),
            ("file_path", "VARCHAR(255)"),
            ("metrics_json", "JSON"),
            ("is_active", "TINYINT(1)"),
            ("created_at", "DATETIME"),
        ],
        "note": "UQ(name, version)",
    },
    "reviews": {
        "x": 0.7,
        "y": 0.9,
        "columns": [
            ("id", "INT PK"),
            ("source", "ENUM(gplay,appstore)"),
            ("source_review_id", "VARCHAR(100) UQ"),
            ("content", "TEXT"),
            ("content_clean", "TEXT"),
            ("rating", "TINYINT (1-5)"),
            ("review_date", "DATETIME"),
            ("app_version", "VARCHAR(30)"),
            ("label_manual", "ENUM(3 kelas)"),
            ("label_pred", "ENUM(3 kelas)"),
            ("confidence", "FLOAT (0-1)"),
            ("model_id", "INT FK"),
            ("split", "ENUM(train,test,none)"),
        ],
        "note": "CHECK rating, confidence",
    },
    "predictions": {
        "x": 8.5,
        "y": 2.4,
        "columns": [
            ("id", "INT PK"),
            ("user_id", "INT FK NULL"),
            ("input_text", "TEXT"),
            ("clean_text", "TEXT"),
            ("label", "ENUM(3 kelas)"),
            ("confidence", "FLOAT (0-1)"),
            ("model_id", "INT FK"),
            ("created_at", "DATETIME"),
        ],
        "note": "CHECK confidence",
    },
}

BOX_WIDTH = 4.6
ROW_HEIGHT = 0.34
HEADER_HEIGHT = 0.52


def draw_entity(ax: plt.Axes, name: str, spec: dict[str, object]) -> tuple[float, float, float, float]:
    x = float(spec["x"])
    y = float(spec["y"])
    columns: list[tuple[str, str]] = spec["columns"]  # type: ignore[assignment]
    note = spec.get("note")

    height = HEADER_HEIGHT + ROW_HEIGHT * len(columns) + (0.3 if note else 0.12)

    box = FancyBboxPatch(
        (x, y),
        BOX_WIDTH,
        height,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.4,
        edgecolor="#1f3b57",
        facecolor="#f7fafc",
        zorder=2,
    )
    ax.add_patch(box)

    header = FancyBboxPatch(
        (x, y + height - HEADER_HEIGHT),
        BOX_WIDTH,
        HEADER_HEIGHT,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=0,
        facecolor="#1f3b57",
        zorder=3,
    )
    ax.add_patch(header)

    ax.text(
        x + BOX_WIDTH / 2,
        y + height - HEADER_HEIGHT / 2,
        name,
        ha="center",
        va="center",
        color="white",
        fontsize=12,
        fontweight="bold",
        zorder=4,
    )

    top = y + height - HEADER_HEIGHT
    for index, (column, detail) in enumerate(columns):
        row_top = top - index * ROW_HEIGHT
        if index % 2 == 0:
            band = plt.Rectangle(
                (x + 0.04, row_top - ROW_HEIGHT),
                BOX_WIDTH - 0.08,
                ROW_HEIGHT,
                facecolor="#e9eff5",
                edgecolor="none",
                zorder=3,
            )
            ax.add_patch(band)
        ax.text(
            x + 0.16,
            row_top - ROW_HEIGHT / 2,
            column,
            ha="left",
            va="center",
            fontsize=8.2,
            color="#1b1f23",
            zorder=4,
        )
        ax.text(
            x + BOX_WIDTH - 0.16,
            row_top - ROW_HEIGHT / 2,
            detail,
            ha="right",
            va="center",
            fontsize=7.2,
            color="#4a5568",
            zorder=4,
        )

    if note:
        ax.text(
            x + 0.16,
            y + 0.14,
            str(note),
            ha="left",
            va="center",
            fontsize=7.2,
            color="#8a4b08",
            style="italic",
            zorder=4,
        )

    return x, y, BOX_WIDTH, height


def connect(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    label: str,
    rad: float = 0.0,
    label_offset: tuple[float, float] = (0.0, 0.12),
    align: str = "center",
) -> None:
    arrow = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=13,
        linewidth=1.3,
        color="#2c5282",
        connectionstyle=f"arc3,rad={rad}",
        zorder=1,
    )
    ax.add_patch(arrow)
    mid_x = (start[0] + end[0]) / 2 + label_offset[0]
    mid_y = (start[1] + end[1]) / 2 + label_offset[1]
    ax.text(
        mid_x,
        mid_y,
        label,
        ha=align,
        va="bottom",
        fontsize=7.4,
        color="#2c5282",
        bbox={"boxstyle": "round,pad=0.15", "facecolor": "white", "edgecolor": "none"},
        zorder=5,
    )


def main() -> None:
    fig, ax = plt.subplots(figsize=(14, 11.4), dpi=150)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 12.2)
    ax.axis("off")

    ax.text(
        7.0,
        11.85,
        "ERD — Sistem Analisis Sentimen Ulasan Access by KAI",
        ha="center",
        va="center",
        fontsize=15,
        fontweight="bold",
        color="#1f3b57",
    )
    ax.text(
        7.0,
        11.52,
        "MySQL 8.0 · utf8mb4_unicode_ci · 4 tabel",
        ha="center",
        va="center",
        fontsize=9,
        color="#4a5568",
    )

    boxes = {name: draw_entity(ax, name, spec) for name, spec in ENTITIES.items()}

    rx, ry, rw, rh = boxes["reviews"]
    mx, my, mw, mh = boxes["models"]
    px, py, pw, ph = boxes["predictions"]
    ux, uy, uw, uh = boxes["users"]

    # reviews.model_id -> models.id (diagonal, kurva ke atas)
    connect(
        ax,
        (rx + rw, ry + rh - 2.2),
        (mx, my + 0.9),
        "model_id → id",
        rad=-0.16,
        label_offset=(0.25, 0.30),
    )

    # predictions.user_id -> users.id (diagonal, kurva ke bawah)
    connect(
        ax,
        (px, py + ph - 1.1),
        (ux + uw, uy + 0.35),
        "user_id → id",
        rad=0.16,
        label_offset=(-0.15, -0.45),
    )

    # predictions.model_id -> models.id (sisi kanan)
    connect(
        ax,
        (px + pw, py + ph - 0.35),
        (mx + mw, my + 0.35),
        "model_id → id",
        rad=0.0,
        label_offset=(0.0, 0.0),
        align="left",
    )

    ax.text(
        7.0,
        0.28,
        "Garis = foreign key. Label disimpan sebagai ENUM tiga kelas. "
        "Tidak ada identitas pengulas yang disimpan.",
        ha="center",
        va="center",
        fontsize=8.4,
        color="#4a5568",
    )

    fig.savefig(OUTPUT, bbox_inches="tight", facecolor="white")
    print(f"ERD ditulis ke {OUTPUT}")


if __name__ == "__main__":
    main()
