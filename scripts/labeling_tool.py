"""Alat bantu pelabelan manual di browser lokal (tanpa internet).

Cara pakai:
    python scripts/labeling_tool.py
    # lalu buka http://127.0.0.1:8765

Untuk labeler kedua (uji keandalan):
    python scripts/labeling_tool.py ^
      --input data/labeling/reliability_sample.csv ^
      --output data/labeling/reliability_labels.csv ^
      --port 8766

Alat ini TIDAK mengisi label sendiri. Label hanya tersimpan ketika pengguna
menekan tombol Positif/Netral/Negatif. Saran dari rating hanya ditampilkan
sebagai petunjuk.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "labeling" / "to_label.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "labeling" / "labels.csv"
VALID_LABELS = ("positif", "netral", "negatif")
FIELDNAMES = ["id", "label", "sarkasme", "labeled_at"]


class LabelStore:
    """Menyimpan label ke CSV secara atomik."""

    def __init__(self, path: Path):
        self.path = path
        self.rows: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("id"):
                    self.rows[str(row["id"])] = {
                        "id": str(row["id"]),
                        "label": row.get("label", ""),
                        "sarkasme": str(row.get("sarkasme", "0")),
                        "labeled_at": row.get("labeled_at", ""),
                    }

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
            writer.writeheader()
            for row in self.rows.values():
                writer.writerow(row)
        os.replace(temp_path, self.path)

    def set(self, item_id: str, label: str, sarkasme: int) -> None:
        self.rows[item_id] = {
            "id": item_id,
            "label": label,
            "sarkasme": str(1 if sarkasme else 0),
            "labeled_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        self._save()

    def get(self, item_id: str) -> dict | None:
        return self.rows.get(item_id)


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<style>
  :root {
    --bg: #f6f7fb; --card: #ffffff; --text: #1f2937; --muted: #6b7280;
    --border: #e5e7eb; --positif: #15803d; --netral: #6b7280; --negatif: #b91c1c;
    --accent: #1d4ed8;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text); padding: 16px; min-width: 320px;
  }
  .wrap { max-width: 820px; margin: 0 auto; }
  header { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; align-items: baseline; margin-bottom: 12px; }
  h1 { font-size: 1.15rem; margin: 0; }
  .counter { color: var(--muted); font-size: .9rem; }
  .progress { height: 8px; background: #e5e7eb; border-radius: 999px; overflow: hidden; margin-bottom: 16px; }
  .progress > div { height: 100%; width: 0; background: var(--accent); transition: width .2s; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px; box-shadow: 0 1px 4px rgba(15,23,42,.06); }
  .meta { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 14px; font-size: .85rem; color: var(--muted); }
  .chip { border: 1px solid var(--border); border-radius: 999px; padding: 2px 10px; background: #f9fafb; }
  .chip.suggest { border-color: #fcd34d; background: #fffbeb; color: #92400e; }
  .review { font-size: 1.05rem; line-height: 1.65; white-space: pre-wrap; margin: 0 0 8px; }
  .note { font-size: .8rem; color: var(--muted); margin: 0 0 18px; }
  .buttons { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .buttons button { border: 0; border-radius: 10px; padding: 14px 8px; font-size: 1rem; font-weight: 600; color: #fff; cursor: pointer; }
  .buttons button:hover { filter: brightness(1.08); }
  .positif { background: var(--positif); }
  .netral { background: var(--netral); }
  .negatif { background: var(--negatif); }
  .sarkasme { display: flex; gap: 8px; align-items: center; margin-top: 14px; font-size: .9rem; color: var(--muted); }
  .nav { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; margin-top: 16px; }
  .nav button { border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 8px 12px; cursor: pointer; color: var(--text); }
  .status { margin-top: 12px; min-height: 20px; font-size: .85rem; color: var(--muted); }
  .labeled { outline: 3px solid #93c5fd; outline-offset: 1px; }
  @media (max-width: 480px) {
    body { padding: 10px; }
    .card { padding: 14px; }
    .buttons { grid-template-columns: 1fr; }
    .buttons button { padding: 12px; }
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>__TITLE__</h1>
    <div class="counter" id="counter"></div>
  </header>
  <div class="progress"><div id="bar"></div></div>

  <main class="card">
    <div class="meta">
      <span class="chip" id="rating"></span>
      <span class="chip suggest" id="suggest"></span>
      <span class="chip" id="position"></span>
    </div>
    <p class="review" id="review"></p>
    <p class="note" id="note">Label ditentukan oleh isi teks, bukan rating. Saran dari rating hanya petunjuk.
      Tandai sarkasme bila maksud ulasan berlawanan dengan kata-katanya.</p>

    <div class="buttons">
      <button class="positif" data-label="positif">Positif <span style="opacity:.75">(1)</span></button>
      <button class="netral" data-label="netral">Netral <span style="opacity:.75">(2)</span></button>
      <button class="negatif" data-label="negatif">Negatif <span style="opacity:.75">(3)</span></button>
    </div>

    <label class="sarkasme">
      <input type="checkbox" id="sarkasme"> Tandai sebagai sarkasme
    </label>

    <div class="nav">
      <button id="prev">&larr; Sebelumnya</button>
      <button id="skip">Lewati</button>
      <button id="unlabeled">Ke yang belum dilabeli</button>
      <button id="next">Berikutnya &rarr;</button>
    </div>
    <div class="status" id="status"></div>
  </main>
</div>

<script>
  const ITEMS = __ITEMS__;
  const INITIAL_LABELS = __LABELS__;
  const BLIND = __BLIND__;
  const NOTE = __NOTE__;
  const labels = Object.assign({}, INITIAL_LABELS);
  let index = 0;

  const $ = (id) => document.getElementById(id);

  function firstUnlabeled(start = 0) {
    for (let i = start; i < ITEMS.length; i++) {
      if (!labels[ITEMS[i].id]) return i;
    }
    for (let i = 0; i < start; i++) {
      if (!labels[ITEMS[i].id]) return i;
    }
    return -1;
  }

  function updateProgress() {
    const done = ITEMS.filter((item) => labels[item.id]).length;
    $("counter").textContent = `${done} / ${ITEMS.length} terlabeli`;
    $("bar").style.width = ITEMS.length ? `${(done / ITEMS.length) * 100}%` : "0%";
  }

  function render() {
    const item = ITEMS[index];
    const saved = labels[item.id];
    $("review").textContent = item.content;
    $("rating").textContent = `Rating: ${item.rating ?? "-"} / 5`;
    $("suggest").textContent = `Saran rating: ${item.suggested_label || "-"}`;
    $("rating").style.display = BLIND ? "none" : "";
    $("suggest").style.display = BLIND ? "none" : "";
    $("note").textContent = NOTE
      ? NOTE
      : (BLIND
        ? "Label ditentukan oleh isi teks. Rating disembunyikan agar tidak memengaruhi penilaian. Tandai sarkasme bila maksud ulasan berlawanan dengan kata-katanya."
        : "Label ditentukan oleh isi teks, bukan rating. Saran dari rating hanya petunjuk. Tandai sarkasme bila maksud ulasan berlawanan dengan kata-katanya.");
    $("position").textContent = `${index + 1} dari ${ITEMS.length}`;
    $("sarkasme").checked = saved ? String(saved.sarkasme) === "1" : false;
    document.querySelectorAll(".buttons button").forEach((button) => {
      button.classList.toggle("labeled", saved && button.dataset.label === saved.label);
    });
    $("status").textContent = saved
      ? `Sudah dilabeli: ${saved.label}${String(saved.sarkasme) === "1" ? " (sarkasme)" : ""}.`
      : "Belum dilabeli.";
    updateProgress();
  }

  async function save(label) {
    const item = ITEMS[index];
    const sarkasme = $("sarkasme").checked ? 1 : 0;
    $("status").textContent = "Menyimpan...";
    try {
      const response = await fetch("/api/label", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: item.id, label: label, sarkasme: sarkasme }),
      });
      if (!response.ok) throw new Error("HTTP " + response.status);
      labels[item.id] = { label: label, sarkasme: sarkasme };
      $("status").textContent = `Tersimpan: ${label}.`;
      updateProgress();
      const next = firstUnlabeled(index + 1);
      if (next !== -1 && next !== index) {
        setTimeout(() => { index = next; render(); }, 180);
      } else {
        render();
      }
    } catch (error) {
      $("status").textContent = "Gagal menyimpan: " + error.message;
    }
  }

  function move(step) {
    index = (index + step + ITEMS.length) % ITEMS.length;
    render();
  }

  document.querySelectorAll(".buttons button").forEach((button) => {
    button.addEventListener("click", () => save(button.dataset.label));
  });
  $("prev").addEventListener("click", () => move(-1));
  $("next").addEventListener("click", () => move(1));
  $("skip").addEventListener("click", () => move(1));
  $("unlabeled").addEventListener("click", () => {
    const next = firstUnlabeled(0);
    if (next === -1) {
      $("status").textContent = "Semua ulasan sudah dilabeli.";
    } else {
      index = next;
      render();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.target.matches("input, textarea")) return;
    if (event.key === "1") save("positif");
    else if (event.key === "2") save("netral");
    else if (event.key === "3") save("negatif");
    else if (event.key === "ArrowLeft") move(-1);
    else if (event.key === "ArrowRight") move(1);
  });

  const start = firstUnlabeled(0);
  index = start === -1 ? 0 : start;
  render();
</script>
</body>
</html>
"""


def load_items(path: Path) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"Berkas input tidak ditemukan: {path}")
    df = pd.read_csv(path, dtype=str).fillna("")
    required = {"id", "content", "rating", "suggested_label"}
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"Kolom wajib tidak ada: {', '.join(sorted(missing))}")
    return df.to_dict("records")


def render_html(
    title: str,
    items: list[dict],
    labels: dict[str, dict],
    blind: bool = False,
    note: str = "",
) -> str:
    items_json = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    labels_json = json.dumps(labels, ensure_ascii=False).replace("</", "<\\/")
    note_json = json.dumps(note, ensure_ascii=False).replace("</", "<\\/")
    return (
        HTML_TEMPLATE.replace("__TITLE__", title)
        .replace("__ITEMS__", items_json)
        .replace("__LABELS__", labels_json)
        .replace("__BLIND__", "true" if blind else "false")
        .replace("__NOTE__", note_json)
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Alat pelabelan manual berbasis browser lokal.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="CSV sampel yang akan dilabeli.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="CSV tempat label disimpan.")
    parser.add_argument("--port", type=int, default=8765, help="Port server lokal (default 8765).")
    parser.add_argument("--title", default="Pelabelan Ulasan Access by KAI", help="Judul halaman.")
    parser.add_argument("--no-browser", action="store_true", help="Jangan buka browser otomatis.")
    parser.add_argument(
        "--blind",
        action="store_true",
        help="Sembunyikan rating dan saran rating agar label murni dari teks.",
    )
    parser.add_argument(
        "--note",
        default="",
        help="Teks petunjuk khusus yang ditampilkan di halaman pelabelan.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    items = load_items(args.input)
    store = LabelStore(args.output)
    html = render_html(args.title, items, store.rows, blind=args.blind, note=args.note)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, content: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):  # noqa: N802 (nama method bawaan http.server)
            if self.path in ("/", "/index.html"):
                self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
            elif self.path == "/api/state":
                payload = {
                    "total": len(items),
                    "labeled": len(store.rows),
                    "output": str(args.output),
                }
                self._send(200, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            else:
                self._send(404, b'{"detail":"Tidak ditemukan"}', "application/json; charset=utf-8")

        def do_POST(self):  # noqa: N802
            if self.path != "/api/label":
                self._send(404, b'{"detail":"Tidak ditemukan"}', "application/json; charset=utf-8")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                data = json.loads(self.rfile.read(length).decode("utf-8"))
                item_id = str(data.get("id", ""))
                label = str(data.get("label", "")).lower()
                sarkasme = 1 if data.get("sarkasme") else 0
                if not item_id or label not in VALID_LABELS:
                    raise ValueError("id atau label tidak valid")
                store.set(item_id, label, sarkasme)
                payload = {"ok": True, "labeled": len(store.rows), "total": len(items)}
                self._send(200, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")
            except Exception as exc:
                payload = {"detail": f"Gagal menyimpan label: {exc}"}
                self._send(400, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def log_message(self, fmt, *log_args):
            print(f"[{self.log_date_time_string()}] {fmt % log_args}")

    server = None
    port = args.port
    for candidate in range(args.port, args.port + 10):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), Handler)
            port = candidate
            break
        except OSError:
            continue
    if server is None:
        raise SystemExit("Tidak ada port yang bisa dipakai (8765-8774).")

    url = f"http://127.0.0.1:{port}/"
    print(f"Alat pelabelan berjalan di {url}")
    print(f"Input  : {args.input}")
    print(f"Output : {args.output}")
    print(f"Sudah dilabeli: {len(store.rows)} / {len(items)}")
    print("Tekan Ctrl+C untuk berhenti. Label tersimpan otomatis setiap kali Anda menekan tombol.")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
