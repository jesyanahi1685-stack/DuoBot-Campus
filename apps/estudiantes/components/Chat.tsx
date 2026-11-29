"use client";

import { useEffect, useRef, useState } from "react";
import { API_URL } from "@/lib/config";

const examples = ["Resume el desempeño general de los estudiantes.", "Compara el desempeño por año de ingreso."];

type Msg = { role: "user" | "assistant"; content: string };

function AssistantMessage({ content }: { content: string }) {
  const blocks = content.replace(/\r\n/g, "\n").split(/(^[ \t]*\x60{3,}[^\n]*\n[\s\S]*?^[ \t]*\x60{3,}[ \t]*(?=\n|$))/m);
  const ordered = /^[ \t]*(\d+)[.)][ \t]+(.+)$/;
  const unordered = /^[ \t]*[-*+][ \t]+(.+)$/;
  const list = /(^[ \t]*\d+[.)][ \t]+[^\n]+(?:\n[ \t]*\d+[.)][ \t]+[^\n]+)*|^[ \t]*[-*+][ \t]+[^\n]+(?:\n[ \t]*[-*+][ \t]+[^\n]+)*)/m;

  return (
    <div className="campus-message-content">
      {blocks.map((block, index) => {
        if (index % 2 === 1) {
          const code = block.split("\n").slice(1, -1).join("\n");
          return <pre key={index} tabIndex={0} aria-label="Bloque de código"><code>{code}</code></pre>;
        }

        return block.split(list).map((section, part) => {
          if (!section.trim()) return null;
          const lines = section.split("\n");
          const numbered = lines.map((line) => ordered.exec(line));
          const bullets = lines.map((line) => unordered.exec(line));
          const key = index + "-" + part;

          if (numbered.every((item) => item !== null)) {
            return <ol key={key} start={Number(numbered[0][1])}>{numbered.map((item, line) => <li key={line}>{item[2]}</li>)}</ol>;
          }
          if (bullets.every((item) => item !== null)) {
            return <ul key={key}>{bullets.map((item, line) => <li key={line}>{item[1]}</li>)}</ul>;
          }
          return <p key={key}>{section.trim()}</p>;
        });
      })}
    </div>
  );
}

export default function Chat({ token, onUnauthorized }: { token: string; onUnauthorized: () => void }) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const composer = useRef<HTMLTextAreaElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const followConversation = useRef(true);

  useEffect(() => {
    if (log.current && followConversation.current) {
      log.current.scrollTop = log.current.scrollHeight;
    }
  }, [messages, loading]);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || loading) return;
    const next: Msg[] = [...messages, { role: "user", content: text }];
    followConversation.current = true;
    setMessages(next);
    setInput("");
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ messages: next }),
      });
      if (res.status === 401) return onUnauthorized();
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "No pudimos obtener una respuesta.");
      setMessages([...next, { role: "assistant", content: data.reply }]);
    } catch (err) {
      setError(err instanceof Error && !(err instanceof TypeError) ? err.message : "No pudimos conectar. Vuelve a intentarlo.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="campus-thread" aria-labelledby="chat-title">
      <header className="campus-thread-heading">
        <h1 id="chat-title">Consulta estudiantil</h1>
        <p>Conversación con DuoBot</p>
      </header>
      {messages.length === 0 && (
        <div className="campus-thread-log">
          <div className="campus-thread-empty">
            <h2>¿Qué quieres consultar?</h2>
            <p>Elige un ejemplo o escribe una pregunta sobre el desempeño estudiantil.</p>
            <div className="campus-suggestions">
              {examples.map((example) => (
                <button
                  key={example}
                  type="button"
                  className="campus-button campus-button-secondary"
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
      )}
      <div
        ref={log}
        className={messages.length ? "campus-thread-log" : "sr-only"}
        role="log"
        aria-label="Mensajes de la conversación"
        aria-relevant="additions"
        tabIndex={messages.length ? 0 : undefined}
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
              <AssistantMessage content={message.content} />
            ) : (
              <div className="campus-message-content"><p>{message.content}</p></div>
            )}
          </article>
        ))}
      </div>
      <div className="campus-thread-feedback">
        <div role="status">{loading && <p className="campus-notice campus-notice-info">DuoBot está preparando una respuesta…</p>}</div>
        {error && <p className="campus-notice campus-notice-error" role="alert">{error}</p>}
      </div>
      <form onSubmit={send} className="campus-composer">
        <div className="campus-field">
          <label htmlFor="chat-question" className="campus-label">Tu pregunta</label>
          <textarea
            ref={composer}
            id="chat-question"
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            maxLength={4000}
            placeholder="Escribe tu consulta…"
            className="campus-control"
          />
        </div>
        <button type="submit" disabled={loading || !input.trim()} className="campus-button">
          {loading ? "Enviando…" : "Enviar"}
        </button>
      </form>
    </section>
  );
}
