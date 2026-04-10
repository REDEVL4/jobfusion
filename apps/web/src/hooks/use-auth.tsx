"use client";

import { createContext, useContext, useEffect, useState } from "react";

import { api, ApiError } from "@/lib/api";
import type { AuthUser } from "@/lib/types";

type AuthContextValue = {
  user: AuthUser | null;
  token: string | null;
  refreshToken: string | null;
  ready: boolean;
  signIn: (payload: { email: string; password: string }) => Promise<void>;
  register: (payload: { email: string; full_name: string; password: string }) => Promise<void>;
  signOut: () => Promise<void>;
};

const AUTH_STORAGE_KEY = "jobfusion-auth";

const AuthContext = createContext<AuthContextValue | null>(null);

type StoredAuth = {
  user: AuthUser | null;
  token: string | null;
  refreshToken: string | null;
  ready: boolean;
};

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<StoredAuth>({
    user: null,
    token: null,
    refreshToken: null,
    ready: false,
  });

  useEffect(() => {
    queueMicrotask(() => {
      const stored = window.localStorage.getItem(AUTH_STORAGE_KEY);
      if (stored) {
        try {
          const parsed = JSON.parse(stored) as {
            user: AuthUser;
            token: string;
            refreshToken: string;
          };
          setState({ user: parsed.user, token: parsed.token, refreshToken: parsed.refreshToken, ready: true });
          return;
        } catch {
          window.localStorage.removeItem(AUTH_STORAGE_KEY);
        }
      }
      setState((current) => ({ ...current, ready: true }));
    });
  }, []);

  const persist = (nextUser: AuthUser | null, nextToken: string | null, nextRefreshToken: string | null) => {
    setState({ user: nextUser, token: nextToken, refreshToken: nextRefreshToken, ready: true });
    if (!nextUser || !nextToken || !nextRefreshToken) {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
      return;
    }
    window.localStorage.setItem(
      AUTH_STORAGE_KEY,
      JSON.stringify({ user: nextUser, token: nextToken, refreshToken: nextRefreshToken }),
    );
  };

  const signIn = async (payload: { email: string; password: string }) => {
    const response = await api.login(payload);
    persist(response.user, response.access_token, response.refresh_token);
  };

  const register = async (payload: { email: string; full_name: string; password: string }) => {
    const response = await api.register(payload);
    persist(response.user, response.access_token, response.refresh_token);
  };

  const signOut = async () => {
    if (state.refreshToken) {
      try {
        await api.logout(state.refreshToken);
      } catch (error) {
        if (!(error instanceof ApiError)) {
          throw error;
        }
      }
    }
    persist(null, null, null);
  };

  return (
    <AuthContext.Provider
      value={{
        user: state.user,
        token: state.token,
        refreshToken: state.refreshToken,
        ready: state.ready,
        signIn,
        register,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
