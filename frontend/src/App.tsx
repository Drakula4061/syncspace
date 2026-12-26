import { useEffect, useState } from "react";
import { useAuth } from "./api";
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
  if (!token || location.pathname === "/reset") return <Auth />;
  const id = hash.match(/^#board\/([\w-]+)$/)?.[1];
  return id ? <Board key={id} id={id} /> : <Dashboard />;
}
