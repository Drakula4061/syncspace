import { useEffect, useState } from "react";
import { api } from "./api";

type Task = { id: string; title: string; assignee_id: string | null; priority: string; status: string; due: string | null };
type Work = { members: { id: string; name: string }[]; tasks: Task[]; votes: { id: string; text: string; count: number; mine: boolean }[] };

export default function TaskPanel({ boardId, canEdit, selected }: { boardId: string; canEdit: boolean; selected?: { id: string; kind: string; data: { text: string } } }) {
  const [open, setOpen] = useState(false);
  const [work, setWork] = useState<Work>({ members: [], tasks: [], votes: [] });
  const [error, setError] = useState("");
  const base = `/boards/${boardId}`;
  const note = selected?.kind === "sticky" ? selected : undefined;
  const load = () => api<Work>(`${base}/work`).then(setWork).catch((e) => setError(e.message));
  const send = (path: string, method: string, body?: unknown) => {
    setError("");
    api(base + path, method, body).then(load).catch((e) => setError(e.message));
  };
  useEffect(() => {
    if (!open) return;
    load();
    addEventListener("work", load);
    return () => removeEventListener("work", load);
  }, [open]);
  const save = (t: Task, change: Partial<Task>) => send(`/tasks/${t.id}`, "PUT", { ...t, ...change });
  const mine = work.votes.find((v) => v.id === note?.id)?.mine;

  return (
    <div className="absolute bottom-3 left-3 flex max-w-[calc(100%-1.5rem)] flex-col items-start gap-2">
      {open && (
        <div className="max-h-[60vh] w-80 max-w-full space-y-3 overflow-auto rounded-lg border bg-(--card) p-3 text-sm shadow-lg">
          {note ? (
            <div className="flex gap-2">
              <button className="btn" onClick={() => send(`/votes/${note.id}`, "POST")}>{mine ? "Remove vote" : "Vote"}</button>
              {canEdit && <button className="btn" onClick={() => send("/tasks", "POST", { title: note.data.text.slice(0, 200) })}>Make task</button>}
            </div>
          ) : <p>Select a sticky note to vote on it or turn it into a task.</p>}
          <p role="alert" className="text-red-500">{error}</p>
          <h2 className="font-bold">Most popular</h2>
          {!work.votes.length && <p>No votes yet.</p>}
          <ol>{work.votes.slice(0, 5).map((v) => <li key={v.id}>{v.count} × {v.text}</li>)}</ol>
          <h2 className="font-bold">Tasks</h2>
          {!work.tasks.length && <p>No tasks yet.</p>}
          {work.tasks.map((t) => (
            <fieldset key={t.id} disabled={!canEdit} className="space-y-1 border-t pt-2">
              <p className={t.status === "done" ? "line-through" : ""}>{t.title}</p>
              <select aria-label="Status" className="field" value={t.status} onChange={(e) => save(t, { status: e.target.value })}>
                <option value="todo">To do</option><option value="doing">Doing</option><option value="done">Done</option>
              </select>
              <select aria-label="Assignee" className="field" value={t.assignee_id ?? ""} onChange={(e) => save(t, { assignee_id: e.target.value || null })}>
                <option value="">Unassigned</option>
                {work.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
              <select aria-label="Priority" className="field" value={t.priority} onChange={(e) => save(t, { priority: e.target.value })}>
                <option value="low">Low priority</option><option value="medium">Medium priority</option><option value="high">High priority</option>
              </select>
              <input aria-label="Deadline" type="date" className="field" value={t.due ?? ""} onChange={(e) => save(t, { due: e.target.value || null })} />
              <button className="link" onClick={() => send(`/tasks/${t.id}`, "DELETE")}>Delete task</button>
            </fieldset>
          ))}
        </div>
      )}
      <button className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>Tasks and votes</button>
    </div>
  );
}
