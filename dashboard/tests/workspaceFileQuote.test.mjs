import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import ts from "typescript";
import * as vue from "vue";
import { compileScript, parse } from "vue/compiler-sfc";

function load(path, modules = {}) {
  let code = readFileSync(new URL(path, import.meta.url), "utf8");
  if (path.endsWith(".vue")) {
    code = compileScript(parse(code).descriptor, { id: "test" }).content;
  }
  const exports = {};
  const { outputText } = ts.transpileModule(code, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  });
  vm.compileFunction(outputText, ["exports", "require", "document"])(
    exports,
    (name) => modules[name] ?? (name === "vue" ? vue : {}),
    { addEventListener() {}, removeEventListener() {} },
  );
  return exports;
}

const quote = load("../src/utils/workspaceFileQuote.ts");

test("a quote keeps the chosen lines verbatim and rejects ranges outside the file", () => {
  const lines = quote.workspaceFileLines("first\r\nsame\r\n\r\nlast  ");
  assert.equal(lines.length, 4);
  assert.equal(
    quote.formatWorkspaceFileQuote("docs/notes.txt", lines, 2, 4),
    "`docs/notes.txt:L2-L4`\n```\nsame\r\n\r\nlast  \n```",
  );
  assert.equal(
    quote.formatWorkspaceFileQuote("docs/notes.txt", lines, 3, 3),
    "`docs/notes.txt:L3`\n```\n\r\n```",
  );
  // A final newline adds no extra line; fences in the file stay literal.
  const fenced = quote.workspaceFileLines("a\n```\nb\n");
  assert.equal(
    quote.formatWorkspaceFileQuote("a.md", fenced, 1, 3),
    "`a.md:L1-L3`\n````\na\n```\nb\n````",
  );
  for (const [first, last] of [[0, 1], [1, 5], [3, 2], [1, 1.5]]) {
    assert.equal(quote.formatWorkspaceFileQuote("x", lines, first, last), null);
  }
});

test("a late or switched preview is never quoted into another conversation", async () => {
  const requests = new Map();
  const panel = load("../src/components/chat/WorkspaceFilesPanel.vue", {
    vuetify: { useTheme: () => ({ global: { current: vue.ref({ dark: true }) } }) },
    "@/i18n/composables": { useModuleI18n: () => ({ tm: (key) => key }) },
    "@/utils/workspaceFileQuote": quote,
    "@/utils/shiki": {
      ensureShikiLanguages: async () => {},
      renderShikiCode: () => "",
    },
    "@/api/v1": {
      chatApi: {
        listProjectWorkspaceFiles: async () => ({
          data: { status: "ok", data: { entries: [] } },
        }),
        getProjectWorkspaceFile: (_project, path) =>
          new Promise((resolve) =>
            requests.set(path, (content) =>
              resolve({ data: { status: "ok", data: { content } } }),
            ),
          ),
      },
    },
  }).default;
  const quotes = [];
  const props = vue.reactive({
    modelValue: true,
    projectId: "project",
    sessionId: "one",
    workspaceType: "session",
    canQuote: true,
  });
  const scope = vue.effectScope();
  const state = scope.run(() =>
    panel.setup(props, {
      emit: (name, ...args) => name === "quote" && quotes.push(args),
      expose() {},
    }),
  );
  const open = (path) => state.openEntry({ path, type: "file", readable: true });

  // The older request finishes last and must not replace the newer file.
  const first = open("first.txt");
  const second = open("second.txt");
  requests.get("second.txt")("keep\nthis\n");
  await second;
  requests.get("first.txt")("stale");
  await first;
  state.quoteLines.value = { first: 2, last: 2 };
  state.quotePreview();
  assert.deepEqual(quotes, [["`second.txt:L2`\n```\nthis\n```", "project", "one"]]);

  // A preview loaded for conversation one cannot be quoted into conversation two.
  const pending = open("old-session.txt");
  props.sessionId = "two";
  await vue.nextTick();
  requests.get("old-session.txt")("belongs to one");
  await pending;
  state.quotePreview();
  assert.equal(quotes.length, 1);
  scope.stop();
});
