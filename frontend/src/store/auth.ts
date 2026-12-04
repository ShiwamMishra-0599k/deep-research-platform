import { create } from "zustand";
import { api } from "@/lib/api";
import type { User } from "@/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<string>;
  deleteAccount: (password: string) => Promise<void>;
  logout: () => void;
  hydrate: () => void;
}

export const useAuth = create<AuthState>((set) => ({
  user: null,
  loading: false,

  hydrate: () => {
    const raw = localStorage.getItem("auth_user");
    if (raw) {
      try { set({ user: JSON.parse(raw) }); } catch {}
    }
  },

  login: async (email, password) => {
    set({ loading: true });
    try {
      const { data } = await api.post("/auth/login", { email, password });
      localStorage.setItem("auth_token", data.token);
      const u = { id: data.id, email: data.email, name: data.name };
      localStorage.setItem("auth_user", JSON.stringify(u));
      set({ user: u });
    } finally {
      set({ loading: false });
    }
  },

  register: async (email, password, name) => {
    set({ loading: true });
    try {
      // No auto sign-in: the account works once the email is confirmed.
      const { data } = await api.post("/auth/register", { email, password, name });
      return data.message as string;
    } finally {
      set({ loading: false });
    }
  },

  deleteAccount: async (password) => {
    await api.delete("/auth/me", { data: { password } });
    localStorage.removeItem("auth_token");
    localStorage.removeItem("auth_user");
    set({ user: null });
  },

  logout: () => {
    // Revoke server-side; clear locally even if the call fails.
    // Header passed explicitly: the interceptor runs async, after the token is cleared below.
    const token = localStorage.getItem("auth_token");
    if (token) api.post("/auth/logout", null, { headers: { Authorization: `Bearer ${token}` } }).catch(() => {});
    localStorage.removeItem("auth_token");
    localStorage.removeItem("auth_user");
    set({ user: null });
  },
}));
