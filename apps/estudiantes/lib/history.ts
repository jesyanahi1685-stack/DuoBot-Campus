import type { ChartSpec } from "./chart-spec";

export type HistoryItem = { id: string; title: string; updated_at: string; pinned?: boolean };
type HistoryChanges = { title?: string; pinned?: boolean };
export type HistoryMessage = { role: "user" | "assistant"; content: string; charts?: ChartSpec[]; attachment?: ChatAttachment };
export type QuotaDisplay = { limit: number; remaining: number };
const record = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const count = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
export function parseHistory(value: unknown): HistoryItem[] {
  if (!Array.isArray(value)) throw new Error("El historial recibido no es válido.");
  return value.filter((v): v is HistoryItem => record(v) && typeof v.id === "string" && !!v.id && typeof v.title === "string" && typeof v.updated_at === "string" && Number.isFinite(Date.parse(v.updated_at)) && (v.pinned === undefined || typeof v.pinned === "boolean"));
}
export function parseConversation(value: unknown, id: string, parseCharts: (value: unknown) => ChartSpec[]): HistoryMessage[] {
  if (!record(value) || value.id !== id || !Array.isArray(value.messages)) throw new Error("La conversación recibida no es válida.");
  return value.messages.map((v): HistoryMessage => {
    if (!record(v) || (v.role !== "user" && v.role !== "assistant") || typeof v.content !== "string") throw new Error("El historial contiene un mensaje no válido.");
    return { role: v.role, content: v.content, ...(v.role === "assistant" ? { charts: parseCharts(v.charts), attachment: parseChatAttachment(v.attachment) } : {}) };
  });
}
export function quotaFromError(value: unknown): QuotaDisplay | null {
  return record(value) && value.code === "quota_exceeded" && count(value.limit) && value.remaining === 0 ? { limit: value.limit, remaining: 0 } : null;
}
export function requiresPremium(value: unknown): boolean {
  return record(value) && (value.premium_required === true || value.code === "premium_required");
}
export async function getHistory(url: string, token: string, signal: AbortSignal, id?: string) {
  const response = await fetch(`${url}/conversations${id === undefined ? "" : `/${encodeURIComponent(id)}`}`, { headers: { Authorization: `Bearer ${token}` }, signal, cache: "no-store" });
  if (response.status === 401) return { unauthorized: true as const, data: null };
  if (!response.ok) throw new Error(response.status === 404 ? "No se encontró la conversación. Recarga la página para actualizar el historial." : "No se pudo recuperar el historial. Intenta de nuevo.");
  const data: unknown = await response.json();
  signal.throwIfAborted();
  return { unauthorized: false as const, data };
}

export async function mutateHistory(url: string, token: string, id: string, changes?: HistoryChanges) {
  const response = await fetch(`${url}/conversations/${encodeURIComponent(id)}`, {
    method: changes ? "PATCH" : "DELETE",
    headers: {
      Authorization: `Bearer ${token}`,
      ...(changes && { "Content-Type": "application/json" }),
    },
    body: changes ? JSON.stringify(changes) : undefined,
  });
  if (response.status === 401) return { unauthorized: true as const, item: null };
  if (response.status === 404) throw new Error("La conversación ya no está disponible.");
  if (!response.ok) throw new Error(changes ? "No se pudo actualizar la conversación." : "No se pudo eliminar la conversación.");
  if (!changes) return { unauthorized: false as const, item: null };
  const [item] = parseHistory([await response.json()]);
  if (!item || item.id !== id) throw new Error("La conversación recibida no es válida.");
  return { unauthorized: false as const, item };
}

const officeFormats = {
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
} as const;

export type ChatAttachment = {
  filename: string;
  content_type: string;
  content_base64: string;
};

export function parseChatAttachment(value: unknown): ChatAttachment | undefined {
  if (typeof value !== "object" || value === null) return;
  const { filename, content_type, content_base64 } = value as Partial<ChatAttachment>;
  if (typeof filename !== "string" || typeof content_base64 !== "string") return;
  const extension = filename.match(/^[^/\\]+\.(docx|xlsx)$/i)?.[1]?.toLowerCase();
  if (extension !== "docx" && extension !== "xlsx") return;
  if (content_type !== officeFormats[extension] || !content_base64 ||
      content_base64.length % 4 !== 0 || !/^[A-Za-z0-9+/]+={0,2}$/.test(content_base64)) return;
  return { filename, content_type, content_base64 };
}

export function downloadChatAttachment(attachment: ChatAttachment) {
  const bytes = Uint8Array.from(atob(attachment.content_base64), (char) => char.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: attachment.content_type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = attachment.filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
