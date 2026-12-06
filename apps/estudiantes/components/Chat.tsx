"use client";

import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";
import { PlusSignIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import PromptBar from "./PromptBar";
import SplitText from "./SplitText";
import ThoughtLine from "./ThoughtLine";
import { API_URL } from "@/lib/config";
import { requestChat } from "@/lib/chat-request";
import { parseCharts, parseQuota, quotaExceededMessage } from "@/lib/chart-spec";
import ChartView from "./ChartView";
import ArtifactsPanel from "./ArtifactsPanel";
import ChatArtifact from "./ChatArtifact";
import HistoryPanel from "./HistoryPanel";
import {
  getHistory,
  parseChatAttachment,
  parseConversation,
  quotaFromError,
  requiresPremium,
  type HistoryMessage,
  type QuotaDisplay,
} from "@/lib/history";
import { createPortal } from "react-dom";

const MAX_QUESTION_LENGTH = 4000;
const MAX_ATTACHMENTS = 5;
const TEXT_FILE = /\.(txt|md|csv|json|tsv)$/i;
type Attachment = { name: string; text: string };
function composeMessage(input: string, attachments: Attachment[]) {
  const question = input.trim() || (attachments.length ? "Revisa los archivos adjuntos." : "");
  if (!question) return "";
  return [question, ...attachments.map(({ name, text }) => `Archivo: ${name}\n${text}`)].join("\n\n");
}
const examples = [
  "¿Cuál es el promedio de Ingeniería Electrónica, cohorte 2025?",
  "¿Cuál es la asistencia promedio de la cohorte 2025?",
  "¿Cuántos estudiantes ingresaron en 2025?",
];

const greeting = "Hola, ¿En qué puedo ayudarte?";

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
  onQuotaChange: (quota: QuotaDisplay | null) => void;
  artifactsOpen: boolean;
  onArtifactsOpenChange: (open: boolean) => void;
  children?: ReactNode;
};

function conversationArtifacts(messages: Msg[]) {
  return messages.flatMap(({ attachment }, id) => attachment ? [{ id, attachment }] : []);
}

type ArtifactTabs = { ids: number[]; activeId: number | null };

const emptyTabs: ArtifactTabs = { ids: [], activeId: null };

export default function Chat({
  token, onUnauthorized, plan, onUpgrade, onQuotaChange, artifactsOpen, onArtifactsOpenChange, children,
}: ChatProps) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [artifactTabs, setArtifactTabs] = useState<ArtifactTabs>(emptyTabs);
  const [copyStatus, setCopyStatus] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const activeConversation = useRef<string | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [attachmentError, setAttachmentError] = useState<string | null>(null);
  const [readingFiles, setReadingFiles] = useState(false);
  const [draftVersion, setDraftVersion] = useState(0);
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
  const reading = useRef(false);
  const fileReadGeneration = useRef(0);
  const focusNewDraft = useRef(false);

  useEffect(() => () => pending.current?.abort(), []);
  const composer = useRef<HTMLTextAreaElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const followConversation = useRef(true);

  useEffect(() => { activeConversation.current = conversationId; }, [conversationId]);

  useEffect(() => {
    if (focusNewDraft.current) {
      focusNewDraft.current = false;
      composer.current?.focus();
    }
  }, [draftVersion]);

  useEffect(() => {
    if (log.current && followConversation.current) {
      log.current.scrollTop = log.current.scrollHeight;
    }
  }, [messages, loading, artifactsOpen]);

  useEffect(() => {
    const field = composer.current;
    if (!field) return;
    field.style.height = "auto";
    field.style.height = `${Math.min(field.scrollHeight, 192)}px`;
  }, [input]);

  const payload = composeMessage(input, attachments);
  const overLimit = payload.length > MAX_QUESTION_LENGTH;
  const nearLimit = payload.length >= MAX_QUESTION_LENGTH - 200;

  async function addFiles(files: File[]) {
    if (!files.length || reading.current || pending.current) return;
    setAttachmentError(null);
    if (files.length + attachments.length > MAX_ATTACHMENTS) {
      setAttachmentError(`Puedes adjuntar hasta ${MAX_ATTACHMENTS} archivos por mensaje.`);
      return;
    }
    if (files.some((file) => !TEXT_FILE.test(file.name) || file.size > MAX_QUESTION_LENGTH * 4)) {
      setAttachmentError("Selecciona archivos de texto TXT, MD, CSV, JSON o TSV de hasta 16 KB.");
      return;
    }
    reading.current = true;
    setReadingFiles(true);
    const generation = fileReadGeneration.current;
    try {
      const next = await Promise.all(files.map(async (file) => ({
        name: file.name.replace(/[\r\n]/g, " "),
        text: (await file.text()).trim(),
      })));
      if (generation !== fileReadGeneration.current) return;
      if (next.some(({ text }) => !text || /[\u0000\uFFFD]/.test(text))) {
        setAttachmentError("Selecciona archivos de texto UTF-8 con contenido.");
        return;
      }
      if (composeMessage("", [...attachments, ...next]).length > MAX_QUESTION_LENGTH) {
        setAttachmentError("Los adjuntos exceden los 4000 caracteres disponibles por mensaje.");
        return;
      }
      setAttachments([...attachments, ...next]);
      composer.current?.focus();
    } catch {
      if (generation === fileReadGeneration.current) setAttachmentError("No se pudieron leer los archivos seleccionados.");
    } finally {
      if (generation === fileReadGeneration.current) {
        reading.current = false;
        setReadingFiles(false);
      }
    }
  }

  function resetConversation() {
    pending.current?.abort();
    pending.current = null;
    fileReadGeneration.current += 1;
    reading.current = false;
    setReadingFiles(false);
    setHistoryLoading(false);
    setLoading(false);
    setConversationId(null);
    setPremiumNeeded(false);
    setMessages([]);
    setArtifactTabs(emptyTabs);
    setCopyStatus("");
    setInput("");
    setAttachments([]);
    setAttachmentError(null);
    setError(null);
    followConversation.current = true;
    focusNewDraft.current = true;
    setDraftVersion((current) => current + 1);
  }

  function newConversation() {
    if (!pending.current && !reading.current) resetConversation();
  }

  async function openConversation(id: string) {
    if (pending.current || reading.current || id === conversationId) return;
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
      const ids = conversationArtifacts(restored).map(({ id }) => id);
      setArtifactTabs({ ids, activeId: ids.at(-1) ?? null });
      setCopyStatus("");
      setConversationId(id);
      setInput("");
      setAttachments([]);
      setAttachmentError(null);
      setDraftVersion((current) => current + 1);
      setPremiumNeeded(false);
      followConversation.current = true;
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : "No se pudo abrir la conversación.");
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
    await submitTurn(composeMessage(input, attachments));
  }

  async function submitTurn(text: string, regenerate = false) {
    if (!text || text.length > MAX_QUESTION_LENGTH || pending.current || reading.current) return;
    const draft = input;
    const controller = new AbortController();
    pending.current = controller;
    const next: Msg[] = regenerate ? messages.slice(0, -1) : [...messages, { role: "user", content: text }];
    followConversation.current = true;
    if (!regenerate) {
      setMessages(next);
      setInput("");
    }
    setError(null);
    setCopyStatus("");
    setPremiumNeeded(false);
    setLoading(true);
    try {
      const { response: res, data } = await requestChat(
        `${API_URL}/chat`, token, text, conversationId, controller.signal,
        () => { setConversationId(null); setHistoryRevision(n => n + 1); }, regenerate,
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
        if (regenerate && (res.status === 404 || res.status === 409)) {
          throw new Error(typeof data.message === "string" ? data.message : "La conversación cambió. Vuelve a abrirla desde el historial.");
        }
        if (res.status >= 500) throw new Error("DuoBot no está disponible en este momento. Inténtalo de nuevo más tarde.");
        throw new Error(typeof data.detail === "string" ? data.detail : "No pudimos obtener una respuesta.");
      }
      onQuotaChange(parseQuota(data.quota));
      const charts = parseCharts(data.charts);
      const needsPremium = requiresPremium(data);
      setPremiumNeeded(needsPremium);
      const attachment = parseChatAttachment(data.attachment);
      if (typeof data.reply !== "string" || (!data.reply.trim() && !charts.length && !attachment && !needsPremium)) {
        throw new Error("DuoBot no devolvió una respuesta. Puedes volver a enviar tu pregunta.");
      }
      setConversationId(typeof data.conversation_id === "string" ? data.conversation_id : null);
      setMessages([...next, { role: "assistant", content: data.reply, charts, attachment }]);
      if (attachment) {
        openArtifact(next.length);
      } else if (regenerate) {
        closeArtifactTab(next.length);
      }
      if (!regenerate) {
        setAttachments([]);
        setAttachmentError(null);
      }
      setHistoryRevision(n => n + 1);
    } catch (err) {
      if (controller.signal.aborted) return;
      if (err instanceof TypeError) onQuotaChange(null);
      if (!regenerate) {
        setMessages(messages);
        setInput(draft);
        composer.current?.focus();
      }
      setError(err instanceof Error && !(err instanceof TypeError) ? err.message : "No pudimos conectar. Vuelve a intentarlo.");
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        if (!controller.signal.aborted) setLoading(false);
      }
    }
  }

  async function copyResponse(content: string) {
    setCopyStatus("");
    try {
      await navigator.clipboard.writeText(content);
      setCopyStatus("Respuesta copiada.");
    } catch {
      setCopyStatus("No se pudo copiar la respuesta.");
    }
  }

  function openArtifact(id: number) {
    setArtifactTabs((current) => ({
      ids: current.ids.includes(id) ? current.ids : [...current.ids, id],
      activeId: id,
    }));
    onArtifactsOpenChange(true);
  }

  function closeArtifactTab(id: number) {
    setArtifactTabs((current) => {
      const index = current.ids.indexOf(id);
      if (index === -1) return current;
      const ids = current.ids.filter((tab) => tab !== id);
      return {
        ids,
        activeId: current.activeId === id ? ids[index - 1] ?? ids[index] ?? null : current.activeId,
      };
    });
  }

  const busy = loading || historyLoading || readingFiles;
  const artifacts = conversationArtifacts(messages);
  const lastUserMessage = messages.at(-2);
  const canRegenerate = conversationId !== null && lastUserMessage?.role === "user" && messages.at(-1)?.role === "assistant";
  const history = <HistoryPanel token={token} active={conversationId} revision={historyRevision} busy={busy} onSelect={openConversation} onDeleted={(id) => {
    if (id === activeConversation.current) resetConversation();
  }} onUnauthorized={onUnauthorized} />;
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
    <div className="campus-conversation">
    {children}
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
                    {message.attachment && (
                      <ChatArtifact
                        attachment={message.attachment}
                        active={artifactsOpen && artifactTabs.activeId === index}
                        onOpen={() => openArtifact(index)}
                      />
                    )}
                    <div className="campus-response-actions">
                      {message.content.trim() && (
                        <button
                          type="button"
                          className="campus-response-action"
                          aria-label="Copiar respuesta"
                          title="Copiar respuesta"
                          onClick={() => void copyResponse(message.content)}
                        >
                          <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
                            <rect x="8" y="8" width="12" height="12" rx="2" />
                            <path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" />
                          </svg>
                        </button>
                      )}
                      {canRegenerate && index === messages.length - 1 && (
                        <button
                          type="button"
                          className="campus-response-action"
                          aria-label="Regenerar respuesta"
                          title="Regenerar respuesta"
                          disabled={busy}
                          onClick={() => void submitTurn(lastUserMessage.content, true)}
                        >
                          <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <path d="M20 7v5h-5M4 17v-5h5" />
                            <path d="M4.7 8.4A8 8 0 0 1 18 5.7l2 2.3M4 16l2 2.3a8 8 0 0 0 13.3-2.7" />
                          </svg>
                        </button>
                      )}
                    </div>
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
        <p className="sr-only" role="status">{copyStatus}</p>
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
        <PromptBar
          key={draftVersion}
          busy={busy}
          canSend={Boolean(payload) && !overLimit}
          onFiles={addFiles}
          onDictation={(text) => {
            if (pending.current) return;
            setInput((current) => [current.trimEnd(), text.trim()].filter(Boolean).join(" ").slice(0, MAX_QUESTION_LENGTH));
          }}
        >
          {attachments.length > 0 && (
            <ul className="campus-composer-attachments" aria-label="Archivos adjuntos">
              {attachments.map(({ name }, index) => (
                <li key={index}>
                  <span title={name}>{name}</span>
                  <button
                    type="button"
                    disabled={busy}
                    aria-label={`Quitar ${name}`}
                    onClick={() => {
                      setAttachments((current) => current.filter((_, position) => index !== position));
                      setAttachmentError(null);
                    }}
                  >×</button>
                </li>
              ))}
            </ul>
          )}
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
        {readingFiles && <p className="campus-subtle" role="status">Leyendo archivos…</p>}
        {attachmentError && <p className="campus-notice campus-notice-error" role="alert">{attachmentError}</p>}
        {nearLimit && (
          <p id="chat-question-length" className="campus-subtle mt-2 text-right">
            {payload.length} de {MAX_QUESTION_LENGTH} caracteres{overLimit && ". Acorta el mensaje o quita un adjunto."}
          </p>
        )}
      </form>
    </section>
    </div>
    <ArtifactsPanel
      open={artifactsOpen}
      artifacts={artifacts}
      tabs={artifactTabs.ids}
      activeId={artifactTabs.activeId}
      onSelect={openArtifact}
      onCloseTab={closeArtifactTab}
      onClosePanel={() => onArtifactsOpenChange(false)}
    />
    </>
  );
}
