import { create } from "zustand";

const API = import.meta.env.DEV ? "http://localhost:8000/api" : "/api";

export const useAuth = create<{ token: string | null; setToken: (t: string | null) => void }>((set) => ({
  token: localStorage.getItem("token"),
  setToken: (token) => {
    token ? localStorage.setItem("token", token) : localStorage.removeItem("token");
    set({ token });
  },
}));

export async function api<T = void>(path: string, method = "GET", body?: unknown): Promise<T> {
  const { token, setToken } = useAuth.getState();
  const res = await fetch(API + path, {
    method,
    headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401 && token) setToken(null);
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({ detail: null }));
    throw new Error(typeof detail === "string" ? detail : detail?.[0]?.msg ?? "Request failed");
  }
  return res.status === 204 ? (undefined as T) : res.json();
}
