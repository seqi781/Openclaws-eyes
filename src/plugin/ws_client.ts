import WebSocket from "ws";

import { ContextBuffer } from "./context_buffer.js";
import type {
  GazeClientConfig,
  GazeFrame,
  GazeStatusResult,
  StatusMessage,
} from "./types.js";

type ClientState = StatusMessage["state"];

export class GazeWSClient {
  private readonly url: string;
  private readonly buffer: ContextBuffer;
  private socket: WebSocket | null = null;
  private reconnectTimer: NodeJS.Timeout | null = null;
  private disposed = false;
  private connected = false;
  private pendingConfig: GazeClientConfig = {};
  private lastStatus: StatusMessage = {
    type: "status",
    state: "idle",
    message: "未连接到视线服务",
    fps: 0,
    uptime_secs: 0,
    buffer_frames: 0,
  };

  constructor(url: string, buffer: ContextBuffer) {
    this.url = url;
    this.buffer = buffer;
  }

  connect(): void {
    if (this.socket || this.disposed) {
      return;
    }

    const socket = new WebSocket(this.url);
    this.socket = socket;

    socket.on("open", () => {
      this.connected = true;
      this.sendCommand("set_config", this.pendingConfig);
    });

    socket.on("message", (raw) => {
      this.handleMessage(raw.toString());
    });

    socket.on("close", () => {
      this.connected = false;
      this.socket = null;
      this.scheduleReconnect();
    });

    socket.on("error", () => {
      this.connected = false;
    });
  }

  dispose(): void {
    this.disposed = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.socket?.close();
    this.socket = null;
    this.connected = false;
  }

  getStatus(): GazeStatusResult {
    return {
      connected: this.connected,
      state: this.lastStatus.state,
      fps: this.lastStatus.fps ?? 0,
      uptime_secs: this.lastStatus.uptime_secs ?? 0,
      buffer_frames: this.lastStatus.buffer_frames ?? this.buffer.size,
      message: this.lastStatus.message,
    };
  }

  isConnected(): boolean {
    return this.connected;
  }

  setConfig(config: GazeClientConfig): void {
    this.pendingConfig = {
      ...this.pendingConfig,
      ...config,
    };
    this.sendCommand("set_config", this.pendingConfig);
  }

  pause(): void {
    this.sendCommand("pause");
  }

  resume(): void {
    this.sendCommand("resume");
  }

  private sendCommand(cmd: string, payload?: Record<string, unknown>): void {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
      return;
    }

    this.socket.send(
      JSON.stringify({
        type: "command",
        cmd,
        payload,
      }),
    );
  }

  private handleMessage(raw: string): void {
    let parsed: unknown;
    try {
      parsed = JSON.parse(raw);
    } catch {
      return;
    }

    if (!parsed || typeof parsed !== "object" || !("type" in parsed)) {
      return;
    }

    if ((parsed as { type: string }).type === "gaze_frame") {
      this.buffer.push(parsed as GazeFrame);
      return;
    }

    if ((parsed as { type: string }).type === "status") {
      this.lastStatus = parsed as StatusMessage;
    }
  }

  private scheduleReconnect(): void {
    if (this.disposed || this.reconnectTimer) {
      return;
    }

    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, 2000);
  }
}

export function describeRegion(state: ClientState): string {
  switch (state) {
    case "running":
      return "active";
    case "paused":
      return "paused";
    case "calibrating":
      return "calibrating";
    case "error":
      return "error";
    default:
      return "idle";
  }
}
