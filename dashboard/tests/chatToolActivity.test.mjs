import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import ts from "typescript";

const source = readFileSync(
  new URL("../src/utils/chatToolActivity.ts", import.meta.url),
  "utf8",
);
const { outputText } = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
});
const { summarizeToolActivity, toolStatusKey } = await import(
  `data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`
);

test("the run heading counts calls without inspecting arguments or result text", () => {
  const calls = [
    { name: "astrbot_file_write_tool", outcome: "failed" },
    { name: "astrbot_file_write_tool", phase: "unknown" },
    { name: "web_search_brave", result: "error", finished_ts: 1 },
    { name: "astrbot_execute_shell", outcome: "completed" },
    { name: "wait_agent", outcome: "rejected" },
    { name: "transfer_to_helper", outcome: "cancelled" },
    { name: "astrbot_file_read_tool" },
    { name: "unrecognized_plugin_tool" },
    { name: "scholar_search_serpapi" },
  ];
  for (const call of calls) {
    for (const field of ["args", "result"]) {
      Object.defineProperty(call, field, {
        get() {
          throw new Error(`private tool ${field}`);
        },
      });
    }
  }
  const summary = summarizeToolActivity([
    { type: "plain", text: "history" },
    { type: "tool_call", tool_calls: calls.slice(0, 4) },
    { type: "think", think: "thought" },
    { type: "tool_call", tool_calls: calls.slice(4) },
  ]);
  assert.equal(summary.toolCount, 9);
  assert.deepEqual(summary.categories, {
    execute: 1,
    read: 1,
    write: 2,
    search: 2,
    delegate: 2,
    other: 1,
  });
  assert.deepEqual(summary.issues.map(toolStatusKey), [
    "toolStatus.failed",
    "toolStatus.interrupted",
    "toolStatus.rejected",
    "toolStatus.cancelled",
  ]);
  assert.equal(toolStatusKey(calls[2]), "toolStatus.done");
  assert.equal(toolStatusKey(calls[6]), "toolStatus.running");
});

test("a late result supersedes an interruption; legacy output text alone never flags failure", () => {
  const tool = { name: "astrbot_file_edit_tool", phase: "unknown" };
  const parts = [{ type: "tool_call", tool_calls: [tool] }];
  assert.deepEqual(summarizeToolActivity(parts).issues, [tool]);
  Object.assign(tool, { finished_ts: 2, result: "failed" });
  assert.equal(summarizeToolActivity(parts).issues.length, 0);
  assert.equal(toolStatusKey(tool), "toolStatus.done");
});
