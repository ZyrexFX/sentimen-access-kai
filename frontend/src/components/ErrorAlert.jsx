import { getErrorMessage } from "../api/client.js";

export default function ErrorAlert({ error, message, onRetry }) {
  const text = message || getErrorMessage(error);
  return (
    <div className="alert alert--error" role="alert">
      <div className="alert__body">
        <strong>Tidak berhasil</strong>
        <p>{text}</p>
      </div>
      {onRetry ? (
        <button type="button" className="button button--ghost button--sm" onClick={onRetry}>
          Coba lagi
        </button>
      ) : null}
    </div>
  );
}
