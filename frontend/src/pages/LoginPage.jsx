import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { getErrorMessage } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import ErrorAlert from "../components/ErrorAlert.jsx";

export default function LoginPage() {
  const { isAuthenticated, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const from = location.state?.from;
  const destination = from && from !== "/login" ? from : "/dashboard";

  if (isAuthenticated) {
    return <Navigate to={destination} replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await login(username.trim(), password);
      navigate(destination, { replace: true });
    } catch (requestError) {
      const message =
        requestError.response?.status === 401
          ? "Nama pengguna atau kata sandi salah."
          : getErrorMessage(requestError, "Nama pengguna atau kata sandi salah.");
      setError(message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-intro">
        <span className="eyebrow">Area admin</span>
        <h1>Masuk untuk mengelola analisis</h1>
        <p>
          Dashboard, daftar ulasan, riwayat prediksi, prediksi massal, dan informasi
          model hanya tersedia setelah masuk.
        </p>
        <ul className="check-list">
          <li>Statistik distribusi dan tren sentimen</li>
          <li>Pencarian dan penyaringan seluruh ulasan tersimpan</li>
          <li>Prediksi massal dari berkas CSV</li>
          <li>Metrik evaluasi model</li>
        </ul>
        <p className="fine-print">
          Halaman prediksi tunggal tetap dapat digunakan tanpa masuk. Ulasan yang
          ditampilkan tidak memuat identitas pengulas.
        </p>
      </section>

      <form className="card auth-card" onSubmit={handleSubmit}>
        <div>
          <h2>Masuk admin</h2>
          <p className="muted">Gunakan akun yang dibuat oleh pengelola sistem.</p>
        </div>

        {error ? <ErrorAlert message={error} /> : null}

        <div className="field">
          <label className="field__label" htmlFor="login-username">
            Nama pengguna
          </label>
          <input
            id="login-username"
            type="text"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
            maxLength={50}
            required
            autoFocus
          />
        </div>

        <div className="field">
          <label className="field__label" htmlFor="login-password">
            Kata sandi
          </label>
          <span className="input-with-action">
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              maxLength={128}
              required
            />
            <button
              type="button"
              className="input-action"
              onClick={() => setShowPassword((visible) => !visible)}
              aria-label={showPassword ? "Sembunyikan kata sandi" : "Tampilkan kata sandi"}
              aria-pressed={showPassword}
            >
              {showPassword ? "Sembunyikan" : "Tampilkan"}
            </button>
          </span>
        </div>

        <button
          type="submit"
          className="button button--primary button--block"
          disabled={loading || !username.trim() || !password}
        >
          {loading ? "Memproses…" : "Masuk"}
        </button>

        <p className="fine-print">
          Sesi tersimpan di peramban dan berakhir otomatis sesuai masa berlaku token.
          Jangan gunakan akun bersama di komputer umum.
        </p>
      </form>
    </div>
  );
}
