import { useEffect, useState } from "react";
import { api, useAuth } from "./api";
import Auth from "./Auth";
import Board from "./Board";
import Dashboard from "./Dashboard";

export default function App() {
  const token = useAuth((s) => s.token);
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => setHash(location.hash);
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  const invite = hash.match(/^#invite\/([\w-]+)$/)?.[1];
  useEffect(() => {
    if (!token || !invite) return;
    api<{ board_id: string }>("/invites/accept", "POST", { token: invite })
      .then((r) => (location.hash = `board/${r.board_id}`))
      .catch((e: Error) => { alert(e.message); location.hash = ""; });
  }, [token, invite]);
  if (!token || location.pathname === "/reset") return <Auth />;
  if (invite) return <p className="p-8">Joining board…</p>;
  const id = hash.match(/^#board\/([\w-]+)$/)?.[1];
  return id ? <Board key={id} id={id} /> : <Dashboard />;
}
