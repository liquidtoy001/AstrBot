import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import * as vue from "vue";
import { renderToString } from "vue/server-renderer";

// The standalone /chatbox page has no dashboard header, so the workbench
// launcher must render in place instead of teleporting to a missing target.
test("the workbench launcher renders in place on the standalone chat page", async () => {
  const chat = readFileSync(
    new URL("../src/components/chat/Chat.vue", import.meta.url),
    "utf8",
  );
  const launcher = chat.match(
    /<Teleport to="#chat-workbench-header"[\s\S]*?<\/Teleport>/,
  )[0];
  const html = async (chatboxMode) => {
    const context = {};
    const body = await renderToString(
      vue.createSSRApp({
        template: launcher,
        setup: () => ({
          chatboxMode,
          workbenchVisible: false,
          workbench: null,
          tm: (key) => key,
        }),
        components: { PanelRightOpen: { render: () => null } },
      }),
      context,
    );
    return { body, teleported: Object.values(context.teleports || {}).join("") };
  };

  const standalone = await html(true);
  assert.match(standalone.body, /workbench-launcher/);
  assert.doesNotMatch(standalone.teleported, /workbench-launcher/);

  const dashboard = await html(false);
  assert.doesNotMatch(dashboard.body, /workbench-launcher/);
  assert.match(dashboard.teleported, /workbench-launcher/);
});
