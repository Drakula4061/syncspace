import { useState } from "react";
import { Group, Layer, Stage } from "react-konva";
import { api } from "./api";
import { Shape } from "./Board";

type Entry = { id: string; at: string; by: string | null; action?: string };
type El = Parameters<typeof Shape>[0]["el"];

function Preview({ els }: { els: El[] }) {
  if (!els.length) return <p>This version is an empty board.</p>;
  const points = els.flatMap(({ data: d }) => [
    [d.x, d.y], [d.x + d.width, d.y + d.height],
    ...d.points.flatMap((v, i) => (i % 2 ? [] : [[d.x + v, d.y + d.points[i + 1]]])),
  ]);
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const left = Math.min(...xs), top = Math.min(...ys);
  const scale = Math.min(1, 280 / (Math.max(...xs) - left || 1), 180 / (Math.max(...ys) - top || 1));
  return (
    <div className="bg-white">
      <Stage width={290} height={190} listening={false}>
        <Layer x={5 - left * scale} y={5 - top * scale} scaleX={scale} scaleY={scale}>
          {els.map((el) => (
            <Group key={el.id} x={el.data.x} y={el.data.y} rotation={el.data.rotation}><Shape el={el} /></Group>
          ))}
        </Layer>
      </Stage>
    </div>
  );
}

export default function HistoryPanel({ boardId, canEdit }: { boardId: string; canEdit: boolean }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<{ versions: Entry[]; activity: Entry[] }>({ versions: [], activity: [] });
  const [preview, setPreview] = useState<{ id: string; els: El[] }>();
  const [error, setError] = useState("");
  const base = `/boards/${boardId}`;
  const fail = (e: Error) => setError(e.message);
  const load = () => api<typeof data>(`${base}/history`).then(setData).catch(fail);
  const when = (at: string) => new Date(at).toLocaleString();

  return (
    <div className="absolute bottom-3 left-1/2 flex -translate-x-1/2 flex-col items-center gap-2">
      {open && (
        <div className="max-h-[65vh] w-80 space-y-2 overflow-auto rounded-lg border bg-(--card) p-3 text-sm shadow-lg">
          <p role="alert" className="text-red-500">{error}</p>
          {canEdit && <button className="btn" onClick={() => api(`${base}/versions`, "POST").then(load).catch(fail)}>Save version now</button>}
          {preview && <Preview els={preview.els} />}
          {preview && canEdit && (
            <button className="btn" onClick={() => confirm("Replace the current board with this version?") &&
              api(`${base}/versions/${preview.id}/restore`, "POST").catch(fail)}>Restore this version</button>
          )}
          <h2 className="font-bold">Versions</h2>
          {!data.versions.length && <p>No versions yet.</p>}
          {data.versions.map((v) => (
            <button key={v.id} className="link block text-left"
              onClick={() => api<El[]>(`${base}/versions/${v.id}`).then((els) => setPreview({ id: v.id, els })).catch(fail)}>
              {when(v.at)}, {v.by}
            </button>
          ))}
          <h2 className="font-bold">Activity</h2>
          {data.activity.map((a) => <p key={a.id}>{a.by} {a.action} <span className="opacity-60">{when(a.at)}</span></p>)}
        </div>
      )}
      <button className="btn" aria-expanded={open} onClick={() => { setOpen(!open); setPreview(undefined); if (!open) load(); }}>History</button>
    </div>
  );
}
