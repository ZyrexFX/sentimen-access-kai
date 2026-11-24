import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client.js";
import ErrorAlert from "../components/ErrorAlert.jsx";
import Loading from "../components/Loading.jsx";
import PageHeader from "../components/PageHeader.jsx";
import StatCard from "../components/StatCard.jsx";
import {
  EMPTY_VALUE,
  LABEL_COLORS,
  LABEL_ORDER,
  LABEL_TEXT,
  formatDate,
  formatDecimal,
  formatLabelSource,
  formatNumber,
  formatPercent,
} from "../utils/format.js";

export default function ModelPage() {
  const [info, setInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    api
      .get("/api/model/info")
      .then(({ data }) => {
        if (active) setInfo(data);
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
  }, [reloadKey]);

  const selectedMetrics = useMemo(() => {
    if (!info) return null;
    return info.test_metrics?.[info.model_name] || Object.values(info.test_metrics || {})[0] || null;
  }, [info]);

  const comparison = useMemo(() => {
    if (!info?.test_metrics) return [];
    return Object.entries(info.test_metrics).map(([key, metrics]) => ({
      key,
      name: metrics.model_label || key,
      accuracy: Number(metrics.accuracy || 0) * 100,
      f1_macro: Number(metrics.f1_macro || 0) * 100,
      f1_weighted: Number(metrics.f1_weighted || 0) * 100,
    }));
  }, [info]);

  return (
    <div>
      <PageHeader
        eyebrow="Evaluasi model"
        title="Informasi dan metrik model aktif"
        description="Model dipilih berdasarkan F1 makro validasi silang. Data uji dievaluasi satu kali dan tidak dipakai untuk memilih model."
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

      {error ? (
        <ErrorAlert error={error} onRetry={() => setReloadKey((value) => value + 1)} />
      ) : loading ? (
        <Loading label="Memuat informasi model…" />
      ) : info ? (
        <>
          <section className="card model-summary">
            <div className="model-summary__identity">
              <span className="eyebrow">Model terpilih</span>
              <h2>{selectedMetrics?.model_label || info.model_name}</h2>
              <p className="muted">
                Versi {info.version} · dilatih {formatDate(info.trained_at)}
              </p>
            </div>
            <div className="status-row">
              <span className={`status-chip${info.model_loaded ? " is-on" : " is-off"}`}>
                {info.model_loaded ? "Model dimuat" : "Model tidak dimuat"}
              </span>
              <span className={`status-chip${info.active_in_db ? " is-on" : " is-off"}`}>
                {info.active_in_db ? "Aktif di basis data" : "Tidak aktif di basis data"}
              </span>
              <span className={`status-chip${info.manual_labeling ? " is-on" : " is-warn"}`}>
                {info.manual_labeling ? "Label manual" : "Label turunan rating"}
              </span>
            </div>
          </section>

          <section className="stat-grid" aria-label="Metrik utama">
            <StatCard
              label="F1 makro CV"
              value={info.cv_macro_f1 === null ? EMPTY_VALUE : formatDecimal(info.cv_macro_f1, 4)}
              hint="Dasar pemilihan model"
            />
            <StatCard
              label="Akurasi uji"
              value={selectedMetrics ? formatPercent(selectedMetrics.accuracy) : EMPTY_VALUE}
              hint={`${formatNumber(selectedMetrics?.n_test || 0)} ulasan uji`}
            />
            <StatCard
              label="F1 makro uji"
              value={selectedMetrics ? formatDecimal(selectedMetrics.f1_macro, 4) : EMPTY_VALUE}
              hint="Rata-rata tiga kelas"
            />
            <StatCard
              label="F1 berbobot uji"
              value={selectedMetrics ? formatDecimal(selectedMetrics.f1_weighted, 4) : EMPTY_VALUE}
              hint="Memperhitungkan jumlah kelas"
            />
          </section>

          <section className="model-grid">
            <article className="card">
              <div className="card-heading">
                <div>
                  <h2>Metrik per kelas</h2>
                  <p className="muted">Presisi, recall, dan F1 pada data uji.</p>
                </div>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Kelas</th>
                      <th scope="col" className="numeric">Presisi</th>
                      <th scope="col" className="numeric">Recall</th>
                      <th scope="col" className="numeric">F1</th>
                      <th scope="col" className="numeric">Dukungan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedMetrics?.per_class
                      ? LABEL_ORDER.map((label) => {
                          const metrics = selectedMetrics.per_class[label];
                          if (!metrics) return null;
                          return (
                            <tr key={label}>
                              <td>
                                <span className="label-with-dot">
                                  <span
                                    className="legend-dot"
                                    style={{ backgroundColor: LABEL_COLORS[label] }}
                                    aria-hidden="true"
                                  />
                                  {LABEL_TEXT[label]}
                                </span>
                              </td>
                              <td className="numeric">{formatPercent(metrics.precision)}</td>
                              <td className="numeric">{formatPercent(metrics.recall)}</td>
                              <td className="numeric">
                                <strong>{formatDecimal(metrics.f1, 4)}</strong>
                              </td>
                              <td className="numeric">{formatNumber(metrics.support)}</td>
                            </tr>
                          );
                        })
                      : null}
                  </tbody>
                </table>
              </div>
              <p className="fine-print">
                F1 makro memberi bobot sama untuk setiap kelas. Nilai makro yang rendah
                terutama disebabkan kelas netral.
              </p>
            </article>

            <article className="card">
              <div className="card-heading">
                <div>
                  <h2>Perbandingan model</h2>
                  <p className="muted">Akurasi dan F1 ketiga kandidat pada data uji (dalam persen).</p>
                </div>
              </div>
              <div className="chart">
                <ResponsiveContainer width="100%" height={290}>
                  <BarChart data={comparison} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" vertical={false} />
                    <XAxis
                      dataKey="name"
                      tick={{ fontSize: 11, fill: "var(--muted)" }}
                      interval={0}
                      axisLine={{ stroke: "var(--line)" }}
                      tickLine={{ stroke: "var(--line)" }}
                    />
                    <YAxis
                      domain={[0, 100]}
                      tick={{ fontSize: 12, fill: "var(--muted)" }}
                      width={40}
                      axisLine={{ stroke: "var(--line)" }}
                      tickLine={{ stroke: "var(--line)" }}
                    />
                    <Tooltip
                      formatter={(value, name) => [`${formatDecimal(value, 2)}%`, name]}
                      contentStyle={{
                        borderRadius: 10,
                        borderColor: "var(--line)",
                        background: "var(--surface)",
                        color: "var(--ink)",
                      }}
                      labelStyle={{ color: "var(--muted)" }}
                      itemStyle={{ color: "var(--ink)" }}
                    />
                    <Legend wrapperStyle={{ color: "var(--ink-soft)" }} />
                    <Bar dataKey="accuracy" name="Akurasi" fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="f1_macro" name="F1 makro" fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="f1_weighted" name="F1 berbobot" fill="var(--chart-3)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </article>
          </section>

          <section className="model-grid">
            <article className="card">
              <div className="card-heading">
                <div>
                  <h2>Matriks konfusi</h2>
                  <p className="muted">Baris = label sebenarnya, kolom = prediksi.</p>
                </div>
              </div>
              <div className="table-wrap">
                <table className="data-table confusion-table">
                  <thead>
                    <tr>
                      <th scope="col">Aktual \ Prediksi</th>
                      {selectedMetrics?.confusion_matrix_labels?.map((label) => (
                        <th scope="col" key={label} className="numeric">
                          {LABEL_TEXT[label] || label}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {selectedMetrics?.confusion_matrix?.map((row, rowIndex) => {
                      const actual = selectedMetrics.confusion_matrix_labels?.[rowIndex] || rowIndex;
                      return (
                        <tr key={actual}>
                          <th scope="row">{LABEL_TEXT[actual] || actual}</th>
                          {row.map((value, columnIndex) => (
                            <td
                              key={`${actual}-${columnIndex}`}
                              className={`numeric${rowIndex === columnIndex ? " is-diagonal" : ""}`}
                            >
                              {formatNumber(value)}
                            </td>
                          ))}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="fine-print">
                Sel diagonal adalah prediksi benar. Angka nol pada kolom netral menunjukkan
                model tidak memprediksi kelas netral sama sekali pada data uji.
              </p>
            </article>

            <article className="card">
              <div className="card-heading">
                <div>
                  <h2>Data dan pelabelan</h2>
                  <p className="muted">Komposisi data yang dipakai model.</p>
                </div>
              </div>
              <dl className="detail-grid detail-grid--compact">
                <div>
                  <dt>Total berlabel</dt>
                  <dd>{formatNumber(info.dataset?.total_labeled)}</dd>
                </div>
                <div>
                  <dt>Data latih</dt>
                  <dd>{formatNumber(info.dataset?.train)}</dd>
                </div>
                <div>
                  <dt>Data uji</dt>
                  <dd>{formatNumber(info.dataset?.test)}</dd>
                </div>
                <div>
                  <dt>Sumber label</dt>
                  <dd>{formatLabelSource(info.label_source)}</dd>
                </div>
                <div>
                  <dt>Cohen's kappa</dt>
                  <dd>{info.cohen_kappa === null ? "Tidak tersedia" : formatDecimal(info.cohen_kappa, 4)}</dd>
                </div>
                <div>
                  <dt>Evaluasi uji</dt>
                  <dd>Satu kali</dd>
                </div>
              </dl>

              <div className="table-wrap">
                <table className="data-table data-table--compact">
                  <thead>
                    <tr>
                      <th scope="col">Kelas</th>
                      <th scope="col" className="numeric">Semua</th>
                      <th scope="col" className="numeric">Latih</th>
                      <th scope="col" className="numeric">Uji</th>
                    </tr>
                  </thead>
                  <tbody>
                    {LABEL_ORDER.map((label) => (
                      <tr key={label}>
                        <td>{LABEL_TEXT[label]}</td>
                        <td className="numeric">{formatNumber(info.dataset?.distribution_all?.[label])}</td>
                        <td className="numeric">{formatNumber(info.dataset?.distribution_train?.[label])}</td>
                        <td className="numeric">{formatNumber(info.dataset?.distribution_test?.[label])}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          </section>
        </>
      ) : null}
    </div>
  );
}
