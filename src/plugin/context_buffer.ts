import type { GazeFrame } from "./types.js";

export class ContextBuffer {
  private readonly maxFrames: number;
  private readonly frames: GazeFrame[] = [];

  constructor(maxFrames = 60) {
    this.maxFrames = maxFrames;
  }

  push(frame: GazeFrame): void {
    this.frames.push(frame);
    if (this.frames.length > this.maxFrames) {
      this.frames.shift();
    }
  }

  query(windowSecs: number, maxChars: number): GazeFrame[] {
    const cutoff = Date.now() / 1000 - Math.max(windowSecs, 1);
    const recentFrames = this.frames.filter((frame) => frame.ts >= cutoff);
    const uniqueFrames: GazeFrame[] = [];
    const seenTexts = new Set<string>();
    let usedChars = 0;

    for (const frame of recentFrames.reverse()) {
      const text = frame.ocr.text.trim();
      if (!text) {
        continue;
      }

      const normalized = text.replace(/\s+/g, " ").toLowerCase();
      if (seenTexts.has(normalized)) {
        continue;
      }

      const nextChars = usedChars + text.length;
      if (uniqueFrames.length > 0 && nextChars > maxChars) {
        break;
      }

      seenTexts.add(normalized);
      uniqueFrames.push(frame);
      usedChars = nextChars;
    }

    return uniqueFrames.reverse();
  }

  get size(): number {
    return this.frames.length;
  }

  clear(): void {
    this.frames.length = 0;
  }
}
