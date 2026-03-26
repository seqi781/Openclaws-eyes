import { GazeWSClient } from "../ws_client.js";

interface SetGazeTrackingArgs {
  enabled?: boolean;
}

export function createSetGazeTrackingTool(client: GazeWSClient) {
  return {
    name: "set_gaze_tracking",
    description: "暂停或恢复视线追踪服务",
    parameters: {
      type: "object",
      additionalProperties: false,
      properties: {
        enabled: {
          type: "boolean",
          description: "true 为恢复追踪，false 为暂停追踪",
        },
      },
      required: ["enabled"],
    },
    async execute(args: SetGazeTrackingArgs = {}) {
      if (args.enabled) {
        client.resume();
      } else {
        client.pause();
      }

      return {
        ok: true,
        requested_state: args.enabled ? "running" : "paused",
      };
    },
  };
}
