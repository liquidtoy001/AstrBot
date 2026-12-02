import assert from "node:assert/strict";
import test from "node:test";
import * as pinia from "pinia";
import * as vue from "vue";
import { loadSource, mountTemplate } from "./helpers/vueHarness.mjs";

function loadStore() {
  pinia.setActivePinia(pinia.createPinia());
  const { useChatHeaderStore } = loadSource(
    new URL("../src/stores/chatHeader.ts", import.meta.url),
    { pinia },
  );
  return useChatHeaderStore();
}

test("only an open conversation makes the header title renamable", () => {
  const store = loadStore();
  store.SET_CONTEXT({ title: "Project only" });
  assert.equal(store.titleSessionId, "");

  store.SET_CONTEXT({ title: "Chat", titleSessionId: "s1" });
  assert.equal(store.titleSessionId, "s1");
  store.REQUEST_RENAME("s1", "Renamed");
  assert.deepEqual({ ...store.renameRequest }, { sessionId: "s1", title: "Renamed" });

  store.CLEAR_CONTEXT();
  assert.equal(store.titleSessionId, "");
  assert.equal(store.renameRequest, null);
});

test("the header title renames the open conversation in place", async () => {
  const store = loadStore();
  store.SET_CONTEXT({ title: "Chat", titleSessionId: "s1" });
  const component = loadSource(
    new URL("../src/components/chat/ChatToolbarContext.vue", import.meta.url),
    {
      // The test renderer has no DOM for the title input's v-model directive.
      vue: { ...vue, vModelText: {} },
      "vue-router": {
        useRoute: () => ({ params: {}, query: {}, path: "/chat/s1" }),
        useRouter: () => ({ push() {} }),
      },
      "@lucide/vue": { ChevronDown: {} },
      "@/components/shared/StyledMenu.vue": { default: { render: () => null } },
      "@/components/chat/ProviderModelMenu.vue": { default: { render: () => null } },
      "@/components/chat/ChatUILogo.vue": { default: { render: () => null } },
      "@/i18n/composables": { useModuleI18n: () => ({ tm: (key) => key }) },
      "@/stores/chatHeader": { useChatHeaderStore: () => store },
    },
    {},
    true,
  ).default;
  const mounted = mountTemplate(component);
  const { state } = mounted;
  const [title] = mounted.findAll(
    (node) => node.type === "span" && String(node.props.class).includes("chat-toolbar-context-title"),
  );
  assert.match(title.props.title, /conversation\.renameTitleHint/);
  assert.equal(title.props.tabindex, 0);
  // The test renderer's nodes cannot take focus, so startRename rejects after
  // rendering the input; the edit state is what is checked here.
  await state.startRename().catch(() => {});
  assert.equal(state.editing, true);
  assert.equal(state.draft, "Chat");
  state.draft = "   ";
  state.finishRename(true);
  assert.equal(state.editing, false);
  assert.equal(store.renameRequest, null);

  // Switching conversations cancels the edit.
  await state.startRename().catch(() => {});
  state.draft = "Lost";
  store.SET_CONTEXT({ title: "Other", titleSessionId: "s2" });
  await Promise.resolve();
  assert.equal(state.editing, false);
  assert.equal(store.renameRequest, null);

  // A saved name goes to the conversation the edit started on.
  await state.startRename().catch(() => {});
  state.draft = " Renamed ";
  state.finishRename(true);
  assert.deepEqual({ ...store.renameRequest }, { sessionId: "s2", title: "Renamed" });
  mounted.stop();
});
