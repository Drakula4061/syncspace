import { FormEvent, useState } from "react";
import { api, useAuth } from "./api";

type Mode = "login" | "register" | "forgot" | "reset";
const labels = { login: "Log in", register: "Create account", forgot: "Send reset link", reset: "Save new password" };

export default function Auth() {
  const [mode, setMode] = useState<Mode>(location.pathname === "/reset" ? "reset" : "login");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const setToken = useAuth((s) => s.setToken);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setMessage("");
    try {
      if (mode === "forgot") {
        await api("/auth/forgot-password", "POST", data);
        setMessage("If that account exists, a link was issued. In development, find it in the api log.");
      } else if (mode === "reset") {
        await api("/auth/reset-password", "POST", { ...data, token: location.hash.slice(1) });
        history.replaceState(null, "", "/");
        setToken(null);
        setMode("login");
        setMessage("Password saved. Log in with it.");
      } else {
        const r = await api<{ access_token: string }>(`/auth/${mode}`, "POST", data);
        setToken(r.access_token);
      }
    } catch (err) {
      setMessage((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-sm px-5 py-16">
      <h1 className="text-5xl font-bold">SyncSpace</h1>
      <p className="mt-2 mb-8">A shared board for thinking out loud.</p>
      <form key={mode} onSubmit={submit} className="space-y-3">
        {mode === "register" && <input className="field" name="name" placeholder="Your name" required maxLength={80} />}
        {mode !== "reset" && <input className="field" name="email" type="email" placeholder="Email" required />}
        {mode !== "forgot" && (
          <input className="field" name="password" type="password" required
            placeholder={mode === "login" ? "Password" : "New password (10+ characters)"}
            minLength={mode === "login" ? undefined : 10} />
        )}
        <button className="btn w-full" disabled={busy}>{labels[mode]}</button>
      </form>
      <p role="status" className="mt-3 min-h-6">{message}</p>
      <div className="mt-3 flex gap-4">
        {(["login", "register", "forgot"] as Mode[]).filter((m) => m !== mode && (import.meta.env.DEV || m !== "forgot")).map((m) => (
          <button key={m} className="link" onClick={() => { setMode(m); setMessage(""); }}>
            {m === "forgot" ? "Forgot password" : labels[m]}
          </button>
        ))}
      </div>
    </main>
  );
}
