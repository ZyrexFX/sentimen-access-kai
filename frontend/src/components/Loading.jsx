export default function Loading({ label = "Memuat data…", inline = false }) {
  return (
    <div className={`loading${inline ? " loading--inline" : ""}`} role="status">
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
