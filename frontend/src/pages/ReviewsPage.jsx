import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import EmptyState from "../components/EmptyState.jsx";
import ErrorAlert from "../components/ErrorAlert.jsx";
import LabelBadge from "../components/LabelBadge.jsx";
import Loading from "../components/Loading.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Pagination from "../components/Pagination.jsx";
import {
  EMPTY_VALUE,
  LABEL_ORDER,
  LABEL_TEXT,
  formatDate,
  formatDateTime,
  formatNumber,
  formatSource,
  formatSplit,
  truncate,
} from "../utils/format.js";

const EMPTY_FILTERS = {
  q: "",
  label: "",
  rating: "",
  date_from: "",
  date_to: "",
};

export default function ReviewsPage() {
  const [form, setForm] = useState(EMPTY_FILTERS);
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setSelected(null);

    const params = { page, page_size: pageSize };
    if (filters.q.trim()) params.q = filters.q.trim();
    if (filters.label) params.label = filters.label;
    if (filters.rating) params.rating = Number(filters.rating);
    if (filters.date_from) params.date_from = filters.date_from;
    if (filters.date_to) params.date_to = filters.date_to;

    api
      .get("/api/reviews", { params })
      .then(({ data: response }) => {
        if (active) setData(response);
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
  }, [filters, page, pageSize, reloadKey]);

  function updateField(name, value) {
    setForm((current) => ({ ...current, [name]: value }));
  }

  function applyFilters(event) {
    event.preventDefault();
    setPage(1);
    setFilters({ ...form });
  }

  function resetFilters() {
    setForm(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setPage(1);
  }

  function changePageSize(event) {
    setPageSize(Number(event.target.value));
    setPage(1);
  }

  const hasFilters = Boolean(
    filters.q || filters.label || filters.rating || filters.date_from || filters.date_to,
  );

  return (
    <div>
      <PageHeader
        eyebrow="Data ulasan"
        title="Jelajahi ulasan berlabel"
        description="Cari ulasan, saring berdasarkan label, rating, atau tanggal, lalu periksa detail teks dan praprosesnya."
      />

      <form className="card filter-card" onSubmit={applyFilters}>
        <div className="filter-grid">
          <div className="field filter-grid__search">
            <label className="field__label" htmlFor="filter-q">
              Cari teks ulasan
            </label>
            <input
              id="filter-q"
              type="search"
              value={form.q}
              onChange={(event) => updateField("q", event.target.value)}
              maxLength={200}
              placeholder="Misalnya: tiket, pembayaran, jadwal"
            />
          </div>

          <div className="field">
            <label className="field__label" htmlFor="filter-label">
              Label
            </label>
            <select
              id="filter-label"
              value={form.label}
              onChange={(event) => updateField("label", event.target.value)}
            >
              <option value="">Semua label</option>
              {LABEL_ORDER.map((label) => (
                <option key={label} value={label}>
                  {LABEL_TEXT[label]}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label className="field__label" htmlFor="filter-rating">
              Rating
            </label>
            <select
              id="filter-rating"
              value={form.rating}
              onChange={(event) => updateField("rating", event.target.value)}
            >
              <option value="">Semua rating</option>
              {[5, 4, 3, 2, 1].map((rating) => (
                <option key={rating} value={rating}>
                  {rating} bintang
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label className="field__label" htmlFor="filter-date-from">
              Dari tanggal
            </label>
            <input
              id="filter-date-from"
              type="date"
              value={form.date_from}
              onChange={(event) => updateField("date_from", event.target.value)}
            />
          </div>

          <div className="field">
            <label className="field__label" htmlFor="filter-date-to">
              Sampai tanggal
            </label>
            <input
              id="filter-date-to"
              type="date"
              value={form.date_to}
              onChange={(event) => updateField("date_to", event.target.value)}
            />
          </div>
        </div>

        <div className="filter-actions">
          <button type="submit" className="button button--primary">
            Terapkan filter
          </button>
          <button
            type="button"
            className="button button--ghost"
            onClick={resetFilters}
            disabled={!hasFilters && !form.q && !form.label && !form.rating && !form.date_from && !form.date_to}
          >
            Atur ulang
          </button>
          <span className="filter-actions__note">
            Filter diterapkan ke seluruh data, bukan hanya halaman ini.
          </span>
        </div>
      </form>

      {error ? (
        <ErrorAlert error={error} onRetry={() => setReloadKey((value) => value + 1)} />
      ) : loading ? (
        <Loading label="Memuat ulasan…" />
      ) : data ? (
        <>
          <div className="results-bar">
            <span>
              <strong>{formatNumber(data.total)}</strong> ulasan cocok
              {hasFilters ? " dengan filter" : ""}
            </span>
            <label className="inline-select">
              <span>Per halaman</span>
              <select value={pageSize} onChange={changePageSize}>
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
                <table className="data-table data-table--reviews">
                  <thead>
                    <tr>
                      <th scope="col">Tanggal</th>
                      <th scope="col">Ulasan</th>
                      <th scope="col">Rating</th>
                      <th scope="col">Label</th>
                      <th scope="col">Split</th>
                      <th scope="col">Sumber</th>
                      <th scope="col"><span className="sr-only">Aksi</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((review) => {
                      const effective = review.label_manual || review.label_pred;
                      return (
                        <tr key={review.id} className={selected?.id === review.id ? "is-selected" : ""}>
                          <td className="nowrap">{formatDate(review.review_date)}</td>
                          <td className="review-cell">
                            <span title={review.content}>{truncate(review.content, 150)}</span>
                            {review.content_clean ? (
                              <small className="clean-preview" title={review.content_clean}>
                                bersih: {truncate(review.content_clean, 100)}
                              </small>
                            ) : null}
                          </td>
                          <td className="nowrap">
                            {review.rating || EMPTY_VALUE}
                          </td>
                          <td>
                            <LabelBadge label={effective} />
                            {review.label_manual && review.label_pred ? (
                              <small className="cell-note">manual</small>
                            ) : null}
                          </td>
                          <td className="nowrap">{formatSplit(review.split)}</td>
                          <td className="nowrap">{formatSource(review.source)}</td>
                          <td>
                            <button
                              type="button"
                              className="button button--ghost button--sm"
                              onClick={() => setSelected(review)}
                              aria-label={`Detail ulasan ${review.id}`}
                            >
                              Detail
                            </button>
                          </td>
                        </tr>
                      );
                    })}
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
                      <h2>Detail ulasan</h2>
                      <p className="muted">
                        {formatDateTime(selected.review_date)} · {formatSource(selected.source)} ·{" "}
                        {formatSplit(selected.split)}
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
                        <LabelBadge label={selected.label_manual || selected.label_pred} />
                        {selected.label_manual && selected.label_pred ? (
                          <span className="detail-inline">
                            manual; prediksi: <LabelBadge label={selected.label_pred} muted />
                          </span>
                        ) : null}
                      </dd>
                    </div>
                    <div>
                      <dt>Rating</dt>
                      <dd>{selected.rating ? `${selected.rating} dari 5` : "Tidak tersedia"}</dd>
                    </div>
                    <div>
                      <dt>Keyakinan prediksi</dt>
                      <dd>
                        {selected.confidence === null || selected.confidence === undefined
                          ? "Tidak tersedia"
                          : `${(selected.confidence * 100).toLocaleString("id-ID", {
                              maximumFractionDigits: 1,
                            })}%`}
                      </dd>
                    </div>
                    <div>
                      <dt>Versi aplikasi</dt>
                      <dd>{selected.app_version || "Tidak tersedia"}</dd>
                    </div>
                  </dl>

                  <div className="detail-text">
                    <h3>Teks asli</h3>
                    <p>{selected.content}</p>
                  </div>
                  <div className="detail-text">
                    <h3>Teks setelah praproses</h3>
                    <pre className="clean-text">{selected.content_clean || "Tidak tersedia"}</pre>
                  </div>
                </article>
              ) : null}
            </>
          ) : (
            <EmptyState
              title="Tidak ada ulasan yang cocok"
              description="Coba longgarkan filter atau gunakan kata kunci lain."
              action={
                <button type="button" className="button button--primary" onClick={resetFilters}>
                  Atur ulang filter
                </button>
              }
            />
          )}
        </>
      ) : null}
    </div>
  );
}
