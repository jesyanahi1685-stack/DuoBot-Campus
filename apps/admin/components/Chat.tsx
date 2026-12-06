"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import { API_URL } from "@/lib/config";
import { requestChat } from "@/lib/chat-request";
import { parseCharts, parseQuota, quotaExceededMessage } from "@/lib/chart-spec";
import ChartView from "./ChartView";
import HistoryPanel from "./HistoryPanel";
import {
  downloadChatAttachment,
  getHistory,
  parseChatAttachment,
  parseConversation,
  quotaFromError,
  requiresPremium,
  type HistoryMessage,
  type QuotaDisplay,
} from "@/lib/history";

const examples = [
  { label: "Matrícula · 2025", question: "¿Cuántos estudiantes estaban matriculados al cierre de 2025?", restricted: true },
  { label: "Nuevos ingresos · 2025", question: "¿Cuántos nuevos ingresos hubo durante 2025?", restricted: true },
  { label: "Presupuesto y gasto · marzo 2024", question: "¿Cuál fue el presupuesto y gasto de Ingeniería Electrónica en marzo de 2024 (carrera 02)?", restricted: true },
  { label: "Mi perfil", question: "¿Cuál es mi rol dentro del sistema?", restricted: false },
  { label: "Mi suscripción", question: "¿Cuál es mi plan de suscripción actual?", restricted: false },
];

type Msg = HistoryMessage;
type Align = "left" | "right" | "center" | undefined;
type Block =
  | { type: "code"; text: string }
  | { type: "heading"; level: number; text: string }
  | { type: "table"; head: string[]; align: Align[]; rows: string[][] }
  | { type: "ol"; start: number; items: string[] }
  | { type: "ul"; items: string[] }
  | { type: "hr" }
  | { type: "p"; text: string };

const FENCE = /^\s*(`{3,}|~{3,})/;
const HEADING = /^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/;
const ORDERED = /^\s*(\d+)[.)]\s+(.+)$/;
const UNORDERED = /^\s*[-*+]\s+(.+)$/;
const RULE = /^\s*([-*_])(\s*\1){2,}\s*$/;
const SEPARATOR = /^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$/;

function splitRow(line: string): string[] {
  let text = line.trim();
  if (text.startsWith("|")) text = text.slice(1);
  if (text.endsWith("|")) text = text.slice(0, -1);
  return text.split("|").map((cell) => cell.trim());
}

function alignOf(cell: string): Align {
  const c = cell.trim();
  if (c.startsWith(":") && c.endsWith(":")) return "center";
  if (c.endsWith(":")) return "right";
  return undefined;
}

function parseBlocks(content: string): Block[] {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  const isTableStart = (i: number) =>
    i + 1 < lines.length && lines[i].includes("|") && lines[i + 1].includes("|") && SEPARATOR.test(lines[i + 1]);
  const isSpecial = (i: number) =>
    FENCE.test(lines[i]) ||
    HEADING.test(lines[i]) ||
    ORDERED.test(lines[i]) ||
    UNORDERED.test(lines[i]) ||
    RULE.test(lines[i]) ||
    isTableStart(i);

  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i += 1;
      continue;
    }

    const fence = FENCE.exec(line);
    if (fence) {
      const close = new RegExp("^\\s*" + fence[1][0] + "{" + fence[1].length + ",}\\s*$");
      const body: string[] = [];
      i += 1;
      while (i < lines.length && !close.test(lines[i])) body.push(lines[i++]);
      i += 1;
      blocks.push({ type: "code", text: body.join("\n") });
      continue;
    }

    const heading = HEADING.exec(line);
    if (heading) {
      blocks.push({ type: "heading", level: heading[1].length, text: heading[2] });
      i += 1;
      continue;
    }

    if (RULE.test(line) && !isTableStart(i)) {
      blocks.push({ type: "hr" });
      i += 1;
      continue;
    }

    if (isTableStart(i)) {
      const head = splitRow(line);
      const align = splitRow(lines[i + 1]).map(alignOf);
      const rows: string[][] = [];
      i += 2;
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) rows.push(splitRow(lines[i++]));
      blocks.push({ type: "table", head, align, rows });
      continue;
    }

    const ordered = ORDERED.exec(line);
    if (ordered) {
      const items: string[] = [];
      const start = Number(ordered[1]);
      while (i < lines.length && ORDERED.test(lines[i])) items.push(ORDERED.exec(lines[i++])![2]);
      blocks.push({ type: "ol", start, items });
      continue;
    }

    if (UNORDERED.test(line)) {
      const items: string[] = [];
      while (i < lines.length && UNORDERED.test(lines[i])) items.push(UNORDERED.exec(lines[i++])![1]);
      blocks.push({ type: "ul", items });
      continue;
    }

    const paragraph: string[] = [];
    while (i < lines.length && lines[i].trim() && (paragraph.length === 0 || !isSpecial(i))) paragraph.push(lines[i++]);
    blocks.push({ type: "p", text: paragraph.join("\n") });
  }
  return blocks;
}

// Utilidades de descarga de resultados; solo se ejecutan al pulsar un botón.
function downloadTextFile(filename: string, content: string, mime: string) {
  const file = new Blob([content], { type: mime });
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Protege las celdas que Excel podría interpretar como fórmulas.
function csvValue(value: string): string {
  const safe = /^\s*[=+\-@]/.test(value) ? "'" + value : value;
  return `"${safe.replace(/"/g, '""')}"`;
}

function tableToCsv(head: string[], rows: string[][]): string {
  const data = [head, ...rows.map((row) => head.map((_, index) => row[index] ?? ""))];
  return "\uFEFF" + data.map((row) => row.map(csvValue).join(",")).join("\r\n");
}

function Inline({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g);
  return (
    <>
      {parts.map((part, index) => {
        if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) return <strong key={index}>{part.slice(2, -2)}</strong>;
        if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) return <code key={index}>{part.slice(1, -1)}</code>;
        return <Fragment key={index}>{part}</Fragment>;
      })}
    </>
  );
}

function AssistantMessage({ content, messageIndex }: { content: string; messageIndex: number }) {
  return (
    <div className="campus-message-content">
      {parseBlocks(content).map((block, index) => {
        switch (block.type) {
          case "code":
            return <pre key={index} tabIndex={0} aria-label="Bloque de código"><code>{block.text}</code></pre>;
          case "heading": {
            const Tag = block.level <= 2 ? "h3" : "h4";
            return <Tag key={index}><Inline text={block.text} /></Tag>;
          }
          case "hr":
            return <hr key={index} />;
          case "ol":
            return <ol key={index} start={block.start}>{block.items.map((item, n) => <li key={n}><Inline text={item} /></li>)}</ol>;
          case "ul":
            return <ul key={index}>{block.items.map((item, n) => <li key={n}><Inline text={item} /></li>)}</ul>;
          case "table":
            return (
              <div key={index} className="admin-table-block">
                <div className="campus-table-wrap" tabIndex={0} role="region" aria-label="Tabla de datos">
                <table>
                  <thead>
                    <tr>
                      {block.head.map((cell, n) => (
                        <th key={n} scope="col" style={{ textAlign: block.align[n] }}><Inline text={cell} /></th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {block.rows.map((row, r) => (
                      <tr key={r}>
                        {block.head.map((_, n) => (
                          <td key={n} style={{ textAlign: block.align[n] }}><Inline text={row[n] ?? ""} /></td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
                <div className="admin-table-actions">
                  <button
                    type="button"
                    className="campus-button campus-button-secondary admin-result-button"
                    onClick={() => downloadTextFile(
                      `duobot-tabla-${messageIndex + 1}-${index + 1}.csv`,
                      tableToCsv(block.head, block.rows),
                      "text/csv;charset=utf-8"
                    )}
                  >
                    Descargar CSV
                  </button>
                </div>
              </div>
            );
          default:
            return <p key={index}><Inline text={block.text} /></p>;
        }
      })}
    </div>
  );
}

export default function Chat({ token, onUnauthorized, plan, onUpgrade }: { token: string; onUnauthorized: () => void; plan?: string; onUpgrade: () => void }) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [quota, setQuota] = useState<QuotaDisplay | null>(null);
  const [premiumNeeded, setPremiumNeeded] = useState(false);
  const [historyRevision, setHistoryRevision] = useState(0);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [slow, setSlow] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

  useEffect(() => {
    if (!loading) return;
    const timer = window.setTimeout(() => setSlow(true), 10000);
    return () => window.clearTimeout(timer);
  }, [loading]);

  const composer = useRef<HTMLTextAreaElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const followConversation = useRef(true);

  useEffect(() => {
    if (log.current && followConversation.current) {
      log.current.scrollTop = log.current.scrollHeight;
    }
  }, [messages, loading]);

  useEffect(() => {
    const field = composer.current;
    if (!field) return;
    field.style.height = "auto";
    field.style.height = `${Math.min(field.scrollHeight, 192)}px`;
  }, [input]);

  async function copyResult(text: string, index: number) {
    setActionError(null);
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIndex(index);
    } catch {
      setActionError("No se pudo copiar la respuesta. Comprueba los permisos del navegador.");
    }
  }

  function newConversation() {
    if (pending.current) return;
    setLoading(false);
    setConversationId(null);
    setPremiumNeeded(false);
    setMessages([]);
    setInput("");
    setError(null);
    setActionError(null);
    setCopiedIndex(null);
    followConversation.current = true;
    composer.current?.focus();
  }

  async function openConversation(id: string) {
    if (pending.current || id === conversationId) return;
    const controller = new AbortController();
    pending.current = controller;
    setHistoryLoading(true);
    setError(null);
    try {
      const result = await getHistory(API_URL, token, controller.signal, id);
      if (controller.signal.aborted) return;
      if (result.unauthorized) return onUnauthorized();
      const restored = parseConversation(result.data, id, parseCharts);
      setMessages(restored);
      setConversationId(id);
      setInput("");
      setPremiumNeeded(false);
      followConversation.current = true;
      setHistoryOpen(false);
      setCopiedIndex(null);
      setActionError(null);
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "No se pudo abrir la conversación.");
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        if (!controller.signal.aborted) setHistoryLoading(false);
      }
    }
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    const next: Msg[] = [...messages, { role: "user", content: text }];
    followConversation.current = true;
    setMessages(next);
    setInput("");
    setError(null);
    setPremiumNeeded(false);
    setSlow(false);
    setLoading(true);
    try {
      const { response: res, data } = await requestChat(
        `${API_URL}/chat`, token, text, conversationId, controller.signal, () => { setConversationId(null); setHistoryRevision(n => n + 1); },
      );
      if (controller.signal.aborted) return;
      if (res.status === 401) return onUnauthorized();
      if (!res.ok) {
        setQuota(quotaFromError(data));
        if (requiresPremium(data)) {
          setPremiumNeeded(true);
          throw new Error("Esta consulta requiere el plan Premium.");
        }
        if (res.status === 403) throw new Error("Tu cuenta no tiene permiso para esta consulta.");
        if (res.status === 429 && data.code === "quota_exceeded") {
          throw new Error(plan === "premium" ? "Alcanzaste tu límite diario. Se restablece a medianoche (hora de Monterrey)." : quotaExceededMessage(data.limit));
        }
        if (res.status === 429) throw new Error("Se alcanzó un límite de solicitudes. Espera antes de volver a enviar.");
        if (res.status >= 500) throw new Error("El servicio no está disponible en este momento. Inténtalo de nuevo más tarde.");
        throw new Error(typeof data.detail === "string" ? data.detail : "No pudimos obtener una respuesta.");
      }
      setQuota(parseQuota(data.quota));
      const charts = parseCharts(data.charts);
      const needsPremium = requiresPremium(data);
      setPremiumNeeded(needsPremium);
      const attachment = parseChatAttachment(data.attachment);
      if (typeof data.reply !== "string" || (!data.reply.trim() && !charts.length && !attachment && !needsPremium)) {
        throw new Error("DuoBot no devolvió una respuesta válida. Puedes editar tu pregunta e intentarlo de nuevo.");
      }
      setConversationId(typeof data.conversation_id === "string" ? data.conversation_id : null);
      setMessages([...next, { role: "assistant", content: data.reply, charts, attachment }]);
      setHistoryRevision(n => n + 1);
    } catch (err) {
      if (controller.signal.aborted) return;
      if (err instanceof TypeError) setQuota(null);
      // Un intento fallido no forma parte del historial enviado al modelo.
      setMessages(messages);
      setInput(text);
      setError(err instanceof Error && !(err instanceof TypeError) ? err.message : "No pudimos conectar. Comprueba tu conexión e inténtalo de nuevo.");
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        if (!controller.signal.aborted) setLoading(false);
      }
    }
  }

  const busy = loading || historyLoading;
  const history = <HistoryPanel token={token} active={conversationId} revision={historyRevision} busy={busy} onSelect={openConversation} onNew={() => { newConversation(); setHistoryOpen(false); }} onUnauthorized={onUnauthorized} />;
  return (
    <div className="a3-chat-layout">
      <aside className="a3-history-side" data-open={historyOpen} aria-label="Conversaciones">
        <button className="campus-button campus-button-secondary a3-history-toggle" type="button" aria-expanded={historyOpen} aria-controls="a3-admin-history" onClick={() => setHistoryOpen(v => !v)}>Historial de conversaciones</button>
        <div id="a3-admin-history" className="a3-history-body"><h2>Conversaciones</h2>{history}</div>
      </aside>
    <section className="campus-thread" aria-labelledby="chat-title">
      <div className="admin-thread-heading">
        <div><span className="admin-eyebrow">Área de gestión</span><h1 id="chat-title">Consulta administrativa</h1></div>
        <div className="admin-thread-tools">
          <span className="admin-thread-tag">DuoBot · Asistente IA</span>
          {messages.length > 0 && (
            <button type="button" className="campus-button campus-button-secondary admin-new-chat" onClick={newConversation} disabled={busy}>
              Nueva conversación
            </button>
          )}
        </div>
      </div>
      {messages.length === 0 ? (
        <div className="campus-thread-log" tabIndex={0} role="region" aria-label="Preguntas sugeridas">
          <div className="campus-thread-empty">
            <span className="admin-eyebrow">Empieza una consulta</span>
            <h2>¿Qué necesitas consultar hoy?</h2>
            <p>Explora indicadores por periodo o carrera, o consulta tu perfil y suscripción. Selecciona una pregunta para editarla antes de enviarla.</p>
            <div className="campus-suggestions">
              {examples.map((example) => (
                <button
                  key={example.label}
                  type="button"
                  className="campus-button campus-button-secondary admin-suggestion"
                  disabled={busy}
                  onClick={() => {
                    setInput(example.question);
                    composer.current?.focus();
                  }}
                >
                  <span className="admin-suggestion-label">{example.label}</span>
                  <span>{example.question}</span>
                  {example.restricted && <small>Requiere rol admin</small>}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <>
          <div
            ref={log}
            className="campus-thread-log"
            role="log"
            aria-label="Mensajes de la conversación"
            aria-relevant="additions"
            tabIndex={0}
            onScroll={(event) => {
              const region = event.currentTarget;
              followConversation.current = region.scrollHeight - region.scrollTop - region.clientHeight < 64;
            }}
          >
            {messages.map((message, index) => (
              <article
                key={index}
                className={message.role === "user" ? "campus-message campus-message-user" : "campus-message admin-message-assistant"}
              >
                <p className="campus-message-label">{message.role === "user" ? "Tú" : "DuoBot"}</p>
                {message.role === "assistant" ? (
                  <>
                    <AssistantMessage content={message.content} messageIndex={index} />
                    {message.charts?.map((chart, chartIndex) => <ChartView key={chartIndex} chart={chart} />)}
                    {message.attachment && (
                      <div className="campus-chat-download">
                        <button
                          className="campus-button campus-button-secondary"
                          type="button"
                          onClick={() => {
                            if (message.attachment) downloadChatAttachment(message.attachment);
                          }}
                        >
                          Descargar {message.attachment.filename}
                        </button>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="campus-message-content"><p>{message.content}</p></div>
                )}
                {message.role === "assistant" && (
                  <div className="admin-response-actions" role="group" aria-label="Herramientas de la respuesta">
                    <button type="button" className="campus-button campus-button-secondary admin-result-button" onClick={() => copyResult(message.content, index)}>
                      {copiedIndex === index ? "Copiado" : "Copiar respuesta"}
                    </button>
                    <button
                      type="button"
                      className="campus-button campus-button-secondary admin-result-button"
                      onClick={() => downloadTextFile(`duobot-respuesta-${index + 1}.txt`, message.content, "text/plain;charset=utf-8")}
                    >
                      Descargar TXT
                    </button>
                    {copiedIndex === index && <span className="sr-only" role="status">Respuesta copiada al portapapeles</span>}
                  </div>
                )}
              </article>
            ))}
          </div>
        </>
      )}
      <div className="campus-thread-feedback">
        <div role="status" aria-live="polite">{loading && (
          <div className="admin-wait"><span className="admin-spinner" aria-hidden="true" /><div>
            <strong>Consultando a DuoBot…</strong>
            <p>{slow ? "El servidor puede estar iniciándose por inactividad. La consulta sigue pendiente; no es necesario volver a enviarla." : "Espera mientras el asistente procesa tu consulta."}</p>
          </div></div>
        )}</div>
        {historyLoading && <p role="status" className="campus-subtle">Abriendo conversación…</p>}
        {error && <p className="campus-notice campus-notice-error" role="alert">{error}</p>}
        {premiumNeeded && <div className="a3-premium-notice campus-notice campus-notice-warning" role="status">
          <span>Una herramienta de esta consulta requiere Premium. El plan no sustituye el rol administrador.</span>
          {plan === "free" && <button type="button" className="campus-button campus-button-secondary" onClick={onUpgrade}>Mejorar a Premium</button>}
        </div>}
        {actionError && <p className="campus-notice campus-notice-error" role="alert">{actionError}</p>}
      </div>
      <form onSubmit={send} className="campus-composer">
        <p className="campus-chart-quota" role="status">
          {quota ? `Te quedan ${quota.remaining} de ${quota.limit} mensajes hoy` : "Cuota diaria: se mostrará después de una consulta."}
        </p>
        <div className="campus-composer-box">
          <label htmlFor="chat-question" className="sr-only">Tu pregunta</label>
          <textarea
            ref={composer}
            id="chat-question"
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            maxLength={4000}
            readOnly={busy}
            aria-describedby="chat-help"
            placeholder="Escribe una consulta sobre el campus…"
            className="campus-composer-input"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="campus-button campus-send"
            aria-label={loading ? "Enviando" : "Enviar"}
            title="Enviar"
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.25" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M12 19V5M5 12l7-7 7 7" />
            </svg>
          </button>
        </div>
        <p id="chat-help" className="admin-composer-help"><span>Enter para enviar · Mayús + Enter para nueva línea</span><span>{input.length}/4000</span></p>
      </form>
    </section>
    </div>
  );
}
