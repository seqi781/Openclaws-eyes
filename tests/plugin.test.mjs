import test from "node:test";
import assert from "node:assert/strict";

import register from "../dist/index.js";

test("register exposes expected tools and cleanup", () => {
  const tools = [];
  const cleanups = [];

  const plugin = register({
    config: {
      enabled: false,
      gazeServerPort: 7821,
      ocrLang: "ch",
      captureRadius: 180,
      minGazeConfidence: 0.3,
      ocrFps: 2,
    },
    registerTool(tool) {
      tools.push(tool);
    },
    registerCleanup(callback) {
      cleanups.push(callback);
    },
  });

  assert.equal(plugin.name, "openclaws-eyes");
  assert.equal(typeof plugin.dispose, "function");
  assert.equal(cleanups.length, 1);
  assert.deepEqual(
    tools.map((tool) => tool.name).sort(),
    [
      "get_gaze_context",
      "get_gaze_status",
      "set_gaze_tracking",
      "update_gaze_config",
    ],
  );
});
