import type { GazeClientConfig } from "../types.js";
import { GazeWSClient } from "../ws_client.js";

interface UpdateGazeConfigArgs {
  capture_radius?: number;
  min_gaze_confidence?: number;
  ocr_lang?: string;
  ocr_fps?: number;
}

export function createUpdateGazeConfigTool(client: GazeWSClient) {
  return {
    name: "update_gaze_config",
    description: "更新本地视线追踪服务配置，例如 OCR 语言、截图半径和采样频率",
    parameters: {
      type: "object",
      additionalProperties: false,
      properties: {
        capture_radius: {
          type: "number",
          description: "注视点周围截图半径（像素）",
        },
        min_gaze_confidence: {
          type: "number",
          description: "最低视线置信度阈值（0-1）",
        },
        ocr_lang: {
          type: "string",
          description: "OCR 语言，例如 ch 或 en",
        },
        ocr_fps: {
          type: "number",
          description: "OCR 采样频率上限",
        },
      },
    },
    async execute(args: UpdateGazeConfigArgs = {}) {
      const payload: GazeClientConfig = {};

      if (typeof args.capture_radius === "number") {
        payload.capture_radius = Math.max(50, Math.floor(args.capture_radius));
      }
      if (typeof args.min_gaze_confidence === "number") {
        payload.min_gaze_confidence = Math.min(1, Math.max(0, args.min_gaze_confidence));
      }
      if (typeof args.ocr_lang === "string" && args.ocr_lang) {
        payload.ocr_lang = args.ocr_lang;
      }
      if (typeof args.ocr_fps === "number") {
        payload.ocr_fps = Math.min(10, Math.max(0.5, args.ocr_fps));
      }

      client.setConfig(payload);
      return {
        ok: true,
        applied: payload,
      };
    },
  };
}
