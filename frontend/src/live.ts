import { useEffect, useRef, useState } from "react";
import { useAuth } from "./api";

export const CLIENT = crypto.randomUUID();
export type Peer = { peer: string; name: string; x?: number; y?: number; seen: number };
type Update = { id: string; version: number; element: unknown };

export function useLive(board: string, onElement: (m: Update) => void, onJoin: () => void) {
  const [peers, setPeers] = useState<Record<string, Peer>>({});
  const socket = useRef<WebSocket>();
  const handlers = useRef({ onElement, onJoin });
  handlers.current = { onElement, onJoin };
  const last = useRef(0);
  const self = useRef("");
  const send = (m: object) => socket.current?.readyState === 1 && socket.current.send(JSON.stringify(m));

  useEffect(() => {
    let closed = false;
    let retry = 0;
    function connect() {
      const ws = new WebSocket(`${import.meta.env.DEV ? "ws://localhost:8000" : location.origin.replace(/^http/, "ws")}/api/boards/${board}/ws`);
      socket.current = ws;
      ws.onopen = () => ws.send(JSON.stringify({ token: useAuth.getState().token }));
      ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.type === "joined") { self.current = m.peer; handlers.current.onJoin(); send({ type: "ping" }); }
        else if (m.type === "element") { if (m.by !== CLIENT) handlers.current.onElement(m); }
        else if (m.type === "restore") location.reload();
        else if (m.type === "work") dispatchEvent(new Event("work"));
        else if (m.peer !== self.current) setPeers((all) => {
          const next = { ...all, [m.peer]: { ...all[m.peer], ...m, seen: Date.now() } };
          if (m.type === "leave") delete next[m.peer];
          return next;
        });
      };
      ws.onclose = (e) => {
        setPeers({});
        if (!closed && e.code !== 4401) retry = window.setTimeout(connect, 2000);
      };
    }
    connect();
    const beat = setInterval(() => {
      send({ type: "ping" });
      setPeers((all) => Object.fromEntries(Object.entries(all).filter(([, p]) => Date.now() - p.seen < 12000)));
    }, 5000);
    return () => { closed = true; clearTimeout(retry); clearInterval(beat); socket.current?.close(); };
  }, [board]);

  function sendCursor(x: number, y: number) {
    if (Date.now() - last.current < 50) return;
    last.current = Date.now();
    send({ type: "cursor", x, y });
  }
  return { peers: Object.values(peers), sendCursor };
}
