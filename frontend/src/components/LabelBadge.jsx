import { EMPTY_VALUE, LABEL_TEXT } from "../utils/format.js";

export default function LabelBadge({ label, muted = false }) {
  if (!label) {
    return <span className="badge badge--empty">{EMPTY_VALUE}</span>;
  }
  const key = String(label).toLowerCase();
  return (
    <span className={`badge badge--${key}${muted ? " badge--muted" : ""}`}>
      {LABEL_TEXT[key] || label}
    </span>
  );
}
