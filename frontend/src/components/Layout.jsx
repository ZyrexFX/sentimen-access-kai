import { Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext.jsx";
import HealthBadge from "./HealthBadge.jsx";
import Loading from "./Loading.jsx";

const THEME_KEY = "kai_theme";

const adminLinks = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/reviews", label: "Ulasan" },
  { to: "/predictions", label: "Riwayat" },
  { to: "/batch", label: "Prediksi massal" },
  { to: "/model", label: "Model" },
];

function navClass({ isActive }) {
  return `nav-link${isActive ? " is-active" : ""}`;
}

function readTheme() {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function ThemeIcon({ theme }) {
  if (theme === "dark") {
    return (
      <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="12" cy="12" r="4.2" stroke="currentColor" strokeWidth="1.8" />
        <path
          d="M12 2.6v2.2M12 19.2v2.2M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6M2.6 12h2.2M19.2 12h2.2M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M20.2 14.4A8.4 8.4 0 1 1 9.6 3.8a6.9 6.9 0 0 0 10.6 10.6Z"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export default function Layout() {
  const { session, logout } = useAuth();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [theme, setTheme] = useState(readTheme);
  const themeTransitionTimer = useRef(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      // Penyimpanan bisa diblokir; tema tetap berlaku selama sesi ini.
    }
  }, [theme]);

  useEffect(() => {
    return () => {
      if (themeTransitionTimer.current) {
        window.clearTimeout(themeTransitionTimer.current);
      }
      document.documentElement.classList.remove("theme-transition");
    };
  }, []);

  function toggleTheme() {
    const root = document.documentElement;
    const nextTheme = theme === "dark" ? "light" : "dark";

    root.classList.add("theme-transition");
    root.dataset.theme = nextTheme;
    setTheme(nextTheme);

    if (themeTransitionTimer.current) {
      window.clearTimeout(themeTransitionTimer.current);
    }
    themeTransitionTimer.current = window.setTimeout(() => {
      root.classList.remove("theme-transition");
      themeTransitionTimer.current = null;
    }, 340);
  }

  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === "Escape") setMenuOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function handleLogout() {
    logout();
    setMenuOpen(false);
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Lewati ke konten utama
      </a>

      <header className="site-header">
        <div className="container header-inner">
          <Link className="brand" to="/" aria-label="Beranda analisis sentimen Access by KAI">
            <span className="brand-mark" aria-hidden="true">
              KAI
            </span>
            <span className="brand-text">
              <strong>Sentimen Access</strong>
              <small>Analisis ulasan Google Play</small>
            </span>
          </Link>

          <button
            type="button"
            className="theme-toggle"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Aktifkan mode terang" : "Aktifkan mode gelap"}
            title={theme === "dark" ? "Aktifkan mode terang" : "Aktifkan mode gelap"}
          >
            <ThemeIcon key={theme} theme={theme} />
            <span>{theme === "dark" ? "Terang" : "Gelap"}</span>
          </button>

          <button
            type="button"
            className="menu-toggle"
            aria-expanded={menuOpen}
            aria-controls="main-nav"
            onClick={() => setMenuOpen((open) => !open)}
          >
            <span>{menuOpen ? "Tutup" : "Menu"}</span>
          </button>

          <nav
            id="main-nav"
            className={`main-nav${menuOpen ? " is-open" : ""}`}
            aria-label="Navigasi utama"
          >
            <NavLink to="/" end className={navClass}>
              Prediksi
            </NavLink>

            {session
              ? adminLinks.map((link) => (
                  <NavLink key={link.to} to={link.to} className={navClass}>
                    {link.label}
                  </NavLink>
                ))
              : null}

            {session ? (
              <div className="nav-session">
                <span className="nav-session__user" title="Akun yang sedang masuk">
                  {session.user.username}
                  <small>{session.user.role}</small>
                </span>
                <button type="button" className="button button--ghost button--sm" onClick={handleLogout}>
                  Keluar
                </button>
              </div>
            ) : (
              <NavLink to="/login" className={navClass}>
                Masuk admin
              </NavLink>
            )}
          </nav>
        </div>
      </header>

      <main id="main-content" className="container main-content">
        <Suspense fallback={<Loading label="Memuat halaman…" />}>
          <Outlet />
        </Suspense>
      </main>

      <footer className="site-footer">
        <div className="container footer-inner">
          <div>
            <strong>Analisis Sentimen Access by KAI</strong>
            <p>
              Hasil klasifikasi bersifat indikatif dan tidak menggantikan penilaian manusia.
              Ulasan ditampilkan tanpa identitas pengulas.
            </p>
          </div>
          <div className="footer-meta">
            <HealthBadge />
            <span>CRISP-DM · TF-IDF · LinearSVC</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
