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
const { advancePlan, groupByStep } = module.exports;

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
// advance() is an update that ticks the current step and starts the next.
const advance = (result = "Plan updated.") => ({
  type: "tool_call",
  tool_calls: [
    { name: "update_plan", args: JSON.stringify({ advance: true }), result },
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

test("advance ticks the current step and starts the next, like the backend", () => {
  const LETTER = { completed: "d", in_progress: "i", pending: "p" };
  const statuses = (items) => items.map((item) => LETTER[item.status]).join("");
  const of = (letters) =>
    [...letters].map((s, i) => ({ content: `S${i + 1}`, status: STATUS[s] }));
  // Same cases as tests/unit/test_plan_tools.py.
  assert.equal(statuses(advancePlan(of("dip"))), "ddi");
  assert.equal(statuses(advancePlan(of("ppp"))), "dip");
  assert.equal(statuses(advancePlan(of("ddi"))), "ddd");
  assert.equal(statuses(advancePlan(of("pdi"))), "idd");
  assert.equal(advancePlan(of("dd")), null);
});

test("advance updates fold into the plan and group the calls by step", () => {
  const parts = [
    plan("ipp"),
    call("a"),
    advance(),
    call("b"),
    advance(),
    call("c"),
    advance(),
  ];
  assert.deepEqual(groups(parts), [
    [1, 1, "completed", ["a"]],
    [2, 2, "completed", ["b"]],
    [3, 3, "completed", ["c"]],
  ]);
  assert.equal(groupByStep(parts).plan.done, 3);
});

test("a rejected or planless advance is an ordinary call", () => {
  assert.equal(groupByStep([advance(), call("a")]), null);
  const parts = [
    plan("ip"),
    call("a"),
    advance("error: there is no plan in this turn to advance."),
    call("b"),
  ];
  assert.deepEqual(groups(parts), [
    [1, 1, "in_progress", ["a", "update_plan", "b"]],
    [2, 2, "pending", []],
  ]);
});

test("a whole list sent later replaces the folded plan", () => {
  const parts = [plan("ipp"), advance(), plan("dip"), call("b"), advance()];
  assert.equal(groupByStep(parts).plan.items[2].status, "in_progress");
  assert.equal(groupByStep(parts).plan.done, 2);
});

test("a whole list wins over advance, and a JSON-encoded list is read", () => {
  const encoded = {
    type: "tool_call",
    tool_calls: [
      {
        name: "update_plan",
        args: JSON.stringify({
          items: JSON.stringify([
            { content: "S1", status: "in_progress" },
            { content: "S2", status: "pending" },
            { content: "S3", status: "pending" },
          ]),
        }),
        result: "Plan updated.",
      },
    ],
  };
  const both = plan("dip");
  both.tool_calls[0].args = JSON.stringify({
    ...JSON.parse(both.tool_calls[0].args),
    advance: true,
  });
  const parts = [encoded, call("a"), both, call("b"), advance()];
  assert.deepEqual(groups(parts), [
    [1, 1, "completed", ["a"]],
    [2, 2, "completed", ["b"]],
    [3, 3, "in_progress", []],
  ]);
});
