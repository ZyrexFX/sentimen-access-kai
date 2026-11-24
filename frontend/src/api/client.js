import axios from "axios";

const baseURL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

export const api = axios.create({
  baseURL,
  timeout: 60000,
});

let unauthorizedHandler = null;

/** Daftarkan callback saat server menolak token (401). */
export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("kai_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const url = error.config?.url || "";
    // Login yang salah memang 401; jangan dianggap sesi kedaluwarsa.
    if (status === 401 && !url.includes("/api/auth/login") && unauthorizedHandler) {
      unauthorizedHandler();
    }
    return Promise.reject(error);
  },
);

/** Ambil pesan galat berbahasa Indonesia dari respons FastAPI. */
export function getErrorMessage(error, fallback = "Terjadi kesalahan. Coba lagi.") {
  if (!error) return fallback;
  if (!error.response) {
    if (error.code === "ECONNABORTED") {
      return "Permintaan melebihi batas waktu. Coba lagi.";
    }
    return "Tidak dapat terhubung ke API. Pastikan back-end berjalan.";
  }

  const detail = error.response.data?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        const message = typeof item === "string" ? item : item?.msg;
        return message ? message.replace(/^Value error,\s*/i, "") : "";
      })
      .filter(Boolean);
    if (messages.length) return messages.join(" ");
  }
  if (error.response.status === 401) return "Sesi berakhir. Silakan masuk kembali.";
  if (error.response.status === 403) return "Akses hanya untuk admin.";
  if (error.response.status === 503) {
    return "Layanan sedang tidak tersedia. Coba lagi nanti.";
  }
  return fallback;
}

/** Unduh teks sebagai berkas CSV (UTF-8 dengan BOM agar Excel benar). */
export function downloadCsv(filename, rows) {
  const content = rows
    .map((row) =>
      row
        .map((cell) => {
          const value = cell === null || cell === undefined ? "" : String(cell);
          return `"${value.replace(/"/g, '""')}"`;
        })
        .join(";"),
    )
    .join("\r\n");
  const blob = new Blob(["\ufeff", content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
