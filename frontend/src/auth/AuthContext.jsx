import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setUnauthorizedHandler } from "../api/client.js";

const TOKEN_KEY = "kai_token";
const USER_KEY = "kai_user";
const EXPIRES_KEY = "kai_token_expires_at";

const AuthContext = createContext(null);

function clearStorage() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  localStorage.removeItem(EXPIRES_KEY);
}

function readSession() {
  const token = localStorage.getItem(TOKEN_KEY);
  const expiresAt = Number(localStorage.getItem(EXPIRES_KEY) || 0);
  if (!token || !expiresAt || expiresAt <= Date.now()) {
    clearStorage();
    return null;
  }

  let user = null;
  try {
    user = JSON.parse(localStorage.getItem(USER_KEY) || "null");
  } catch {
    user = null;
  }
  if (!user?.username) {
    clearStorage();
    return null;
  }
  return { token, user, expiresAt };
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(readSession);

  const logout = useCallback(() => {
    clearStorage();
    setSession(null);
  }, []);

  const login = useCallback(async (username, password) => {
    const { data } = await api.post("/api/auth/login", { username, password });
    const expiresAt = Date.now() + Number(data.expires_in || 0) * 1000;
    const nextSession = {
      token: data.access_token,
      user: { username: data.username, role: data.role },
      expiresAt,
    };
    localStorage.setItem(TOKEN_KEY, data.access_token);
    localStorage.setItem(
      USER_KEY,
      JSON.stringify({ username: data.username, role: data.role }),
    );
    localStorage.setItem(EXPIRES_KEY, String(expiresAt));
    setSession(nextSession);
    return data;
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  const value = useMemo(
    () => ({
      session,
      isAuthenticated: Boolean(session),
      login,
      logout,
    }),
    [session, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth harus dipakai di dalam AuthProvider.");
  }
  return context;
}
