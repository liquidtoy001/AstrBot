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
const names = new Set(["spawnedAgentIds", "subagentFollowUpRoots"]);
const functions = [];
ts.forEachChild(ast, (node) => {
  if (ts.isFunctionDeclaration(node) && names.has(node.name?.text))
    functions.push(node.getText(ast).replace(/^export /, ""));
});
assert.equal(functions.length, names.size);
const context = vm.createContext({});
vm.runInContext(ts.transpile(functions.join("\n")), context);

const user = { content: { type: "user", message: [] } };
const spawn = (...ids) => ({
  content: {
    type: "bot",
    message: [
      {
        type: "tool_call",
        tool_calls: ids.map((id) => ({
          name: "spawn_agent",
          result: JSON.stringify({ agent_id: id }),
        })),
      },
    ],
  },
});
const reply = (...results) => ({
  content: { type: "bot", message: [], subagentResults: results },
});
// The map comes from the vm realm; compare it as plain JSON.
const roots = (records) =>
  JSON.parse(JSON.stringify([...context.subagentFollowUpRoots(records)]));

test("replies to delivered results join the reply that started the agents", () => {
  // Two follow-ups, each answering one of the two agents.
  assert.deepEqual(roots([user, spawn("a1", "a2"), reply("a1"), reply("a2")]), [
    [2, 1],
    [3, 1],
  ]);
  // A follow-up that starts another agent keeps the group going.
  const answerAndSpawn = spawn("a2");
  answerAndSpawn.content.subagentResults = ["a1"];
  assert.deepEqual(roots([user, spawn("a1"), answerAndSpawn, reply("a2")]), [
    [2, 1],
    [3, 1],
  ]);
});

test("a user message, another reply or unrelated results end the group", () => {
  assert.deepEqual(roots([user, spawn("a1"), user, reply("a1")]), []);
  assert.deepEqual(roots([user, spawn("a1"), reply(), reply("a1")]), []);
  assert.deepEqual(roots([user, spawn("a1"), reply("zz")]), []);
  assert.deepEqual(roots([user, reply("a1")]), []);
});
