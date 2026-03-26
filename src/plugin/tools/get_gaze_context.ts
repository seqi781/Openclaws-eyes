import { ContextBuffer } from "../context_buffer.js";
import type { GazeContextResult } from "../types.js";
import { GazeWSClient } from "../ws_client.js";

interface GazeContextArgs {
  max_chars?: number;
  time_window_secs?: number;
}

export function createGetGazeContextTool(buffer: ContextBuffer, client: GazeWSClient) {
  return {
    name: "get_gaze_context",
    description:
      "获取用户当前正在注视的屏幕内容（OCR 文字）。当用户提到“这个”“这里”“刚才看到的”时调用此工具。",
    parameters: {
      type: "object",
      additionalProperties: false,
      properties: {
        max_chars: {
          type: "number",
          default: 800,
          description: "返回文字的最大字符数",
        },
        time_window_secs: {
          type: "number",
          default: 10,
          description: "聚合最近 N 秒的注视内容",
        },
      },
    },
    async execute(args: GazeContextArgs = {}): Promise<GazeContextResult> {
      if (!client.isConnected()) {
        return {
          status: "error",
          reason: "视线追踪服务未连接，请先运行: python src/bridge/gaze_server.py",
        };
      }

      const maxChars = Math.max(100, Math.floor(args.max_chars ?? 800));
      const windowSecs = Math.max(1, Math.floor(args.time_window_secs ?? 10));
      const frames = buffer.query(windowSecs, maxChars);

      if (frames.length === 0) {
        return {
          status: "no_content",
          reason: "最近时间窗口内没有可用的注视 OCR 文本",
        };
      }

      const latest = frames[frames.length - 1];
      const result: GazeContextResult = {
        status: "ok",
        text: frames.map((frame) => frame.ocr.text.trim()).join("\n"),
        gaze_confidence: latest.gaze.confidence,
        captured_at: new Date(latest.ts * 1000).toISOString(),
        region: latest.ocr.region
          ? `x=${latest.ocr.region.x}, y=${latest.ocr.region.y}, w=${latest.ocr.region.w}, h=${latest.ocr.region.h}`
          : "unknown",
      };
      buffer.clear();
      return result;
    },
  };
}
