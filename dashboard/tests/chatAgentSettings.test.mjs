import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { reactive } from "vue";
import { loadSource, mountSetup } from "./helpers/vueHarness.mjs";

function mountDialog({ routing = {}, configId = "default" } = {}) {
  const calls = [];
  const chatHeader = reactive({
    updateAvailable: false,
    headerDialog: "",
    OPEN_HEADER_DIALOG(dialog) {
      this.headerDialog = dialog;
    },
  });
  const ok = (data) => ({ status: 200, data: { status: "ok", data } });
  const component = loadSource(
    new URL("../src/components/chat/ChatSettingsDialog.vue", import.meta.url),
    {
      "vue-router": { useRouter: () => ({ push: (path) => calls.push(["push", path]) }) },
      "@/api/v1": {
        chatApi: {
          getSessionSettings: async () => ok({ config_id: configId, config_name: "Main" }),
        },
        configRouteApi: {
          list: async () => ok({ routing }),
          upsert: async (umo, body) => (calls.push(["route", umo, body.config_id]), ok({})),
        },
        configProfileApi: {
          get: async (id) =>
            ok({
              config: { agent: { config: { subagents: { enabled: false } } } },
              // The profile also has the persona, context and computer use groups.
              metadata: {
                ai_group: {
                  metadata: {
                    persona: { items: {} },
                    truncate_and_compress: { items: {} },
                    subagents: { items: {} },
                    agent_computer_use: { items: {} },
                    other: {},
                  },
                },
              },
            }),
          update: async (id, config) => (calls.push(["update", id, config]), ok({})),
          create: async (body) => (calls.push(["create", body.name]), ok({ conf_id: "chatui" })),
        },
      },
      "@/components/shared/AstrBotConfigV4.vue": {},
      "@/components/shared/AgentConfigSelector.vue": {},
      "@/utils/chatConfigBinding": {
        getStoredSelectedChatConfigId: () => "default",
        resolveRoutedConfigId: () => "default",
      },
      "@/i18n/composables": {
        useI18n: () => ({ t: (key) => key }),
        useModuleI18n: () => ({ tm: (key) => key }),
        useLanguageSwitcher: () => ({ locale: "en-US", languageOptions: [], switchLanguage() {} }),
      },
      "@/stores/customizer": { useCustomizerStore: () => ({}) },
      "@/stores/chatHeader": { useChatHeaderStore: () => chatHeader },
      "@/stores/auth": { useAuthStore: () => ({ logout: () => calls.push(["logout"]) }) },
    },
  ).default;
  const props = reactive({
    modelValue: false,
    sessionId: "s1",
    enableStreaming: true,
    enableReasoning: true,
    sendShortcut: "enter",
    transportMode: "sse",
  });
  const mounted = mountSetup({
    setup: (_, ctx) =>
      component.setup(props, { ...ctx, emit: (...args) => calls.push(["emit", ...args]) }),
  });
  return { state: mounted.state, calls, chatHeader, stop: mounted.stop };
}

test("update and account close the settings and ask the app header for its dialog", () => {
  for (const dialog of ["update", "account"]) {
    const mounted = mountDialog();
    mounted.state.openHeaderDialog(dialog);
    assert.deepEqual(mounted.calls, [["emit", "update:modelValue", false]]);
    assert.equal(mounted.chatHeader.headerDialog, dialog);
    mounted.stop();
  }
});

test("the page is named after sub-agents in every language", () => {
  const titles = Object.fromEntries(
    ["en-US", "zh-CN", "ja-JP", "ru-RU"].map((locale) => [
      locale,
      JSON.parse(
        readFileSync(
          new URL(`../src/i18n/locales/${locale}/features/chat.json`, import.meta.url),
          "utf8",
        ).trimStart(), // drops a byte order mark
      ).agentSettings.title,
    ]),
  );
  assert.deepEqual(titles, {
    "en-US": "Subagents",
    "zh-CN": "子代理",
    "ja-JP": "サブエージェント",
    "ru-RU": "Субагенты",
  });
});
