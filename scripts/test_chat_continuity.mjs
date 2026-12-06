import assert from "node:assert/strict";
import test from "node:test";

for (const app of ["estudiantes", "admin"]) {
  const { chatRequestBody, requestChat } = await import(`../apps/${app}/lib/chat-request.ts`);
  const url = "https://example.test/chat";
  const token = "test-token";
  const message = "Pregunta de seguimiento";
  const newBody = { messages: [{ role: "user", content: message }] };
  const existingBody = { ...newBody, conversation_id: "conversation-1" };

  test(`${app}: first message, continuation and reset use the same request contract`, async (t) => {
    const bodies = [];
    t.mock.method(globalThis, "fetch", async (_, { body }) => {
      bodies.push(JSON.parse(body));
      return Response.json({ reply: "Respuesta", conversation_id: "conversation-1" });
    });

    const send = (id) => requestChat(url, token, message, id, new AbortController().signal, assert.fail);
    const first = await send(null);
    await send(first.data.conversation_id);
    await send(null);

    assert.deepEqual(bodies, [newBody, existingBody, newBody]);
    assert.deepEqual(chatRequestBody(message, null), newBody);
  });

  test(`${app}: successful stale-ID recovery returns the new conversation ID`, async (t) => {
    const bodies = [];
    t.mock.method(globalThis, "fetch", async (_, { body }) => {
      bodies.push(JSON.parse(body));
      return bodies.length === 1
        ? Response.json({ code: "conversation_not_found" }, { status: 404 })
        : Response.json({ reply: "Respuesta", conversation_id: "conversation-2" });
    });

    let resets = 0;
    const result = await requestChat(url, token, message, "conversation-1", new AbortController().signal, () => {
      resets++;
    });

    assert.equal(resets, 1);
    assert.equal(result.response.status, 200);
    assert.equal(result.data.conversation_id, "conversation-2");
    assert.deepEqual(bodies, [existingBody, newBody]);
  });

  test(`${app}: stale ID retries once without the ID and preserves the new text`, async (t) => {
    const bodies = [];
    const stale = () => Response.json({ code: "conversation_not_found" }, { status: 404 });
    t.mock.method(globalThis, "fetch", async (_, { body }) => {
      bodies.push(JSON.parse(body));
      return stale();
    });

    let resets = 0;
    const result = await requestChat(url, token, message, "conversation-1", new AbortController().signal, () => {
      resets++;
    });

    assert.equal(resets, 1);
    assert.equal(result.response.status, 404);
    assert.deepEqual(bodies, [existingBody, newBody]);
  });

  test(`${app}: other failures pass through without a retry`, async (t) => {
    const fetchMock = t.mock.method(globalThis, "fetch", async () => (
      Response.json({ detail: "Other error" }, { status: 404 })
    ));
    const result = await requestChat(url, token, message, "conversation-1", new AbortController().signal, assert.fail);
    assert.equal(result.data.detail, "Other error");
    assert.equal(fetchMock.mock.callCount(), 1);
  });

  test(`${app}: leaving the conversation cancels late responses without a retry`, async (t) => {
    const controller = new AbortController();
    const fetchMock = t.mock.method(globalThis, "fetch", async (_, { signal }) => {
      assert.equal(signal, controller.signal);
      controller.abort();
      return Response.json({ code: "conversation_not_found" }, { status: 404 });
    });

    await assert.rejects(
      requestChat(url, token, message, "conversation-1", controller.signal, assert.fail),
      { name: "AbortError" },
    );
    assert.equal(fetchMock.mock.callCount(), 1);
  });
}

test("estudiantes: regeneration never creates a conversation after a stale ID", async (t) => {
  const { requestChat } = await import("../apps/estudiantes/lib/chat-request.ts");
  const fetchMock = t.mock.method(globalThis, "fetch", async (_, { body }) => {
    assert.deepEqual(JSON.parse(body), {
      messages: [{ role: "user", content: "Genera un Word" }],
      conversation_id: "conversation-1",
      regenerate: true,
    });
    return Response.json({ code: "conversation_not_found" }, { status: 404 });
  });
  const result = await requestChat(
    "https://example.test/chat", "test-token", "Genera un Word",
    "conversation-1", new AbortController().signal, assert.fail, true,
  );
  assert.equal(result.response.status, 404);
  assert.equal(fetchMock.mock.callCount(), 1);
});
