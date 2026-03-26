export interface GazeRegion {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface OCRBlock {
  text: string;
  confidence: number;
  bbox: number[][];
}

export interface OCRPayload {
  text: string;
  confidence: number;
  is_empty?: boolean;
  region?: GazeRegion;
  blocks?: OCRBlock[];
}

export interface GazePayload {
  x: number;
  y: number;
  confidence: number;
}

export interface GazeFrame {
  type: "gaze_frame";
  ts: number;
  gaze: GazePayload;
  ocr: OCRPayload;
}

export interface StatusMessage {
  type: "status";
  state: "idle" | "calibrating" | "running" | "paused" | "error";
  message?: string;
  fps?: number;
  uptime_secs?: number;
  buffer_frames?: number;
}

export interface GazeContextResult {
  status: "ok" | "no_content" | "error";
  text?: string;
  reason?: string;
  gaze_confidence?: number;
  captured_at?: string;
  region?: string;
}

export interface GazeStatusResult {
  connected: boolean;
  state: StatusMessage["state"];
  fps: number;
  uptime_secs: number;
  buffer_frames: number;
  message?: string;
}

export interface GazeClientConfig {
  capture_radius?: number;
  min_gaze_confidence?: number;
  ocr_lang?: string;
  ocr_fps?: number;
}
