import { useState } from "react";
import { api } from "./api";

export type Item = { kind: string; data: { x: number; y: number; width?: number; height?: number; text?: string; points?: number[] } };
type Result = {
  categories: { name: string; ideas: string[] }[];
  nodes: { id: string; label: string }[];
  edges: { source: string; target: string }[];
  summary: string; decisions: string[]; actions: string[];
};

const note = (text: string, x: number, y: number): Item => ({ kind: "sticky", data: { x, y, text, width: 180, height: 140 } });

function ideas(r: Result): Item[] {
  return r.categories.flatMap((c, col) => [
    { kind: "text", data: { x: col * 210, y: 0, width: 180, text: c.name } },
    ...c.ideas.map((idea, row) => note(idea, col * 210, 50 + row * 160)),
  ]);
}

function graph(r: Result, sideways: boolean): Item[] {
  const depth = new Map(r.nodes.filter((n) => !r.edges.some((e) => e.target === n.id)).map((n) => [n.id, 0]));
  if (!depth.size && r.nodes[0]) depth.set(r.nodes[0].id, 0);
  for (const [id, d] of depth) r.edges.forEach((e) => e.source === id && !depth.has(e.target) && depth.set(e.target, d + 1));
  const used: Record<number, number> = {};
  const at = new Map(r.nodes.map((n) => {
    const d = depth.get(n.id) ?? 0;
    const i = (used[d] = (used[d] ?? -1) + 1);
    return [n.id, sideways ? { x: d * 260, y: i * 170 } : { x: i * 220, y: d * 200 }];
  }));
  const arrows = r.edges.flatMap((e): Item[] => {
    const a = at.get(e.source), b = at.get(e.target);
    if (!a || !b) return [];
    const [x, y] = sideways ? [a.x + 180, a.y + 70] : [a.x + 90, a.y + 140];
    const [tx, ty] = sideways ? [b.x, b.y + 70] : [b.x + 90, b.y];
    return [{ kind: "arrow", data: { x, y, points: [0, 0, tx - x, ty - y] } }];
  });
  return [...arrows, ...r.nodes.map((n) => note(n.label, at.get(n.id)!.x, at.get(n.id)!.y))];
}

export default function AiPanel({ boardId, add }: { boardId: string; add: (items: Item[]) => void }) {
  const [open, setOpen] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(mode: string) {
    setBusy(true);
    setMessage("Thinking…");
    try {
      const r = await api<Result>(`/boards/${boardId}/ai`, "POST", { mode, prompt });
      if (mode === "summary") {
        const list = (title: string, items: string[]) => (items.length ? `\n\n${title}\n• ${items.join("\n• ")}` : "");
        setMessage(r.summary + list("Decisions", r.decisions) + list("Action items", r.actions));
      } else {
        add(mode === "ideas" ? ideas(r) : graph(r, mode === "mindmap"));
        setMessage("Added to the board.");
      }
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function speak() {
    const Speech = (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition;
    if (!Speech) return setMessage("Voice input isn’t supported in this browser.");
    const rec = new Speech();
    rec.onresult = (e: any) => { add([note(e.results[0][0].transcript, 0, 0)]); setMessage("Note added."); };
    rec.onerror = (e: any) => setMessage("Voice error: " + e.error);
    rec.start();
    setMessage("Listening…");
  }

  return (
    <div className="absolute bottom-3 right-3 flex max-w-[calc(100%-1.5rem)] flex-col items-end gap-2">
      {open && (
        <div className="w-80 max-w-full space-y-2 rounded-lg border bg-(--card) p-3 text-sm shadow-lg">
          <textarea className="field" rows={3} maxLength={1000} placeholder="Describe a topic or a process" value={prompt} onChange={(e) => setPrompt(e.target.value)} />
          <div className="flex flex-wrap gap-2">
            {[["ideas", "Brainstorm"], ["diagram", "Flowchart"], ["mindmap", "Mind map"], ["summary", "Summarize board"]].map(([mode, label]) => (
              <button key={mode} className="btn" disabled={busy} onClick={() => run(mode)}>{label}</button>
            ))}
            <button className="btn" onClick={speak}>Speak a note</button>
          </div>
          <p role="status" className="max-h-60 overflow-auto whitespace-pre-wrap">{message}</p>
        </div>
      )}
      <button className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>AI assistant</button>
    </div>
  );
}
