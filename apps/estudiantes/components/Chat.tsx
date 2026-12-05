"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import { PlusSignIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import PromptBar from "./PromptBar";
import SplitText from "./SplitText";
import ThoughtLine from "./ThoughtLine";
import { API_URL } from "@/lib/config";
import { requestChat } from "@/lib/chat-request";
import { parseCharts, parseQuota, quotaExceededMessage, type ChartSpec } from "@/lib/chart-spec";
import ChartView from "./ChartView";
import HistoryPanel from "./HistoryPanel";
import { getHistory, parseConversation, quotaFromError, requiresPremium, type QuotaDisplay } from "@/lib/history";
import { createPortal } from "react-dom";

const MAX_QUESTION_LENGTH = 4000;
const examples = [
  "¿Cuál es el promedio de Ingeniería Electrónica, cohorte 2025?",
  "¿Cuál es la asistencia promedio de la cohorte 2025?",
  "¿Cuántos estudiantes ingresaron en 2025?",
];

const greeting = "Hola, ¿En qué puedo ayudarte?";

type Msg = { role: "user" | "assistant"; content: string; charts?: ChartSpec[] };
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

function AssistantMessage({ content }: { content: string }) {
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
              <div key={index} className="campus-table-wrap" tabIndex={0} role="region" aria-label="Tabla de datos">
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
            );
          default:
            return <p key={index}><Inline text={block.text} /></p>;
        }
      })}
    </div>
  );
}

type ChatProps = {
  token: string;
  onUnauthorized: () => void;
  plan?: string;
  onUpgrade: () => void;
  onHistorySelected: () => void;
  quota: QuotaDisplay | null;
  onQuotaChange: (quota: QuotaDisplay | null) => void;
};

export default function Chat({ token, onUnauthorized, plan, onUpgrade, onHistorySelected, quota, onQuotaChange }: ChatProps) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [premiumNeeded, setPremiumNeeded] = useState(false);
  const [historyRevision, setHistoryRevision] = useState(0);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historySlot, setHistorySlot] = useState<HTMLElement | null>(null);
  const [newConversationSlot, setNewConversationSlot] = useState<HTMLElement | null>(null);
  useEffect(() => {
    setHistorySlot(document.getElementById("a3-history-slot"));
    setNewConversationSlot(document.getElementById("campus-new-conversation-slot"));
  }, []);

  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);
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

  const nearLimit = input.length >= MAX_QUESTION_LENGTH - 200;

  function newConversation() {
    if (pending.current) return;
    setLoading(false);
    setConversationId(null);
    setPremiumNeeded(false);
    setMessages([]);
    setInput("");
    setError(null);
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
      onHistorySelected();
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : "No se pudo abrir la conversación.");
        onHistorySelected();
      }
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        if (!controller.signal.aborted) setHistoryLoading(false);
      }
    }
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const draft = input;
    const text = draft.trim();
    if (!text || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    const next: Msg[] = [...messages, { role: "user", content: text }];
    followConversation.current = true;
    setMessages(next);
    setInput("");
    setError(null);
    setPremiumNeeded(false);
    setLoading(true);
    try {
      const { response: res, data } = await requestChat(
        `${API_URL}/chat`, token, text, conversationId, controller.signal, () => { setConversationId(null); setHistoryRevision(n => n + 1); },
      );
      if (controller.signal.aborted) return;
      if (res.status === 401) return onUnauthorized();
      if (!res.ok) {
        onQuotaChange(quotaFromError(data));
        if (requiresPremium(data)) {
          setPremiumNeeded(true);
          throw new Error("Esta consulta requiere el plan Premium.");
        }
        if (res.status === 403) throw new Error("Tu cuenta no tiene permiso para esta consulta.");
        if (res.status === 429 && data.code === "quota_exceeded") {
          throw new Error(plan === "premium" ? "Alcanzaste tu límite diario. Se restablece a medianoche (hora de Monterrey)." : quotaExceededMessage(data.limit));
        }
        if (res.status === 429) throw new Error("Espera un momento antes de volver a enviar la pregunta.");
        if (res.status >= 500) throw new Error("DuoBot no está disponible en este momento. Inténtalo de nuevo más tarde.");
        throw new Error(typeof data.detail === "string" ? data.detail : "No pudimos obtener una respuesta.");
      }
      onQuotaChange(parseQuota(data.quota));
      const charts = parseCharts(data.charts);
      const needsPremium = requiresPremium(data);
      setPremiumNeeded(needsPremium);
      if (typeof data.reply !== "string" || (!data.reply.trim() && !charts.length && !needsPremium)) {
        throw new Error("DuoBot no devolvió una respuesta. Puedes volver a enviar tu pregunta.");
      }
      setConversationId(typeof data.conversation_id === "string" ? data.conversation_id : null);
      setMessages([...next, { role: "assistant", content: data.reply, charts }]);
      setHistoryRevision(n => n + 1);
    } catch (err) {
      if (controller.signal.aborted) return;
      if (err instanceof TypeError) onQuotaChange(null);
      setMessages(messages);
      setInput(draft);
      composer.current?.focus();
      setError(err instanceof Error && !(err instanceof TypeError) ? err.message : "No pudimos conectar. Vuelve a intentarlo.");
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        if (!controller.signal.aborted) setLoading(false);
      }
    }
  }

  const busy = loading || historyLoading;
  const history = <HistoryPanel token={token} active={conversationId} revision={historyRevision} busy={busy} onSelect={openConversation} onUnauthorized={onUnauthorized} />;
  return (
    <>
      {historySlot && createPortal(history, historySlot)}
      {newConversationSlot && createPortal(
        <button type="button" className="campus-menu-row" onClick={newConversation} disabled={busy}>
          <HugeiconsIcon icon={PlusSignIcon} size={18} aria-hidden="true" />
          Nueva conversación
        </button>,
        newConversationSlot,
      )}
    <section className="campus-thread" aria-labelledby="chat-title">
      {messages.length === 0 ? (
        <div className="campus-thread-log">
          <div className="campus-thread-empty">
            <SplitText id="chat-title" text={greeting} />
            <div className="campus-suggestions">
              {examples.map((example) => (
                <button
                  key={example}
                  type="button"
                  className="campus-button campus-suggestion"
                  disabled={busy}
                  onClick={() => {
                    setInput(example);
                    composer.current?.focus();
                  }}
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <>
          <h1 id="chat-title" className="sr-only">{greeting}</h1>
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
                className={message.role === "user" ? "campus-message campus-message-user" : "campus-message"}
              >
                <p className="campus-message-label">{message.role === "user" ? "Tú" : "DuoBot"}</p>
                {message.role === "assistant" ? (
                  <>
                    <AssistantMessage content={message.content} />
                    {message.charts?.map((chart, chartIndex) => <ChartView key={chartIndex} chart={chart} />)}
                  </>
                ) : (
                  <div className="campus-message-content"><p>{message.content}</p></div>
                )}
              </article>
            ))}
          </div>
        </>
      )}
      <div className="campus-thread-feedback">
        <div role="status">
          {loading && (
            <ThoughtLine />
          )}
        </div>
        {historyLoading && <p role="status" className="campus-subtle">Abriendo conversación…</p>}
        {error && <p className="campus-notice campus-notice-error" role="alert">{error}</p>}
        {premiumNeeded && <div className="a3-premium-notice campus-notice campus-notice-warning" role="status">
          <span>Una herramienta de esta consulta requiere Premium.</span>
          {plan === "free" && <button type="button" className="campus-button campus-button-secondary" onClick={onUpgrade}>Mejorar a Premium</button>}
        </div>}
      </div>
      <form onSubmit={send} className="campus-composer">
        <p className="campus-chart-quota" role="status">
          {quota ? `Te quedan ${quota.remaining} de ${quota.limit} mensajes hoy` : "Cuota diaria: se mostrará después de una consulta."}
        </p>
        <PromptBar busy={busy} canSend={Boolean(input.trim())}>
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
            readOnly={busy}
            aria-describedby={nearLimit ? "chat-question-length" : undefined}
            maxLength={MAX_QUESTION_LENGTH}
            placeholder="Escribe tu consulta…"
            className="campus-composer-input"
          />
        </PromptBar>
        {nearLimit && (
          <p id="chat-question-length" className="campus-subtle mt-2 text-right">
            {input.length} de {MAX_QUESTION_LENGTH} caracteres
          </p>
        )}
      </form>
    </section>
    </>
  );
}
