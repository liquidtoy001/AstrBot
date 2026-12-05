import assert from "node:assert/strict";
import test from "node:test";
import { nextTick, reactive } from "vue";
import { loadSource, mountSetup } from "./helpers/vueHarness.mjs";

const plain = (value) => JSON.parse(JSON.stringify(value));

function mountDialog(props) {
  const emitted = [];
  const component = loadSource(
    new URL("../src/components/chat/ProjectDialog.vue", import.meta.url),
    {
      "@/i18n/composables": {
        useI18n: () => ({ t: (key) => key }),
        useModuleI18n: () => ({ tm: (key) => key }),
      },
      "@/utils/desktopRuntime": {
        getDesktopRuntimeInfo: async () => ({ isDesktopRuntime: false }),
      },
    },
  ).default;
  const mounted = mountSetup({
    setup: (_, ctx) =>
      component.setup(props, {
        ...ctx,
        emit: (...args) => emitted.push(args),
      }),
  });
  return { ...mounted, emitted };
}

test("the project dialog loads and saves project instructions and memory", async () => {
  const props = reactive({
    modelValue: false,
    project: {
      project_id: "p1",
      title: "Docs",
      workspace_type: "project",
      agent_md: "Answer in British English.",
      memory_md: "Deploys go out on Fridays.",
    },
    memoryEnabled: true,
    errorMessage: "",
    saving: false,
  });
  const dialog = mountDialog(props);
  try {
    props.modelValue = true;
    await nextTick();
    assert.equal(dialog.state.form.agent_md, "Answer in British English.");
    assert.equal(dialog.state.form.memory_md, "Deploys go out on Fridays.");

    dialog.state.form.memory_md = "";
    dialog.state.handleSave();
    assert.equal(dialog.emitted.at(-1)[0], "save");
    assert.equal(dialog.emitted.at(-1)[1].memory_md, "");
    assert.equal(dialog.emitted.at(-1)[2], "p1");

    // A new project starts empty; the removed shared memory switch is gone.
    props.modelValue = false;
    props.project = null;
    await nextTick();
    props.modelValue = true;
    await nextTick();
    dialog.state.form.title = "New";
    dialog.state.handleSave();
    assert.deepEqual(plain(dialog.emitted.at(-1)[1]), {
      title: "New",
      description: "",
      workspace_type: "project",
      workspace_path: "",
      agent_md: "",
      memory_md: "",
    });
  } finally {
    dialog.stop();
  }
});

test("saving a project sends instructions and memory to the server", async () => {
  const calls = [];
  const { useProjects } = loadSource(
    new URL("../src/composables/useProjects.ts", import.meta.url),
    {
      "@/api/v1": {
        chatApi: {
          listProjects: async () => ({ data: { status: "ok", data: [] } }),
          createProject: async (body) => {
            calls.push(["create", body]);
            return { data: { status: "ok", data: {} } };
          },
          updateProject: async (id, body) => {
            calls.push(["update", id, body]);
            return { data: { status: "ok" } };
          },
        },
      },
    },
  );
  const projects = useProjects();
  await projects.createProject("New", "📁", "", "project", "", "Rules", "Notes");
  await projects.updateProject("p1", "New", "📁", "", "project", "", undefined, "");
  assert.equal(calls[0][1].agent_md, "Rules");
  assert.equal(calls[0][1].memory_md, "Notes");
  assert.equal(calls[1][2].agent_md, undefined);
  assert.equal(calls[1][2].memory_md, "");
  assert.ok(!("shared_memory" in calls[0][1]));
  assert.ok(!("shared_memory" in calls[1][2]));
});
