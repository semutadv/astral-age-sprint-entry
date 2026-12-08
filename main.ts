// Astral Age Sprint: One Minute of Star Magic — entrypoint.
//
// The judge never watches the video; it reads one sheet of eight stills.
// This program hands in that sheet: it copies keyframes.jpg (made from
// video.mp4 by make_video.py, using the kit's exact ffmpeg commands) into
// the output directory as entry.png and prints the resulting path.
//
// Node 22, standard library only.

import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readFileSync,
} from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const SHEET_NAME = "keyframes.jpg";
const OUT_NAME = "entry.png";
const MAX_BYTES = 1_048_576; // the gate's cap: 1 MiB
const SHEET_WIDTH = 1004; // 4 stills of 248 px + 3 gaps of 4 px (the kit's tile)
const SHEET_HEIGHT = 886; // 2 stills of 441 px + 1 gap of 4 px

/**
 * Read a JPEG's pixel dimensions by walking its markers to the first
 * Start-Of-Frame segment. Returns null when the bytes are not a JPEG
 * this reader understands.
 */
function jpegSize(buf: Buffer): { width: number; height: number } | null {
  if (buf.length < 4 || buf[0] !== 0xff || buf[1] !== 0xd8) return null;
  let off = 2;
  while (off + 4 <= buf.length) {
    if (buf[off] !== 0xff) return null;
    const marker = buf[off + 1];
    // Standalone markers carry no length field.
    if (marker === 0xd8 || marker === 0xd9 || (marker >= 0xd0 && marker <= 0xd7)) {
      off += 2;
      continue;
    }
    const len = buf.readUInt16BE(off + 2);
    const isSof =
      marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 &&
      marker !== 0xcc;
    if (isSof) {
      if (off + 9 > buf.length) return null;
      return {
        height: buf.readUInt16BE(off + 5),
        width: buf.readUInt16BE(off + 7),
      };
    }
    off += 2 + len;
  }
  return null;
}

/** Absolute path of the sheet that ships beside this file. */
function sheetPath(): string {
  const here = dirname(fileURLToPath(import.meta.url));
  return join(here, SHEET_NAME);
}

/** Where the sheet must land: $MAKEFUN_OUTPUT_DIR or /output. */
function outputPath(): string {
  const dir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
  return join(dir, OUT_NAME);
}

function main(): void {
  const src = sheetPath();
  if (!existsSync(src)) {
    throw new Error(`keyframe sheet not found next to main.ts: ${src}`);
  }
  const sheet = readFileSync(src);
  if (sheet.length > MAX_BYTES) {
    throw new Error(
      `keyframe sheet is ${sheet.length} bytes, over the ${MAX_BYTES}-byte gate cap`,
    );
  }
  const dims = jpegSize(sheet);
  if (!dims) {
    throw new Error("keyframe sheet is not a readable JPEG");
  }
  if (dims.width !== SHEET_WIDTH || dims.height !== SHEET_HEIGHT) {
    throw new Error(
      `keyframe sheet is ${dims.width}x${dims.height}, expected ` +
        `${SHEET_WIDTH}x${SHEET_HEIGHT} (the kit's 4x2 tile of stills)`,
    );
  }
  const out = outputPath();
  mkdirSync(dirname(out), { recursive: true });
  copyFileSync(src, out);
  const landed = readFileSync(out);
  if (!landed.equals(sheet)) {
    throw new Error("copied entry.png does not match keyframes.jpg byte for byte");
  }
  console.log(out);
}

main();
