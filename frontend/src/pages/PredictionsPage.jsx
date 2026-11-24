import { useEffect, useState } from "react";
import { api, getErrorMessage } from "../api/client.js";
import EmptyState from "../components/EmptyState.jsx";
import ErrorAlert from "../components/ErrorAlert.jsx";
import LabelBadge from "../components/LabelBadge.jsx";
import Loading from "../components/Loading.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Pagination from "../components/Pagination.jsx";
import { formatDateTime, formatNumber, formatPercent, truncate } from "../utils/format.js";

export default function PredictionsPage() {
  const [data, setData] = useState(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setActionError(null);

    api
      .get("/api/predictions", { params: { page, page_size: pageSize } })
      .then(({ data: response }) => {
        if (!active) return;
        setData(response);
        setSelected((current) =>
          current ? response.items.find((item) => item.id === current.id) || null : null,
        );
      })
      .catch((requestError) => {
        if (active) setError(requestError);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [page, pageSize, reloadKey]);

  async function handleDelete(item) {
    const confirmed = window.confirm(
      `Hapus riwayat prediksi ini?\n\n"${truncate(item.input_text, 140)}"\n\nTindakan ini tidak dapat dibatalkan.`,
    );
    if (!confirmed) return;

    setDeletingId(item.id);
    setActionError(null);
    try {
      await api.delete(`/api/predictions/${item.id}`);
      if (data?.items.length === 1 && page > 1) {
        setPage((current) => current - 1);
      } else {
        setReloadKey((value) => value + 1);
      }
    } catch (requestError) {
      setActionError(getErrorMessage(requestError, "Riwayat gagal dihapus."));
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow="Riwayat"
        title="Prediksi yang pernah dijalankan"
        description="Semua prediksi tunggal dan massal disimpan tanpa identitas pengulas. Anda dapat memeriksa atau menghapus satu catatan."
        actions={
          <button
            type="button"
            className="button button--ghost"
            onClick={() => setReloadKey((value) => value + 1)}
            disabled={loading}
          >
            Muat ulang
          </button>
        }
      />

      {actionError ? <ErrorAlert message={actionError} /> : null}
      {error ? (
        <ErrorAlert error={error} onRetry={() => setReloadKey((value) => value + 1)} />
      ) : loading ? (
        <Loading label="Memuat riwayat prediksi…" />
      ) : data ? (
        <>
          <div className="results-bar">
            <span>
              <strong>{formatNumber(data.total)}</strong> catatan prediksi
            </span>
            <label className="inline-select">
              <span>Per halaman</span>
              <select
                value={pageSize}
                onChange={(event) => {
                  setPageSize(Number(event.target.value));
                  setPage(1);
                }}
              >
                {[10, 20, 50, 100].map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {data.items.length ? (
            <>
              <div className="table-wrap card table-card">
                <table className="data-table data-table--predictions">
                  <thead>
                    <tr>
                      <th scope="col">Waktu</th>
                      <th scope="col">Teks masukan</th>
                      <th scope="col">Label</th>
                      <th scope="col" className="numeric">Keyakinan</th>
                      <th scope="col">Model</th>
                      <th scope="col">Akun</th>
                      <th scope="col"><span className="sr-only">Aksi</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((item) => (
                      <tr
                        key={item.id}
                        data-prediction-id={item.id}
                        className={selected?.id === item.id ? "is-selected" : ""}
                      >
                        <td className="nowrap">{formatDateTime(item.created_at)}</td>
                        <td className="review-cell">
                          <span title={item.input_text}>{truncate(item.input_text, 120)}</span>
                        </td>
                        <td>
                          <LabelBadge label={item.label} />
                        </td>
                        <td className="numeric">{formatPercent(item.confidence)}</td>
                        <td className="nowrap">#{item.model_id}</td>
                        <td className="nowrap">
                          {item.user_id === null ? "Publik" : `Admin #${item.user_id}`}
                        </td>
                        <td>
                          <div className="row-actions">
                            <button
                              type="button"
                              className="button button--ghost button--sm"
                              onClick={() => setSelected(item)}
                              aria-label={`Detail prediksi ${item.id}`}
                            >
                              Detail
                            </button>
                            <button
                              type="button"
                              className="button button--danger button--sm"
                              onClick={() => handleDelete(item)}
                              disabled={deletingId === item.id}
                              aria-label={`Hapus prediksi ${item.id}`}
                            >
                              {deletingId === item.id ? "Menghapus…" : "Hapus"}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <Pagination
                page={data.page}
                totalPages={data.total_pages}
                total={data.total}
                onPageChange={setPage}
                busy={loading}
              />

              {selected ? (
                <article className="card review-detail" aria-live="polite">
                  <div className="card-heading">
                    <div>
                      <h2>Detail prediksi #{selected.id}</h2>
                      <p className="muted">
                        {formatDateTime(selected.created_at)} · model #{selected.model_id} ·{" "}
                        {selected.user_id === null ? "tanpa akun" : `admin #${selected.user_id}`}
                      </p>
                    </div>
                    <button
                      type="button"
                      className="button button--ghost button--sm"
                      onClick={() => setSelected(null)}
                    >
                      Tutup
                    </button>
                  </div>

                  <dl className="detail-grid">
                    <div>
                      <dt>Label</dt>
                      <dd>
                        <LabelBadge label={selected.label} />
                      </dd>
                    </div>
                    <div>
                      <dt>Keyakinan</dt>
                      <dd>{formatPercent(selected.confidence)}</dd>
                    </div>
                  </dl>

                  <div className="detail-text">
                    <h3>Teks asli</h3>
                    <p>{selected.input_text}</p>
                  </div>
                  <div className="detail-text">
                    <h3>Teks setelah praproses</h3>
                    <pre className="clean-text">{selected.clean_text || "Tidak tersedia"}</pre>
                  </div>
                </article>
              ) : null}
            </>
          ) : (
            <EmptyState
              title="Belum ada riwayat prediksi"
              description="Jalankan prediksi tunggal dari halaman Prediksi atau unggah CSV di halaman Prediksi massal."
            />
          )}
        </>
      ) : null}
    </div>
  );
}
