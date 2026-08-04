"use client";

import { useEffect, useState, type ReactNode } from "react";

import { apiFetch, ApiError, ensureCsrfCookie } from "../lib/api";
import { AuthContext, type AuthState, type User } from "./context";


export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  async function refresh() {
    try {
      const user = await apiFetch<User>("/users/me/");
      setState({ status: "authenticated", user });
    } catch (error) {
      setState({ status: "anonymous" });

      if (!(error instanceof ApiError && error.status === 403)) {
        throw error;
      }
    }
  }

  useEffect(() => {
    // Best-effort head start so the first unsafe request doesn't pay the extra
    // round trip - apiFetch() falls back to fetching this itself if it's missing
    ensureCsrfCookie().catch(() => {});
    Promise.resolve().then(refresh);
  }, []);

  async function login(email: string, password: string) {
    await apiFetch("/users/login/", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    await refresh();
  }

  async function logout() {
    await apiFetch("/users/logout/", { method: "POST" });
    // Full navigation home rather than a client-side one - it discards this
    // provider's state along with every other page's cached auth-dependent UI
    window.location.href = "/";
  }

  return (
    <AuthContext.Provider value={{ ...state, login, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}
