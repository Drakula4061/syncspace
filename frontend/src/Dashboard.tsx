import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, useAuth } from "./api";

type Board = { id: string; title: string; role: string; updated_at: string };
type Tab = "All boards" | "My boards" | "Shared with me";

export default function Dashboard() {
  const [boards, setBoards] = useState<Board[] | null>(null);
  const [q, setQ] = useState("");
  const [tab, setTab] = useState<Tab>("All boards");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const setToken = useAuth((s) => s.setToken);

  const run = (p: Promise<unknown>) => p.catch((e: Error) => setError(e.message));
  const load = useCallback(() => run(api<Board[]>(`/boards?q=${encodeURIComponent(q)}`).then(setBoards)), [q]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { run(api<{ name: string }>("/auth/me").then((u) => setName(u.name))); }, []);

  const change = (p: Promise<unknown>) => { setError(""); run(p.then(load)); };

  function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    change(api("/boards", "POST", Object.fromEntries(new FormData(form))).then(() => form.reset()));
  }
  function editProfile() {
    const next = prompt("Your name", name)?.trim();
    if (next) run(api("/auth/me", "PATCH", { name: next }).then(() => setName(next)));
  }

  const shown = boards?.filter((b) => tab === "All boards" || (tab === "My boards") === (b.role === "owner"));

  return (
    <main className="mx-auto max-w-4xl px-5 py-8">
      <header className="flex flex-wrap items-center gap-4">
        <h1 className="mr-auto text-3xl font-bold">SyncSpace</h1>
        <button className="link" onClick={editProfile}>{name || "Profile"}</button>
        <button className="link" onClick={() => run(api("/auth/logout", "POST").then(() => setToken(null)))}>Log out</button>
      </header>
      <form onSubmit={add} className="mt-10 flex gap-2">
        <input className="field" name="title" placeholder="Name a new board" required maxLength={120} />
        <button className="btn whitespace-nowrap">Create board</button>
      </form>
      <input className="field mt-3" type="search" placeholder="Search boards" value={q} onChange={(e) => setQ(e.target.value)} />
      <nav className="mt-6 flex flex-wrap gap-5">
        {(["All boards", "My boards", "Shared with me"] as Tab[]).map((t) => (
          <button key={t} aria-pressed={t === tab} onClick={() => setTab(t)}
            className={`cursor-pointer border-b-4 pb-1 ${t === tab ? "border-[#ffd84d] font-bold" : "border-transparent"}`}>{t}</button>
        ))}
      </nav>
      <p role="alert" className="mt-3 text-red-600">{error}</p>
      {!shown ? <p>Loading boards…</p> : !shown.length ? <p>No boards here yet.</p> : (
        <ul className="grid gap-4 sm:grid-cols-2 md:grid-cols-3">
          {shown.map((b) => (
            <li key={b.id} className="border-t-8 border-[#3d63dd] bg-(--card) p-4 shadow-sm">
              <h2 className="text-xl font-bold break-words"><a className="link" href={`#board/${b.id}`}>{b.title}</a></h2>
              <p className="text-sm opacity-70">Updated {new Date(b.updated_at).toLocaleDateString()}</p>
              {b.role === "owner" && (
                <div className="mt-4 flex gap-4 text-sm">
                  <button className="link" onClick={() => {
                    const title = prompt("Board name", b.title)?.trim();
                    if (title) change(api(`/boards/${b.id}`, "PATCH", { title }));
                  }}>Rename</button>
                  <button className="link" onClick={() => confirm(`Delete “${b.title}”?`) && change(api(`/boards/${b.id}`, "DELETE"))}>Delete</button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
