export function chatRequestBody(message: string, conversationId: string | null, regenerate = false) {
  return {
    messages: [{ role: "user", content: message }],
    ...(conversationId ? { conversation_id: conversationId } : {}),
    ...(regenerate ? { regenerate: true } : {}),
  };
}

export async function requestChat(
  url: string,
  token: string,
  message: string,
  conversationId: string | null,
  signal: AbortSignal,
  onConversationNotFound: () => void,
  regenerate = false,
) {
  async function post(id: string | null) {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify(chatRequestBody(message, id, regenerate)),
      signal,
    });
    const data = response.status === 401 ? {} : (await response.json().catch(() => ({}))) ?? {};
    signal.throwIfAborted();
    return { response, data };
  }

  const result = await post(conversationId);
  if (!regenerate && conversationId && result.response.status === 404 && result.data?.code === "conversation_not_found") {
    onConversationNotFound();
    return post(null);
  }
  return result;
}
