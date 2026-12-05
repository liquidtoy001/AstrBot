import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import ts from "typescript";

function parseJsonSafe(value) {
  if (typeof value !== "string") return value;
  try {
    return JSON.parse(value);
  } catch {
    return value;
  }
}

const source = readFileSync(
  new URL(
    "../src/components/chat/message_list_comps/taskPlan.ts",
    import.meta.url,
  ),
  "utf8",
);
const module = { exports: {} };
vm.runInNewContext(
  ts.transpile(source, {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2022,
  }),
  {
    module,
    exports: module.exports,
    require: (name) => {
      if (name !== "@/composables/useMessages") {
        throw new Error(`unexpected import ${name}`);
      }
      return { parseJsonSafe };
    },
  },
);
const { groupByStep } = module.exports;

const STATUS = { d: "completed", i: "in_progress", p: "pending" };
// plan("dip") is an update whose steps S1, S2, S3 are done, in progress, pending.
const plan = (statuses, result = "Plan updated.") => ({
  type: "tool_call",
  tool_calls: [
    {
      name: "update_plan",
      args: JSON.stringify({
        items: [...statuses].map((s, i) => ({
          content: `S${i + 1}`,
          status: STATUS[s],
        })),
      }),
      result,
    },
  ],
});
const call = (name) => ({
  type: "tool_call",
  tool_calls: [{ name, args: {}, result: "ok" }],
});

// [first step, last step, status, names of the calls under the group]
function groups(parts) {
  const grouped = groupByStep(parts);
  return JSON.parse(
    JSON.stringify(
      grouped.groups.map((g) => [
        g.from + 1,
        g.to + 1,
        g.status,
        g.parts.map((part) => part.tool_calls?.[0]?.name ?? part.type),
      ]),
    ),
  );
}

test("calls go under the step that was in progress", () => {
  assert.deepEqual(
    groups([
      plan("ipp"),
      call("a"),
      plan("dip"),
      call("b"),
      plan("ddi"),
      call("c"),
      plan("ddd"),
    ]),
    [
      [1, 1, "completed", ["a"]],
      [2, 2, "completed", ["b"]],
      [3, 3, "completed", ["c"]],
    ],
  );
});

test("steps ticked in one update form one group", () => {
  assert.deepEqual(
    groups([
      plan("ipppp"),
      call("w1"),
      call("w2"),
      call("w3"),
      plan("dddip"),
      call("r1"),
      plan("ddddd"),
    ]),
    [
      [1, 3, "completed", ["w1", "w2", "w3"]],
      [4, 5, "completed", ["r1"]],
    ],
  );
});

test("without updates during the work everything stays under step 1", () => {
  assert.deepEqual(groups([plan("ipp"), call("a"), call("b")]), [
    [1, 1, "in_progress", ["a", "b"]],
    [2, 2, "pending", []],
    [3, 3, "pending", []],
  ]);
});

test("a rejected update is an ordinary call and keeps the group", () => {
  const parts = [
    plan("ip"),
    call("a"),
    plan("ii", "error: only one step can be in_progress at a time."),
    call("b"),
  ];
  assert.deepEqual(groups(parts), [
    [1, 1, "in_progress", ["a", "update_plan", "b"]],
    [2, 2, "pending", []],
  ]);
  assert.equal(groupByStep(parts).plan.items[1].status, "pending");
});

test("parts before the first update lead, and no plan means no groups", () => {
  const think = { type: "think", think: "Let me plan." };
  assert.deepEqual(
    JSON.parse(JSON.stringify(groupByStep([think, plan("ip")]).lead)),
    [think],
  );
  assert.equal(groupByStep([think, call("a")]), null);
});
