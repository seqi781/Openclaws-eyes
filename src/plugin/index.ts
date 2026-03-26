import { ContextBuffer } from "./context_buffer.js";
import { createGetGazeContextTool } from "./tools/get_gaze_context.js";
import { createGetGazeStatusTool } from "./tools/get_gaze_status.js";
import { createSetGazeTrackingTool } from "./tools/set_gaze_tracking.js";
import { createUpdateGazeConfigTool } from "./tools/update_gaze_config.js";
import { GazeWSClient } from "./ws_client.js";

interface PluginConfig {
  gazeServerPort?: number;
  enabled?: boolean;
  ocrLang?: string;
  captureRadius?: number;
  minGazeConfidence?: number;
  ocrFps?: number;
}

interface OpenClawLikeApi {
  config?: PluginConfig;
  registerTool?: (tool: unknown, options?: unknown) => unknown;
  onDispose?: (callback: () => void) => void;
  registerCleanup?: (callback: () => void) => void;
}

function getConfig(api: OpenClawLikeApi): Required<PluginConfig> {
  return {
    gazeServerPort: api.config?.gazeServerPort ?? 7821,
    enabled: api.config?.enabled ?? true,
    ocrLang: api.config?.ocrLang ?? "ch",
    captureRadius: api.config?.captureRadius ?? 200,
    minGazeConfidence: api.config?.minGazeConfidence ?? 0.3,
    ocrFps: api.config?.ocrFps ?? 2,
  };
}

function registerCleanup(api: OpenClawLikeApi, cleanup: () => void): void {
  if (typeof api.onDispose === "function") {
    api.onDispose(cleanup);
    return;
  }

  if (typeof api.registerCleanup === "function") {
    api.registerCleanup(cleanup);
  }
}

function registerTool(api: OpenClawLikeApi, tool: unknown): void {
  if (typeof api.registerTool !== "function") {
    return;
  }

  try {
    api.registerTool(tool, { optional: true });
  } catch {
    api.registerTool(tool);
  }
}

export function register(api: unknown) {
  const openClawApi = (api ?? {}) as OpenClawLikeApi;
  const config = getConfig(openClawApi);
  const buffer = new ContextBuffer();
  const wsClient = new GazeWSClient(`ws://localhost:${config.gazeServerPort}`, buffer);
  wsClient.setConfig({
    ocr_lang: config.ocrLang,
    capture_radius: config.captureRadius,
    min_gaze_confidence: config.minGazeConfidence,
    ocr_fps: config.ocrFps,
  });

  if (config.enabled) {
    wsClient.connect();
  }

  registerTool(openClawApi, createGetGazeContextTool(buffer, wsClient));
  registerTool(openClawApi, createGetGazeStatusTool(wsClient));
  registerTool(openClawApi, createSetGazeTrackingTool(wsClient));
  registerTool(openClawApi, createUpdateGazeConfigTool(wsClient));
  registerCleanup(openClawApi, () => wsClient.dispose());

  return {
    name: "openclaws-eyes",
    dispose: () => wsClient.dispose(),
  };
}
