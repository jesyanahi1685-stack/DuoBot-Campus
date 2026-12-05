"use client";

import { useEffect, useRef, useState } from "react";
import { API_URL } from "@/lib/config";
import { getHistory, parseHistory, type HistoryItem } from "@/lib/history";

type Props = { token: string; active: string | null; revision: number; busy: boolean; onSelect: (id: string) => void; onNew: () => void; onUnauthorized: () => void };

export default function HistoryPanel({ token, active, revision, busy, onSelect, onNew, onUnauthorized }: Props) {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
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
  }, [token, revision, retry]);

  return <nav className="a3-history" aria-label="Historial privado de conversaciones" aria-busy={loading}>
    <div className="a3-history-actions">
      <button type="button" className="campus-button campus-button-secondary" onClick={onNew} disabled={busy}>+ Nueva conversación</button>
      <button type="button" className="campus-button campus-button-secondary" onClick={() => setRetry(n => n + 1)} disabled={loading} aria-label="Actualizar historial">↻</button>
    </div>
    {loading && <p role="status">Cargando historial…</p>}
    {error && <p role="alert">{error}</p>}
    {!loading && !error && items.length === 0 && <p>No hay conversaciones guardadas.</p>}
    <ul className="a3-history-list">
      {items.map(item => <li key={item.id}>
        <button type="button" className="a3-history-item" aria-current={item.id === active ? "true" : undefined} disabled={busy || item.id === active} onClick={() => onSelect(item.id)}>
          <span>{item.title || "Conversación sin título"}</span><small>{new Date(item.updated_at).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "numeric", timeZone: "America/Monterrey" })}</small>
        </button>
      </li>)}
    </ul>
  </nav>;
}
