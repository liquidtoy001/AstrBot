import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import ts from "typescript";

function loadMessages() {
  const source = readFileSync(
    new URL("../src/composables/useMessages.ts", import.meta.url),
    "utf8",
  );
  const ast = ts.createSourceFile(
    "messages.ts",
    source,
    ts.ScriptTarget.Latest,
    true,
  );
  const names = new Set([
    "normalizeHistoryRecord",
    "upsertToolCall",
    "finishToolCall",
    "markMessageStarted",
    "normalizeMessageParts",
    "normalizePartsInternal",
    "extractReasoningText",
    "messageBlocks",
    "isEmptyPlainPart",
    "isThinkingPart",
  ]);
  const functions = [];
  const visit = (node) => {
    if (ts.isFunctionDeclaration(node) && names.has(node.name?.text)) {
      functions.push(node.getText(ast));
    }
    ts.forEachChild(node, visit);
  };
  visit(ast);
  assert.equal(functions.length, names.size);
  const context = vm.createContext({ exports: {} });
  vm.runInContext(ts.transpile(functions.join("\n")), context);

  return context;
}

test("history pages retain reasoning boundaries and complete tool results", () => {
  const context = loadMessages();
  const parts = [
    { type: "think", think: "Before the tool" },
    {
      type: "tool_call",
      tool_calls: [{ id: "tool-1", name: "search", result: "Complete result" }],
    },
    { type: "plain", text: "Intermediate answer" },
    { type: "think", think: "After the tool" },
    { type: "plain", text: "Final answer" },
  ];
  const record = context.normalizeHistoryRecord({
    id: 1,
    content: { type: "bot", message: parts },
  });
  assert.deepEqual(JSON.parse(JSON.stringify(record.content.message)), parts);
  const blocks = context.messageBlocks(record.content);
  assert.deepEqual(JSON.parse(JSON.stringify(blocks)), [
    { kind: "thinking", parts: parts.slice(0, 2) },
    { kind: "content", parts: parts.slice(2, 3) },
    { kind: "thinking", parts: parts.slice(3, 4) },
    { kind: "content", parts: parts.slice(4) },
  ]);
});

test("streamed results and reopened history retain explicit outcomes and call order", () => {
  const { upsertToolCall, finishToolCall, normalizeHistoryRecord } = loadMessages();
  const record = { content: { type: "bot", message: [] } };
  upsertToolCall(record, { id: "a", name: "astrbot_execute_shell", phase: "unknown" });
  finishToolCall(record, { id: "a", outcome: "failed", result: "", ts: 10 });
  // A tool rejected before it starts has only a result frame.
  finishToolCall(record, { id: "b", name: "wait_agent", outcome: "rejected", result: "", ts: 11 });
  const live = record.content.message.flatMap((part) => part.tool_calls);
  const restored = normalizeHistoryRecord(JSON.parse(JSON.stringify(record)))
    .content.message.flatMap((part) => part.tool_calls);
  for (const calls of [live, restored]) {
    assert.deepEqual(Array.from(calls, (call) => [call.id, call.name, call.outcome, call.phase]), [
      ["a", "astrbot_execute_shell", "failed", undefined],
      ["b", "wait_agent", "rejected", undefined],
    ]);
  }
});
