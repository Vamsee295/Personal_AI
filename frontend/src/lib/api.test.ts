import { sse } from "./api";

// SSE events can be split across network chunks; events must come out whole and in order.
it("parses SSE events split across chunks", async () => {
  const chunks = ['data: {"type":"run","run', '_id":"a"}\n\ndata: {"type":"mess', 'age","content":"hi"}\n\n', 'data: {"type":"done"}\n\n'];
  const body = new ReadableStream({
    start(c) { chunks.forEach((s) => c.enqueue(new TextEncoder().encode(s))); c.close(); },
  });
  globalThis.fetch = (async () => new Response(body)) as typeof fetch;

  const out: unknown[] = [];
  for await (const e of sse("/x", new AbortController().signal)) out.push(e);
  expect(out).toEqual([{ type: "run", run_id: "a" }, { type: "message", content: "hi" }, { type: "done" }]);
});
