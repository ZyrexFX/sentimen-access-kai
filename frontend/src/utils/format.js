export const LABEL_ORDER = ["positif", "netral", "negatif"];

export const LABEL_TEXT = {
  positif: "Positif",
  netral: "Netral",
  negatif: "Negatif",
};

export const LABEL_COLORS = {
  positif: "var(--positive)",
  netral: "var(--neutral)",
  negatif: "var(--negative)",
};

/** Tanda untuk nilai yang belum tersedia. */
export const EMPTY_VALUE = "-";

const numberFormatter = new Intl.NumberFormat("id-ID");

export function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return EMPTY_VALUE;
  }
  return numberFormatter.format(Number(value));
}

export function formatDecimal(value, digits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return EMPTY_VALUE;
  }
  return Number(value).toLocaleString("id-ID", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

/** Nilai pecahan 0–1 menjadi persen. */
export function formatPercent(fraction, digits = 1) {
  if (fraction === null || fraction === undefined || Number.isNaN(Number(fraction))) {
    return EMPTY_VALUE;
  }
  return `${formatDecimal(Number(fraction) * 100, digits)}%`;
}

/** Nilai persen yang sudah 0–100 (mis. label_percentages API). */
export function formatPercentValue(percent, digits = 1) {
  if (percent === null || percent === undefined || Number.isNaN(Number(percent))) {
    return EMPTY_VALUE;
  }
  return `${formatDecimal(percent, digits)}%`;
}

function toDate(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDate(value) {
  const date = toDate(value);
  if (!date) return EMPTY_VALUE;
  return date.toLocaleDateString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value) {
  const date = toDate(value);
  if (!date) return EMPTY_VALUE;
  return date.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatMonth(period) {
  if (!period) return EMPTY_VALUE;
  const [year, month] = String(period).split("-").map(Number);
  if (!year || !month) return String(period);
  return new Date(year, month - 1, 1).toLocaleDateString("id-ID", {
    month: "short",
    year: "2-digit",
  });
}

export function truncate(text, max = 120) {
  const value = String(text ?? "");
  if (value.length <= max) return value;
  return `${value.slice(0, max - 1).trimEnd()}…`;
}

export function formatLabelSource(value) {
  if (value === "rating_fallback") return "Turunan rating (fallback)";
  if (value === "manual") return "Pelabelan manual";
  return value || "Tidak diketahui";
}

export function formatSplit(value) {
  if (value === "train") return "Latih";
  if (value === "test") return "Uji";
  if (value === "none") return "Tidak dipakai";
  return value || EMPTY_VALUE;
}

export function formatSource(value) {
  if (value === "gplay") return "Google Play";
  if (value === "appstore") return "App Store";
  return value || EMPTY_VALUE;
}
