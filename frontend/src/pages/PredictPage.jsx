import { useState } from "react";
import { api, getErrorMessage } from "../api/client.js";
import ErrorAlert from "../components/ErrorAlert.jsx";
import LabelBadge from "../components/LabelBadge.jsx";
import ProbabilityBars from "../components/ProbabilityBars.jsx";
import { EMPTY_VALUE, formatPercent } from "../utils/format.js";

const MIN_LENGTH = 3;
const MAX_LENGTH = 1000;

const examples = [
  {
    title: "Positif",
    text: "Aplikasi mudah dipakai, jadwal kereta jelas, dan pembayaran tiket cepat.",
  },
  {
    title: "Campuran",
    text: "Aplikasinya biasa saja, fiturnya cukup tetapi tampilan sering membingungkan.",
  },
  {
    title: "Negatif",
    text: "Sering gagal saat bayar dan tiket tidak muncul, sangat mengecewakan.",
  },
];

export default function PredictPage() {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const trimmed = text.trim();
  const length = trimmed.length;
  const canSubmit = length >= MIN_LENGTH && length <= MAX_LENGTH && !loading;

  async function handleSubmit(event) {
    event.preventDefault();
    if (!canSubmit) return;
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.post("/api/predict", { text: trimmed });
      setResult(data);
    } catch (requestError) {
      setResult(null);
      setError(getErrorMessage(requestError, "Prediksi gagal diproses."));
    } finally {
      setLoading(false);
    }
  }

  function useExample(exampleText) {
    setText(exampleText);
    setResult(null);
    setError(null);
  }

  return (
    <div className="predict-page">
      <section className="hero">
        <div className="hero__content">
          <span className="eyebrow">Demo publik</span>
          <h1>Pahami sentimen ulasan Access by KAI</h1>
          <p>
            Masukkan satu ulasan berbahasa Indonesia. Model akan mengklasifikasikannya
            menjadi <strong>positif</strong>, <strong>netral</strong>, atau{" "}
            <strong>negatif</strong> beserta tingkat keyakinannya.
          </p>
          <div className="hero__meta">
            <span>TF-IDF + LinearSVC</span>
            <span>Maks. 1.000 karakter</span>
          </div>
        </div>

        <form className="card predict-form" onSubmit={handleSubmit}>
          <label className="field">
            <span className="field__label">Teks ulasan</span>
            <textarea
              value={text}
              onChange={(event) => {
                setText(event.target.value);
                setResult(null);
                setError(null);
              }}
              rows={6}
              maxLength={MAX_LENGTH + 100}
              placeholder="Contoh: Aplikasinya mudah dipakai dan jadwal kereta jelas."
              aria-describedby="predict-help"
            />
          </label>

          <div className="field-row field-row--between">
            <span id="predict-help" className="field__help">
              Minimal {MIN_LENGTH} karakter.
            </span>
            <span
              className={`character-count${length > MAX_LENGTH ? " is-over" : ""}`}
              aria-live="polite"
            >
              {length.toLocaleString("id-ID")} / {MAX_LENGTH.toLocaleString("id-ID")}
            </span>
          </div>

          {length > 0 && length < MIN_LENGTH ? (
            <p className="field__error">Teks minimal {MIN_LENGTH} karakter.</p>
          ) : null}
          {length > MAX_LENGTH ? (
            <p className="field__error">Teks maksimal {MAX_LENGTH.toLocaleString("id-ID")} karakter.</p>
          ) : null}

          {error ? <ErrorAlert message={error} /> : null}

          <button type="submit" className="button button--primary button--block" disabled={!canSubmit}>
            {loading ? "Menganalisis…" : "Analisis sentimen"}
          </button>

          <div className="examples">
            <span className="examples__label">Contoh ulasan:</span>
            <div className="examples__buttons">
              {examples.map((example) => (
                <button
                  key={example.title}
                  type="button"
                  className="chip"
                  onClick={() => useExample(example.text)}
                >
                  {example.title}
                </button>
              ))}
            </div>
          </div>
        </form>
      </section>

      {result ? (
        <section className="card result-card" aria-live="polite">
          <div className="result-card__head">
            <div>
              <span className="eyebrow">Hasil prediksi</span>
              <h2>
                Sentimen <LabelBadge label={result.label} />
              </h2>
              <p className="muted">
                Keyakinan model {formatPercent(result.confidence)} · Versi {result.model_version}
              </p>
            </div>
            <div className={`confidence-ring confidence-ring--${result.label}`}>
              <strong>{formatPercent(result.confidence, 0)}</strong>
              <span>keyakinan</span>
            </div>
          </div>

          <div className="result-card__grid">
            <div>
              <h3>Probabilitas per kelas</h3>
              <ProbabilityBars probabilities={result.probabilities} />
            </div>
            <div>
              <h3>Teks setelah praproses</h3>
              <pre className="clean-text">{result.clean_text || EMPTY_VALUE}</pre>
              <p className="fine-print">
                Praproses yang sama dipakai saat pelatihan: case folding, pembersihan,
                normalisasi, stemming, dan penanganan negasi.
              </p>
            </div>
          </div>
        </section>
      ) : null}

      <section className="card info-card">
        <div className="card-heading">
          <div>
            <h2>Alur prediksi</h2>
            <p className="muted">Tiga tahap yang sama dipakai saat pelatihan dan saat prediksi.</p>
          </div>
        </div>
        <ol className="pipeline">
          <li>
            <span className="pipeline__step">Tahap 01</span>
            <strong>Praproses teks</strong>
            <span>
              Case folding, pembersihan, normalisasi, stemming, dan penanganan negasi.
            </span>
          </li>
          <li>
            <span className="pipeline__step">Tahap 02</span>
            <strong>TF-IDF</strong>
            <span>Unigram dan bigram, dibatasi 5.000 fitur paling informatif.</span>
          </li>
          <li>
            <span className="pipeline__step">Tahap 03</span>
            <strong>LinearSVC</strong>
            <span>Bobot kelas seimbang memilih label dengan skor tertinggi.</span>
          </li>
        </ol>
      </section>
    </div>
  );
}
