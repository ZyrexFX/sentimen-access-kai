import { useEffect, useState } from "react";
import { api } from "../api/client.js";

export default function HealthBadge() {
  const [state, setState] = useState({ loading: true, data: null, error: false });

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const { data } = await api.get("/api/health");
        if (active) setState({ loading: false, data, error: false });
      } catch {
        if (active) setState({ loading: false, data: null, error: true });
      }
    }

    load();
    const timer = window.setInterval(load, 60000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  if (state.loading) {
    return (
      <span className="health-badge health-badge--loading">
        <span className="health-dot" aria-hidden="true" />
        Memeriksa API…
      </span>
    );
  }

  if (state.error) {
    return (
      <span className="health-badge health-badge--offline" title="Back-end tidak dapat dihubungi">
        <span className="health-dot" aria-hidden="true" />
        API terputus
      </span>
    );
  }

  const { status, database, model_loaded, model_version } = state.data;
  const healthy = status === "ok" && database === "connected" && model_loaded;
  const detail = [
    `Basis data: ${database === "connected" ? "terhubung" : "terputus"}`,
    `Model: ${model_loaded ? "dimuat" : "belum dimuat"}`,
    model_version ? `Versi: ${model_version}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <span
      className={`health-badge ${healthy ? "health-badge--online" : "health-badge--degraded"}`}
      title={detail}
    >
      <span className="health-dot" aria-hidden="true" />
      {healthy ? "API siap" : "API terbatas"}
      {model_version ? <span className="health-badge__version">{model_version}</span> : null}
    </span>
  );
}
