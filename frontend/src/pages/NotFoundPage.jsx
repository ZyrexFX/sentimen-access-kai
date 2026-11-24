import { Link } from "react-router-dom";

export default function NotFoundPage() {
  return (
    <section className="not-found card">
      <span className="eyebrow">404</span>
      <h1>Halaman tidak ditemukan</h1>
      <p>
        Alamat yang Anda buka tidak tersedia atau sudah dipindahkan. Kembali ke halaman
        prediksi untuk memulai lagi.
      </p>
      <Link className="button button--primary" to="/">
        Ke halaman prediksi
      </Link>
    </section>
  );
}
