/* Copyright 2026 The InfiniFlow Authors. Licensed under Apache-2.0.
 * Adapted by Codex, 2026-10-21; exact upstream bytes and license are retained beside this file.
 * Change: unknown non-UTF text fails explicitly instead of guessing GBK.
 */
export type TextEncoding = "utf-8" | "utf-16le" | "utf-16be" | "gbk";

/** Decode complete retained text bytes with a BOM or caller-supplied encoding.
 * Inputs: immutable Blob bytes and optional known encoding. Output: complete text.
 * Effects: reads supplied bytes only. Choose for text-file display, not source conversion;
 * unknown invalid UTF-8 remains unavailable instead of silently changing source text.
 */
export const decodeBlobText = async (data: BlobPart, encoding?: TextEncoding): Promise<string> => {
  const buffer = await new Blob([data]).arrayBuffer();
  const bytes = new Uint8Array(buffer, 0, Math.min(3, buffer.byteLength));
  if (bytes[0] === 0xff && bytes[1] === 0xfe) {
    return new TextDecoder("utf-16le", { fatal: true }).decode(buffer);
  }
  if (bytes[0] === 0xfe && bytes[1] === 0xff) {
    return new TextDecoder("utf-16be", { fatal: true }).decode(buffer);
  }
  if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    return new TextDecoder("utf-8", { fatal: true }).decode(buffer);
  }
  try {
    return new TextDecoder(encoding ?? "utf-8", { fatal: true }).decode(buffer);
  } catch {
    throw new Error("The file encoding could not be read without replacing bytes. Supply its known text encoding.");
  }
};
