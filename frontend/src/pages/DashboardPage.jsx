import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Cell,
  Label,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client.js";
import ErrorAlert from "../components/ErrorAlert.jsx";
import LabelBadge from "../components/LabelBadge.jsx";
import Loading from "../components/Loading.jsx";
import PageHeader from "../components/PageHeader.jsx";
import StatCard from "../components/StatCard.jsx";
import {
  EMPTY_VALUE,
  LABEL_COLORS,
  LABEL_ORDER,
  LABEL_TEXT,
  formatDecimal,
  formatMonth,
  formatNumber,
  formatPercentValue,
} from "../utils/format.js";

const TOP_WORD_OPTIONS = ["negatif", "positif", "netral"];

const TONE_BY_LABEL = {
  positif: "positive",
  netral: "neutral",
  negatif: "negative",
};

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [trend, setTrend] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [topLabel, setTopLabel] = useState("negatif");
  const [topWords, setTopWords] = useState(null);
  const [topLoading, setTopLoading] = useState(true);
  const [topError, setTopError] = useState(null);
  const [topReloadKey, setTopReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([api.get("/api/stats/summary"), api.get("/api/stats/trend", { params: { granularity: "month" } })])
      .then(([summaryResponse, trendResponse]) => {
        if (!active) return;
        setSummary(summaryResponse.data);
        setTrend(trendResponse.data);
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

  useEffect(() => {
    let active = true;
    setTopLoading(true);
    setTopError(null);

    api
      .get("/api/stats/top-words", { params: { label: topLabel, n: 12 } })
      .then(({ data }) => {
        if (active) setTopWords(data);
      })
      .catch((requestError) => {
        if (active) setTopError(requestError);
      })
      .finally(() => {
        if (active) setTopLoading(false);
      });

    return () => {
      active = false;
    };
  }, [topLabel, topReloadKey]);

  const pieData = useMemo(
    () =>
      LABEL_ORDER.map((label) => ({
        name: label,
        label: LABEL_TEXT[label],
        value: summary?.label_counts?.[label] || 0,
        percentage: summary?.label_percentages?.[label] || 0,
      })),
    [summary],
  );

  const trendData = useMemo(
    () =>
      (trend?.points || []).map((point) => ({
        ...point,
        periodLabel: formatMonth(point.period),
      })),
    [trend],
  );

  const dominant = useMemo(() => {
    if (!summary) return null;
    return LABEL_ORDER.reduce(
      (best, label) =>
        (summary.label_counts?.[label] || 0) > (summary.label_counts?.[best] || 0) ? label : best,
      LABEL_ORDER[0],
    );
  }, [summary]);

  const labeledTotal = useMemo(
    () => LABEL_ORDER.reduce((total, label) => total + (summary?.label_counts?.[label] || 0), 0),
    [summary],
  );

  const maxWordCount = Math.max(1, ...(topWords?.words || []).map((word) => word.count));

  return (
    <div>
      <PageHeader
        eyebrow="Dashboard"
        title="Ringkasan sentimen ulasan"
        description="Distribusi label, tren bulanan, dan kata yang sering muncul pada ulasan Access by KAI."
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
        <Loading label="Memuat statistik…" />
      ) : (
        <>
          <section className="stat-grid" aria-label="Statistik utama">
            <StatCard
              label="Total ulasan"
              value={formatNumber(summary.total_reviews)}
              hint={`${formatNumber(labeledTotal)} memiliki label`}
            />
            <StatCard
              label="Rata-rata rating"
              value={summary.average_rating === null ? EMPTY_VALUE : formatDecimal(summary.average_rating, 2)}
              hint="Skala 1–5 bintang"
            />
            <StatCard
              label="Sentimen dominan"
              value={<LabelBadge label={dominant} />}
              hint={`${formatPercentValue(summary.label_percentages?.[dominant] || 0)} dari ulasan berlabel`}
              tone={dominant ? TONE_BY_LABEL[dominant] : "default"}
            />
            <StatCard
              label="Kelas netral"
              value={formatNumber(summary.label_counts?.netral || 0)}
              hint={`${formatPercentValue(summary.label_percentages?.netral || 0)} dari ulasan berlabel`}
              tone="neutral"
            />
          </section>

          <section className="dashboard-grid">
            <article className="card chart-card">
              <div className="card-heading">
                <div>
                  <h2>Distribusi label</h2>
                  <p className="muted">Label manual dipakai lebih dulu, lalu label prediksi.</p>
                </div>
              </div>
              <div className="chart chart--pie">
                <ResponsiveContainer width="100%" height={280}>
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      nameKey="label"
                      innerRadius={62}
                      outerRadius={104}
                      paddingAngle={2}
                      stroke="var(--surface)"
                      strokeWidth={2}
                    >
                      {pieData.map((entry) => (
                        <Cell key={entry.name} fill={LABEL_COLORS[entry.name]} />
                      ))}
                      <Label
                        position="center"
                        content={({ viewBox }) =>
                          viewBox ? (
                            <g>
                              <text
                                x={viewBox.cx}
                                y={viewBox.cy - 4}
                                textAnchor="middle"
                                fill="var(--ink)"
                                fontSize="21"
                                fontWeight="700"
                              >
                                {formatNumber(labeledTotal)}
                              </text>
                              <text
                                x={viewBox.cx}
                                y={viewBox.cy + 16}
                                textAnchor="middle"
                                fill="var(--muted)"
                                fontSize="12"
                              >
                                ulasan berlabel
                              </text>
                            </g>
                          ) : null
                        }
                      />
                    </Pie>
                    <Tooltip
                      formatter={(value, name) => [formatNumber(value), name]}
                      contentStyle={{
                        borderRadius: 10,
                        borderColor: "var(--line)",
                        background: "var(--surface)",
                        color: "var(--ink)",
                      }}
                      labelStyle={{ color: "var(--muted)" }}
                      itemStyle={{ color: "var(--ink)" }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <ul className="legend-table">
                {pieData.map((entry) => (
                  <li key={entry.name}>
                    <span className="legend-table__name">
                      <span
                        className="legend-dot"
                        style={{ backgroundColor: LABEL_COLORS[entry.name] }}
                        aria-hidden="true"
                      />
                      {LABEL_TEXT[entry.name]}
                    </span>
                    <span>{formatNumber(entry.value)}</span>
                    <strong>{formatPercentValue(entry.percentage)}</strong>
                  </li>
                ))}
              </ul>
            </article>

            <article className="card chart-card">
              <div className="card-heading">
                <div>
                  <h2>Kata terbanyak</h2>
                  <p className="muted">Setelah praproses, per label.</p>
                </div>
              </div>

              <div className="segmented" role="group" aria-label="Pilih label untuk kata terbanyak">
                {TOP_WORD_OPTIONS.map((label) => (
                  <button
                    key={label}
                    type="button"
                    className={`segmented__button${topLabel === label ? " is-active" : ""}`}
                    aria-pressed={topLabel === label}
                    onClick={() => setTopLabel(label)}
                  >
                    {LABEL_TEXT[label]}
                  </button>
                ))}
              </div>

              {topError ? (
                <ErrorAlert
                  error={topError}
                  onRetry={() => setTopReloadKey((value) => value + 1)}
                />
              ) : topLoading ? (
                <Loading label="Memuat kata…" inline />
              ) : topWords?.words?.length ? (
                <>
                  <p className="fine-print">
                    Dari {formatNumber(topWords.total_reviews)} ulasan berlabel{" "}
                    {LABEL_TEXT[topWords.label].toLowerCase()}.
                  </p>
                  <ol className="word-list">
                    {topWords.words.map((word, index) => (
                      <li key={word.word}>
                        <span className="word-list__rank">{index + 1}</span>
                        <span className="word-list__word">{word.word}</span>
                        <span className="word-list__bar" aria-hidden="true">
                          <span style={{ width: `${(word.count / maxWordCount) * 100}%` }} />
                        </span>
                        <strong>{formatNumber(word.count)}</strong>
                      </li>
                    ))}
                  </ol>
                </>
              ) : (
                <p className="muted">Belum ada kata yang dapat ditampilkan.</p>
              )}
            </article>
          </section>

          <article className="card chart-card chart-card--wide">
            <div className="card-heading">
              <div>
                <h2>Tren sentimen per bulan</h2>
                <p className="muted">Jumlah ulasan berdasarkan bulan ulasan dipublikasikan.</p>
              </div>
              <span className="tag">{formatNumber(trendData.length)} periode</span>
            </div>

            {trendData.length ? (
              <div className="chart chart--trend">
                <ResponsiveContainer width="100%" height={320}>
                  <LineChart data={trendData} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" />
                    <XAxis
                      dataKey="periodLabel"
                      tick={{ fontSize: 12, fill: "var(--muted)" }}
                      interval="preserveStartEnd"
                      axisLine={{ stroke: "var(--line)" }}
                      tickLine={{ stroke: "var(--line)" }}
                    />
                    <YAxis
                      tick={{ fontSize: 12, fill: "var(--muted)" }}
                      allowDecimals={false}
                      width={44}
                      axisLine={{ stroke: "var(--line)" }}
                      tickLine={{ stroke: "var(--line)" }}
                    />
                    <Tooltip
                      labelFormatter={(label) => `Periode ${label}`}
                      formatter={(value, name) => [formatNumber(value), LABEL_TEXT[name] || name]}
                      contentStyle={{
                        borderRadius: 10,
                        borderColor: "var(--line)",
                        background: "var(--surface)",
                        color: "var(--ink)",
                      }}
                      labelStyle={{ color: "var(--muted)" }}
                      itemStyle={{ color: "var(--ink)" }}
                    />
                    <Legend
                      formatter={(value) => LABEL_TEXT[value] || value}
                      iconType="plainline"
                      wrapperStyle={{ color: "var(--ink-soft)" }}
                    />
                    {LABEL_ORDER.map((label) => (
                      <Line
                        key={label}
                        type="monotone"
                        dataKey={label}
                        stroke={LABEL_COLORS[label]}
                        strokeWidth={2}
                        dot={false}
                        activeDot={{ r: 4 }}
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="muted">Belum ada ulasan bertanggal untuk dihitung trennya.</p>
            )}
          </article>

          <article className="card">
            <div className="card-heading">
              <div>
                <h2>Rincian distribusi</h2>
                <p className="muted">
                  Persentase dihitung dari {formatNumber(labeledTotal)} ulasan yang memiliki label.
                </p>
              </div>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Label</th>
                    <th scope="col" className="numeric">Jumlah</th>
                    <th scope="col" className="numeric">Persentase</th>
                    <th scope="col">Proporsi</th>
                  </tr>
                </thead>
                <tbody>
                  {pieData.map((entry) => (
                    <tr key={entry.name}>
                      <td>
                        <LabelBadge label={entry.name} />
                      </td>
                      <td className="numeric">{formatNumber(entry.value)}</td>
                      <td className="numeric">{formatPercentValue(entry.percentage)}</td>
                      <td>
                        <span className="inline-bar" aria-hidden="true">
                          <span
                            style={{
                              width: `${Math.min(100, entry.percentage)}%`,
                              backgroundColor: LABEL_COLORS[entry.name],
                            }}
                          />
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="fine-print">
              Kelas netral jauh lebih sedikit daripada dua kelas lain. Hal ini memengaruhi
              kemampuan model mengenali sentimen netral pada halaman evaluasi model.
            </p>
          </article>
        </>
      )}
    </div>
  );
}
