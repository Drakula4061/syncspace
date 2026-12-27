import Konva from "konva";
import { useEffect, useRef, useState } from "react";
import { Arrow, Circle, Ellipse, Group, Layer, Line, Rect, Stage, Text, Transformer } from "react-konva";
import AiPanel, { Item } from "./AiPanel";
import { api } from "./api";
import TaskPanel from "./TaskPanel";
import HistoryPanel from "./HistoryPanel";
import { CLIENT, useLive } from "./live";

type Data = { x: number; y: number; rotation: number; width: number; height: number; points: number[]; color: string; size: number; text: string };
type El = { id: string; kind: string; data: Data; z_index: number };
type Change = { before?: El; after?: El };
const TOOLS = ["select", "hand", "pen", "eraser", "sticky", "text", "rect", "ellipse", "triangle", "line", "arrow"];

export function Shape({ el }: { el: El }) {
  const d = el.data;
  const stroke = { stroke: d.color, strokeWidth: d.size, hitStrokeWidth: Math.max(d.size, 16), lineCap: "round" as const, lineJoin: "round" as const };
  if (el.kind === "pen" || el.kind === "line") return <Line points={d.points} {...stroke} />;
  if (el.kind === "arrow") return <Arrow points={d.points} fill={d.color} {...stroke} />;
  if (el.kind === "rect") return <Rect width={d.width} height={d.height} {...stroke} />;
  if (el.kind === "ellipse") return <Ellipse x={d.width / 2} y={d.height / 2} radiusX={d.width / 2} radiusY={d.height / 2} {...stroke} />;
  if (el.kind === "triangle") return <Line closed points={[d.width / 2, 0, d.width, d.height, 0, d.height]} {...stroke} />;
  const sticky = el.kind === "sticky";
  return <>
    {sticky && <Rect width={d.width} height={d.height} fill="#ffe477" />}
    <Text text={d.text} width={d.width} height={sticky ? d.height : undefined} padding={sticky ? 12 : 0}
      fontSize={sticky ? 18 : 22} fill={sticky ? "#172345" : d.color} />
  </>;
}

export default function Board({ id }: { id: string }) {
  const [els, setEls] = useState<El[]>([]);
  const [info, setInfo] = useState({ title: "Loading…", role: "viewer" });
  const [tool, setTool] = useState("select");
  const [color, setColor] = useState("#172345");
  const [size, setSize] = useState(3);
  const [selected, setSelected] = useState("");
  const [draft, setDraft] = useState<El>();
  const [view, setView] = useState({ x: 0, y: 0, scale: 1 });
  const [status, setStatus] = useState("");
  const [screen, setScreen] = useState({ w: innerWidth, h: innerHeight });
  const stage = useRef<Konva.Stage>(null);
  const transformer = useRef<Konva.Transformer>(null);
  const versions = useRef<Record<string, number>>({});
  const queue = useRef(Promise.resolve());
  const undo = useRef<Change[]>([]);
  const redo = useRef<Change[]>([]);
  const clipboard = useRef<El>();
  const pending = useRef<Record<string, number>>({});
  const stale = useRef(false);
  const editable = info.role !== "viewer";
  const base = `/boards/${id}/elements`;

  async function load() {
    const r = await api<{ title: string; role: string; elements: (El & { version: number })[] }>(base);
    r.elements.forEach((e) => (versions.current[e.id] = e.version));
    setEls(r.elements);
    setInfo(r);
  }
  useEffect(() => {
    load().catch((e) => setStatus(e.message));
    const resize = () => setScreen({ w: innerWidth, h: innerHeight });
    addEventListener("resize", resize);
    return () => removeEventListener("resize", resize);
  }, []);
  useEffect(() => {
    const node = selected && tool === "select" && editable ? stage.current?.findOne("#" + selected) : null;
    transformer.current?.nodes(node ? [node] : []);
  }, [selected, tool, els, editable]);

  function apply({ before, after }: Change) {
    const key = (after ?? before)!.id;
    setEls((list) => [...list.filter((e) => e.id !== key), ...(after ? [after] : [])].sort((a, b) => a.z_index - b.z_index));
    setStatus("Saving…");
    pending.current[key] = (pending.current[key] ?? 0) + 1;
    queue.current = queue.current.then(async () => {
      try {
        const version = versions.current[key] ?? 0;
        const r = after
          ? await api<{ version: number }>(`${base}/${key}?client=${CLIENT}`, "PUT", { kind: after.kind, data: after.data, z_index: after.z_index, version })
          : await api<{ version: number }>(`${base}/${key}?version=${version}&client=${CLIENT}`, "DELETE");
        versions.current[key] = r.version;
        setStatus("Saved");
      } catch (e) {
        undo.current = [];
        redo.current = [];
        await load().catch(() => {});
        setStatus("Not saved: " + (e as Error).message);
      } finally {
        if (!--pending.current[key]) delete pending.current[key];
        if (stale.current && !Object.keys(pending.current).length) {
          stale.current = false;
          await load().catch(() => {});
        }
      }
    });
  }
  const { peers, sendCursor } = useLive(id, (m) => {
    if (pending.current[m.id]) return void (stale.current = true);
    if (m.version <= (versions.current[m.id] ?? 0)) return;
    versions.current[m.id] = m.version;
    const keep = (c: Change) => (c.after ?? c.before)!.id !== m.id;
    undo.current = undo.current.filter(keep);
    redo.current = redo.current.filter(keep);
    setEls((list) => [...list.filter((e) => e.id !== m.id), ...(m.element ? [m.element as El] : [])].sort((x, y) => x.z_index - y.z_index));
  }, () => load().catch((e) => setStatus(e.message)));

  function commit(c: Change) {
    undo.current.push(c);
    redo.current = [];
    apply(c);
  }
  function step(back: boolean) {
    const c = (back ? undo : redo).current.pop();
    if (!c) return;
    (back ? redo : undo).current.push(c);
    apply(back ? { before: c.after, after: c.before } : c);
    setSelected("");
  }
  const current = () => els.find((e) => e.id === selected);
  const top = () => Math.max(0, ...els.map((e) => e.z_index)) + 1;
  function remove(el = current()) {
    if (el && editable) commit({ before: el });
    setSelected("");
  }
  function paste() {
    const c = clipboard.current;
    if (!c || !editable) return;
    const after = { ...c, id: crypto.randomUUID(), z_index: top(), data: { ...c.data, x: c.data.x + 24, y: c.data.y + 24 } };
    clipboard.current = after;
    commit({ after });
    setSelected(after.id);
  }
  useEffect(() => {
    const keys = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase();
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      const mod = e.ctrlKey || e.metaKey;
      if (mod && (k === "z" || k === "y")) { e.preventDefault(); step(k === "z" && !e.shiftKey); }
      else if (mod && k === "c") clipboard.current = current();
      else if (mod && k === "v") paste();
      else if (k === "delete" || k === "backspace") remove();
    };
    addEventListener("keydown", keys);
    return () => removeEventListener("keydown", keys);
  });

  function addMany(items: Item[]) {
    const z = top();
    const ox = (40 - view.x) / view.scale, oy = (150 - view.y) / view.scale;
    items.forEach((item, i) => commit({ after: { id: crypto.randomUUID(), kind: item.kind, z_index: z + i,
      data: { rotation: 0, width: 0, height: 0, points: [], color: "#172345", size: 3, text: "", ...item.data, x: ox + item.data.x, y: oy + item.data.y } } }));
    setTool("select");
  }

  function down(e: Konva.KonvaEventObject<PointerEvent>) {
    const hit = e.target.findAncestor(".element", true);
    if (tool === "select") {
      if (!e.target.findAncestor("Transformer")) setSelected(hit?.id() ?? "");
      return;
    }
    if (tool === "hand" || !editable) return;
    if (tool === "eraser") return void (hit && remove(els.find((x) => x.id === hit.id())));
    const p = stage.current!.getRelativePointerPosition()!;
    const el: El = { id: crypto.randomUUID(), kind: tool, z_index: top(),
      data: { x: p.x, y: p.y, rotation: 0, width: 0, height: 0, points: [0, 0], color, size, text: "" } };
    if (tool === "sticky" || tool === "text") {
      const text = prompt("Text")?.trim();
      if (text) commit({ after: { ...el, data: { ...el.data, text, width: tool === "sticky" ? 180 : 260, height: tool === "sticky" ? 140 : 0 } } });
      setTool("select");
    } else setDraft(el);
  }
  function move() {
    const at = stage.current!.getRelativePointerPosition();
    if (at) sendCursor(at.x, at.y);
    if (!draft) return;
    const p = stage.current!.getRelativePointerPosition()!;
    const d = draft.data;
    const dx = p.x - d.x, dy = p.y - d.y;
    const points = draft.kind === "pen" ? (d.points.length < 9998 ? [...d.points, dx, dy] : d.points) : [0, 0, dx, dy];
    setDraft({ ...draft, data: { ...d, points, width: dx, height: dy } });
  }
  function up() {
    if (!draft) return;
    const d = draft.data;
    if (["rect", "ellipse", "triangle"].includes(draft.kind)) {
      const after = { ...draft, data: { ...d, points: [], x: d.x + Math.min(0, d.width), y: d.y + Math.min(0, d.height), width: Math.abs(d.width), height: Math.abs(d.height) } };
      if (after.data.width > 3 && after.data.height > 3) commit({ after });
    } else if (d.points.length > 2) commit({ after: draft });
    setDraft(undefined);
  }
  function reshape(el: El, node: Konva.Node) {
    const sx = node.scaleX(), sy = node.scaleY();
    node.scale({ x: 1, y: 1 });
    commit({ before: el, after: { ...el, data: { ...el.data, x: node.x(), y: node.y(), rotation: node.rotation(),
      width: el.data.width * sx, height: el.data.height * sy, points: el.data.points.map((v, i) => v * (i % 2 ? sy : sx)) } } });
  }
  function zoom(e: Konva.KonvaEventObject<WheelEvent>) {
    e.evt.preventDefault();
    const p = stage.current!.getPointerPosition()!;
    const scale = Math.min(5, Math.max(0.2, view.scale * (e.evt.deltaY > 0 ? 0.9 : 1.1)));
    setView({ scale, x: p.x - ((p.x - view.x) / view.scale) * scale, y: p.y - ((p.y - view.y) / view.scale) * scale });
  }
  function exportPng() {
    transformer.current?.nodes([]);
    const cursors = stage.current!.findOne(".cursors")!;
    cursors.hide();
    const a = document.createElement("a");
    a.href = stage.current!.toDataURL({ pixelRatio: 2 });
    a.download = `${info.title}.png`;
    a.click();
    cursors.show();
    setSelected("");
  }

  return (
    <div className="fixed inset-0 bg-white">
      <Stage ref={stage} width={screen.w} height={screen.h} x={view.x} y={view.y} scaleX={view.scale} scaleY={view.scale}
        draggable={tool === "hand"} onDragEnd={(e) => e.target === stage.current && setView({ ...view, x: e.target.x(), y: e.target.y() })}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onWheel={zoom} style={{ touchAction: "none" }}>
        <Layer>
          <Rect x={-view.x / view.scale} y={-view.y / view.scale} width={screen.w / view.scale} height={screen.h / view.scale} fill="#ffffff" listening={false} />
          {[...els, ...(draft ? [draft] : [])].map((el) => (
            <Group key={el.id} id={el.id} name="element" x={el.data.x} y={el.data.y} rotation={el.data.rotation}
              draggable={tool === "select" && editable} onDragStart={() => setSelected(el.id)}
              onDragEnd={(e) => reshape(el, e.target)} onTransformEnd={(e) => reshape(el, e.target)}
              onDblClick={() => {
                if (!editable || !["sticky", "text"].includes(el.kind)) return;
                const text = prompt("Text", el.data.text)?.trim();
                if (text) commit({ before: el, after: { ...el, data: { ...el.data, text } } });
              }}>
              <Shape el={el} />
            </Group>
          ))}
          <Transformer ref={transformer} />
        </Layer>
        <Layer name="cursors" listening={false}>
          {peers.filter((p) => p.x !== undefined).map((p) => (
            <Group key={p.peer} x={p.x} y={p.y} scaleX={1 / view.scale} scaleY={1 / view.scale}>
              <Circle radius={6} fill="#d6336c" />
              <Text text={p.name} x={9} y={6} fontSize={14} fill="#d6336c" />
            </Group>
          ))}
        </Layer>
      </Stage>
      <HistoryPanel boardId={id} canEdit={editable} />
      <TaskPanel boardId={id} canEdit={editable} selected={current()} />
      {editable && <AiPanel boardId={id} add={addMany} />}
      <div className="absolute inset-x-2 top-2 flex flex-wrap items-center gap-2 rounded-lg border bg-(--card) p-2 text-sm shadow">
        <a className="link" href="#">← Boards</a><strong className="mr-2">{info.title}</strong>
        {(editable ? TOOLS : ["select", "hand"]).map((t) => (
          <button key={t} aria-pressed={t === tool} onClick={() => setTool(t)}
            className={`cursor-pointer rounded px-2 py-1 capitalize ${t === tool ? "bg-[#ffd84d] text-[#172345]" : ""}`}>{t}</button>
        ))}
        <input type="color" aria-label="Color" value={color} onChange={(e) => setColor(e.target.value)} />
        <input type="range" aria-label="Brush size" min={1} max={30} value={size} onChange={(e) => setSize(+e.target.value)} />
        <button className="link" onClick={() => step(true)}>Undo</button>
        <button className="link" onClick={() => step(false)}>Redo</button>
        <button className="link" onClick={() => remove()}>Delete</button>
        <button className="link" onClick={() => (clipboard.current = current())}>Copy</button>
        <button className="link" onClick={paste}>Paste</button>
        <button className="link" onClick={exportPng}>Export PNG</button>
        {info.role === "owner" && ["editor", "viewer"].map((role) => (
          <button key={role} className="link" onClick={async () => {
            try {
              const r = await api<{ token: string }>(`/boards/${id}/invites`, "POST", { role });
              prompt(`Copy this ${role} invite link`, `${location.origin}/#invite/${r.token}`);
            } catch (e) {
              setStatus((e as Error).message);
            }
          }}>Invite {role}</button>
        ))}
        {peers.map((p) => (
          <span key={p.peer} title={`${p.name} is online`} className="grid size-7 place-items-center rounded-full bg-[#d6336c] font-bold text-white">
            {p.name[0].toUpperCase()}
          </span>
        ))}
        <span role="status">{status}</span>
      </div>
    </div>
  );
}
