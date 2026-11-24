import { useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, downloadCsv, getErrorMessage } from "../api/client.js";
import EmptyState from "../components/EmptyState.jsx";
import ErrorAlert from "../components/ErrorAlert.jsx";
import LabelBadge from "../components/LabelBadge.jsx";
import PageHeader from "../components/PageHeader.jsx";
import StatCard from "../components/StatCard.jsx";
import {
  EMPTY_VALUE,
  LABEL_COLORS,
  LABEL_ORDER,
  LABEL_TEXT,
  formatNumber,
  formatPercent,
  truncate,
} from "../utils/format.js";

const MAX_BYTES = 5 * 1024 * 1024;
const MAX_ROWS = 2000;

export default function BatchPage() {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showFailedOnly, setShowFailedOnly] = useState(false);
  const fileInputRef = useRef(null);

  const visibleResults = useMemo(() => {
    if (!result) return [];
    return showFailedOnly ? result.results.filter((item) => item.error) : result.results;
  }, [result, showFailedOnly]);

  function handleFileChange(event) {
    const selected = event.target.files?.[0] || null;
    setError(null);
    setResult(null);
    setShowFailedOnly(false);

    if (!selected) {
      setFile(null);
      return;
    }
    if (!selected.name.toLowerCase().endsWith(".csv")) {
      setFile(null);
      setError("Berkas harus berekstensi .csv.");
      event.target.value = "";
      return;
    }
    if (selected.size > MAX_BYTES) {
      setFile(null);
      setError("Ukuran berkas maksimal 5 MB.");
      event.target.value = "";
      return;
    }
    setFile(selected);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!file) return;
    setLoading(true);
    setError(null);
    setResult(null);

    const body = new FormData();
    body.append("file", file);

    try {
      const { data } = await api.post("/api/predict/batch", body);
      setResult(data);
      setShowFailedOnly(false);
    } catch (requestError) {
      setError(getErrorMessage(requestError, "Prediksi massal gagal diproses."));
    } finally {
      setLoading(false);
    }
  }

  function downloadResults() {
    if (!result) return;
    const stamp = new Date().toISOString().slice(0, 16).replace(/[-:T]/g, "");
    const rows = [
      ["baris", "teks", "label", "keyakinan", "error"],
      ...result.results.map((item) => [
        item.row,
        item.text,
        item.label || "",
        item.confidence === null || item.confidence === undefined ? "" : item.confidence,
        item.error || "",
      ]),
    ];
    downloadCsv(`prediksi_massal_${stamp}.csv`, rows);
  }

  function downloadTemplate() {
    downloadCsv("contoh_prediksi_massal.csv", [
      ["text"],
      ["Aplikasi mudah dipakai dan jadwal kereta jelas."],
      ["Sering gagal saat pembayaran, tiket tidak muncul."],
    ]);
  }

  function resetForm() {
    setFile(null);
    setResult(null);
    setError(null);
    setShowFailedOnly(false);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  return (
    <div>
      <PageHeader
        eyebrow="Prediksi massal"
        title="Analisis banyak ulasan sekaligus"
        description="Unggah berkas CSV dengan kolom text. Setiap baris divalidasi, diprediksi, dan disimpan ke riwayat."
        actions={<Link className="button button--ghost" to="/predictions">Buka riwayat</Link>}
      />

      <section className="batch-grid">
        <form className="card upload-card" onSubmit={handleSubmit}>
          <div>
            <h2>Unggah CSV</h2>
            <p className="muted">
              UTF-8, maksimal 5 MB dan {formatNumber(MAX_ROWS)} baris. Baris kosong dilewati.
            </p>
          </div>

          <label className="file-drop">
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              onChange={handleFileChange}
              disabled={loading}
            />
            <span className="file-drop__icon" aria-hidden="true">
              CSV
            </span>
            <strong>{file ? file.name : "Pilih berkas CSV"}</strong>
            <span className="muted">
              {file ? `${(file.size / 1024).toLocaleString("id-ID", { maximumFractionDigits: 1 })} KB` : "Klik atau seret berkas ke area ini"}
            </span>
          </label>

          {error ? <ErrorAlert message={error} /> : null}

          <div className="button-row">
            <button type="submit" className="button button--primary" disabled={!file || loading}>
              {loading ? "Memproses…" : "Mulai prediksi"}
            </button>
            <button type="button" className="button button--ghost" onClick={downloadTemplate}>
              Unduh contoh CSV
            </button>
            {file || result ? (
              <button type="button" className="button button--ghost" onClick={resetForm} disabled={loading}>
                Bersihkan
              </button>
            ) : null}
          </div>
        </form>

        <aside className="card upload-help">
          <h2>Format berkas</h2>
          <p>Baris pertama wajib berisi header. Kolom yang dibaca hanya <code>text</code>.</p>
          <pre className="csv-example">{`text
"Aplikasi mudah dipakai, jadwal jelas."
"Pembayaran sering gagal."`}</pre>
          <ul className="check-list check-list--compact">
            <li>Teks 3–1.000 karakter per baris.</li>
            <li>Baris tidak valid dicatat sebagai gagal, bukan dihentikan.</li>
            <li>Tidak perlu kolom label.</li>
          </ul>
        </aside>
      </section>

      {loading ? (
        <div className="progress-panel card" role="status">
          <span className="spinner" aria-hidden="true" />
          <div>
            <strong>Sedang memproses berkas…</strong>
            <p className="muted">Jumlah baris besar dapat memerlukan beberapa detik.</p>
          </div>
        </div>
      ) : null}

      {result ? (
        <section className="batch-result" aria-live="polite">
          <div className="card-heading">
            <div>
              <span className="eyebrow">Hasil</span>
              <h2>Prediksi selesai</h2>
              <p className="muted">
                {formatNumber(result.processed)} berhasil, {formatNumber(result.failed)} gagal dari{" "}
                {formatNumber(result.total_rows)} baris data.
              </p>
            </div>
            <div className="button-row">
              <button type="button" className="button button--primary" onClick={downloadResults}>
                Unduh hasil CSV
              </button>
            </div>
          </div>

          <div className="stat-grid">
            <StatCard label="Baris diproses" value={formatNumber(result.total_rows)} />
            <StatCard label="Berhasil" value={formatNumber(result.processed)} tone="positive" />
            <StatCard label="Gagal" value={formatNumber(result.failed)} tone={result.failed ? "negative" : "default"} />
            <StatCard
              label="Rata-rata keyakinan"
              value={result.average_confidence === null ? EMPTY_VALUE : formatPercent(result.average_confidence)}
            />
          </div>

          <div className="label-counts">
            {LABEL_ORDER.map((label) => (
              <div className="label-count" key={label}>
                <span className="label-count__dot" style={{ backgroundColor: LABEL_COLORS[label] }} />
                <span>{LABEL_TEXT[label]}</span>
                <strong>{formatNumber(result.label_counts?.[label] || 0)}</strong>
              </div>
            ))}
          </div>

          {result.results.length ? (
            <>
              <div className="results-bar">
                <span>
                  Menampilkan <strong>{formatNumber(visibleResults.length)}</strong> baris
                </span>
                {result.failed > 0 ? (
                  <label className="checkbox">
                    <input
                      type="checkbox"
                      checked={showFailedOnly}
                      onChange={(event) => setShowFailedOnly(event.target.checked)}
                    />
                    Hanya baris gagal
                  </label>
                ) : null}
              </div>

              {visibleResults.length ? (
                <div className="table-wrap card table-card">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th scope="col" className="numeric">Baris</th>
                        <th scope="col">Teks</th>
                        <th scope="col">Label</th>
                        <th scope="col" className="numeric">Keyakinan</th>
                        <th scope="col">Keterangan</th>
                      </tr>
                    </thead>
                    <tbody>
                      {visibleResults.map((item) => (
                        <tr key={`${item.row}-${item.text}`}>
                          <td className="numeric">{item.row}</td>
                          <td className="review-cell">
                            <span title={item.text}>{truncate(item.text, 150)}</span>
                          </td>
                          <td>{item.error ? <span className="badge badge--empty">{EMPTY_VALUE}</span> : <LabelBadge label={item.label} />}</td>
                          <td className="numeric">
                            {item.confidence === null || item.confidence === undefined
                              ? EMPTY_VALUE
                              : formatPercent(item.confidence)}
                          </td>
                          <td>
                            {item.error ? (
                              <span className="text-danger">{item.error}</span>
                            ) : (
                              <span className="text-success">Berhasil</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState
                  title="Tidak ada baris gagal"
                  description="Semua baris berhasil diprediksi."
                />
              )}
            </>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
