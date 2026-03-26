import { GazeWSClient } from "../ws_client.js";

export function createGetGazeStatusTool(client: GazeWSClient) {
  return {
    name: "get_gaze_status",
    description: "检查视线追踪服务是否运行正常",
    parameters: {
      type: "object",
      additionalProperties: false,
      properties: {},
    },
    async execute() {
      return client.getStatus();
    },
  };
}
