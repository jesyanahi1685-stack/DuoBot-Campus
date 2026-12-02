export function chatRequestBody(message: string, conversationId: string | null) {
  return {
    messages: [{ role: "user", content: message }],
    ...(conversationId ? { conversation_id: conversationId } : {}),
  };
}

export async function requestChat(
  url: string,
  token: string,
  message: string,
  conversationId: string | null,
  signal: AbortSignal,
  onConversationNotFound: () => void,
) {
  async function post(id: string | null) {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify(chatRequestBody(message, id)),
      signal,
    });
    const data = response.status === 401 ? {} : (await response.json().catch(() => ({}))) ?? {};
    signal.throwIfAborted();
    return { response, data };
  }

  const result = await post(conversationId);
  if (conversationId && result.response.status === 404 && result.data?.code === "conversation_not_found") {
    onConversationNotFound();
    return post(null);
  }
  return result;
}
