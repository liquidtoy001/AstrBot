import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import ts from "typescript";

const source = readFileSync(
  new URL("../src/composables/useSessionSubagents.ts", import.meta.url),
  "utf8",
);
const ast = ts.createSourceFile(
  "useSessionSubagents.ts",
  source,
  ts.ScriptTarget.Latest,
  true,
);
const names = new Set(["spawnedAgentIds", "subagentModelName"]);
const functions = [];
ts.forEachChild(ast, (node) => {
  if (ts.isFunctionDeclaration(node) && names.has(node.name?.text))
    functions.push(node.getText(ast).replace(/^export /, ""));
});
assert.equal(functions.length, names.size);
const context = vm.createContext({});
vm.runInContext(ts.transpile(functions.join("\n")), context);

test("chips list the agents of finished spawn_agent calls only", () => {
  const parts = [
    { type: "plain", text: "Starting two reviewers." },
    {
      type: "tool_call",
      tool_calls: [
        { name: "spawn_agent", result: '{"agent_id": "a1", "state": "running"}' },
        { name: "spawn_agent", result: { agent_id: "a2" } },
        // Still running, an error text, and another tool are skipped.
        { name: "spawn_agent" },
        { name: "spawn_agent", result: "Error: too many agents" },
        { name: "read_file", result: '{"agent_id": "not-an-agent"}' },
      ],
    },
  ];
  assert.deepEqual([...context.spawnedAgentIds(parts)], ["a1", "a2"]);
  assert.deepEqual([...context.spawnedAgentIds(undefined)], []);
});

test("chips shorten model names the same way for every provider", () => {
  const name = (model, provider_id = null) =>
    context.subagentModelName({ model, provider_id });
  assert.equal(name("anthropic/claude-haiku-5-5"), "haiku");
  assert.equal(name("openai/gpt-6-luna"), "luna");
  assert.equal(name("gemini-3.1-pro"), "pro");
  assert.equal(name("deepseek-chat"), "deepseek-chat");
  // Without a configured model, the provider id stands in.
  assert.equal(name(null, "my-provider"), "my-provider");
  assert.equal(name(null), "");
});
