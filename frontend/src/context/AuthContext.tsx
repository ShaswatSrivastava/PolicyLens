import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authApi } from "@/services/api";
import type { Language, User } from "@/types";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (
    name: string,
    email: string,
    password: string,
    preferred_language: Language
  ) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem("policylens_token")
  );
  const [loading, setLoading] = useState<boolean>(Boolean(token));

  const refreshUser = useCallback(async () => {
    const stored = localStorage.getItem("policylens_token");
    if (!stored) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await authApi.me();
      setUser(me);
    } catch {
      localStorage.removeItem("policylens_token");
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    localStorage.setItem("policylens_token", res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  };

  const register = async (
    name: string,
    email: string,
    password: string,
    preferred_language: Language
  ) => {
    const res = await authApi.register({
      name,
      email,
      password,
      preferred_language,
    });
    localStorage.setItem("policylens_token", res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  };

  const logout = () => {
    localStorage.removeItem("policylens_token");
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, token, loading, login, register, logout, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
