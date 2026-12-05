"use client";

import { useEffect, useId, useRef, useState } from "react";
import Delete02Icon from "@hugeicons/core-free-icons/Delete02Icon";
import MoreHorizontalIcon from "@hugeicons/core-free-icons/MoreHorizontalIcon";
import PencilEdit01Icon from "@hugeicons/core-free-icons/PencilEdit01Icon";
import PinIcon from "@hugeicons/core-free-icons/PinIcon";
import PinOffIcon from "@hugeicons/core-free-icons/PinOffIcon";
import { HugeiconsIcon } from "@hugeicons/react";
import { API_URL } from "@/lib/config";
import { getHistory, mutateHistory, parseHistory, type HistoryItem } from "@/lib/history";
import "./HistoryPanel.css";

type Props = {
  token: string;
  active: string | null;
  revision: number;
  busy: boolean;
  onSelect: (id: string) => void;
  onDeleted: (id: string) => void;
  onUnauthorized: () => void;
};

export default function HistoryPanel({ token, active, revision, busy, onSelect, onDeleted, onUnauthorized }: Props) {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [openId, setOpenId] = useState<string | null>(null);
  const [mode, setMode] = useState<"actions" | "rename" | "delete">("actions");
  const [title, setTitle] = useState("");
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const pending = useRef(false);
  const nav = useRef<HTMLElement>(null);
  const openRow = useRef<HTMLLIElement>(null);
  const popover = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const titleId = useId();
  const auth = useRef(onUnauthorized);
  useEffect(() => { auth.current = onUnauthorized; }, [onUnauthorized]);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    getHistory(API_URL, token, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      if (result.unauthorized) { auth.current(); return; }
      setItems(parseHistory(result.data));
    }).catch(err => {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "No se pudo recuperar el historial.");
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, revision, reload]);

  useEffect(() => {
    if (!openId) return;
    const dismiss = (event: PointerEvent) => {
      if (!pending.current && event.target instanceof Node && !openRow.current?.contains(event.target)) setOpenId(null);
    };
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [openId]);

  useEffect(() => {
    if (!openId) return;
    popover.current?.scrollIntoView({ block: "nearest" });
    if (mode === "rename") popover.current?.querySelector("input")?.focus();
    if (mode === "delete") popover.current?.querySelector("button")?.focus();
  }, [openId, mode, actionError]);

  function closeMenu() {
    setOpenId(null);
    trigger.current?.focus();
  }

  async function change(item: HistoryItem, changes?: { title?: string; pinned?: boolean }) {
    if (busy || pending.current) return;
    pending.current = true;
    setSaving(true);
    setActionError(null);
    try {
      const result = await mutateHistory(API_URL, token, item.id, changes);
      if (result.unauthorized) return auth.current();
      if (result.item) {
        const updated = result.item;
        setItems((current) => current.map((entry) => entry.id === updated.id ? updated : entry)
          .sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)) || Date.parse(b.updated_at) - Date.parse(a.updated_at)));
        closeMenu();
      } else {
        setItems((current) => current.filter((entry) => entry.id !== item.id));
        setOpenId(null);
        if (openRow.current?.contains(document.activeElement)) nav.current?.focus();
        onDeleted(item.id);
      }
      setReload((current) => current + 1);
    } catch (failure) {
      setActionError(failure instanceof Error && !(failure instanceof TypeError) ? failure.message : "No se pudo conectar. Intenta de nuevo.");
    } finally {
      pending.current = false;
      setSaving(false);
    }
  }

  return <nav ref={nav} tabIndex={-1} className="a3-history" aria-label="Historial privado de conversaciones" aria-busy={loading}>
    {loading && <p role="status">Cargando historial…</p>}
    {error && <p role="alert">{error}</p>}
    {!loading && !error && items.length === 0 && <p>No hay conversaciones guardadas.</p>}
    <ul className="a3-history-list">
      {items.map((item) => {
        const open = item.id === openId;
        const label = item.title || "Conversación sin título";
        return (
          <li
            key={item.id}
            ref={open ? openRow : undefined}
            className="campus-history-row"
            onKeyDown={(event) => {
              if (event.key !== "Escape" || !open || saving || event.nativeEvent.isComposing) return;
              event.preventDefault();
              closeMenu();
            }}
          >
            <button
              type="button"
              className="a3-history-item"
              aria-current={item.id === active ? "true" : undefined}
              disabled={busy || saving || item.id === active}
              onClick={() => {
                setOpenId(null);
                onSelect(item.id);
              }}
            >
              <span>{label}</span>
              <small>
                {item.pinned && <HugeiconsIcon icon={PinIcon} size={13} aria-label="Fijada" />}
                {new Date(item.updated_at).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "numeric", timeZone: "America/Monterrey" })}
              </small>
            </button>
            <button
              ref={open ? trigger : undefined}
              type="button"
              className="campus-history-more"
              aria-label={`Opciones de ${label}`}
              aria-expanded={open}
              aria-controls={open ? menuId : undefined}
              disabled={busy || saving}
              onClick={() => {
                setOpenId(open ? null : item.id);
                setMode("actions");
                setActionError(null);
              }}
            >
              <HugeiconsIcon icon={MoreHorizontalIcon} size={18} aria-hidden="true" />
            </button>
            {open && (
              <div ref={popover} id={menuId} className="campus-popover campus-history-popover" aria-busy={saving}>
                {mode === "actions" && (
                  <>
                    <button type="button" className="campus-menu-row" disabled={saving || busy} onClick={() => void change(item, { pinned: !item.pinned })}>
                      <HugeiconsIcon icon={item.pinned ? PinOffIcon : PinIcon} size={16} aria-hidden="true" />
                      {item.pinned ? "Desfijar" : "Fijar"}
                    </button>
                    <button type="button" className="campus-menu-row" disabled={saving || busy} onClick={() => {
                      setTitle(item.title);
                      setMode("rename");
                      setActionError(null);
                    }}>
                      <HugeiconsIcon icon={PencilEdit01Icon} size={16} aria-hidden="true" />
                      Cambiar el nombre
                    </button>
                    <button type="button" className="campus-menu-row campus-history-danger" disabled={saving || busy} onClick={() => {
                      setMode("delete");
                      setActionError(null);
                    }}>
                      <HugeiconsIcon icon={Delete02Icon} size={16} aria-hidden="true" />
                      Eliminar
                    </button>
                  </>
                )}
                {mode === "rename" && (
                  <form className="campus-history-form" onSubmit={(event) => {
                    event.preventDefault();
                    if (title.trim()) void change(item, { title: title.trim() });
                  }}>
                    <label htmlFor={titleId}>Nombre de la conversación</label>
                    <input id={titleId} className="campus-control" value={title} maxLength={60} required disabled={saving} onChange={(event) => setTitle(event.target.value)} />
                    <div className="campus-history-confirm">
                      <button type="button" disabled={saving} onClick={closeMenu}>Cancelar</button>
                      <button type="submit" disabled={saving || busy || !title.trim()}>Guardar</button>
                    </div>
                  </form>
                )}
                {mode === "delete" && (
                  <div className="campus-history-form">
                    <p>¿Eliminar esta conversación?</p>
                    <div className="campus-history-confirm">
                      <button type="button" disabled={saving} onClick={closeMenu}>Cancelar</button>
                      <button type="button" className="campus-history-danger" disabled={saving || busy} onClick={() => void change(item)}>Eliminar</button>
                    </div>
                  </div>
                )}
                {actionError && <p className="campus-history-danger" role="alert">{actionError}</p>}
              </div>
            )}
          </li>
        );
      })}
    </ul>
  </nav>;
}
