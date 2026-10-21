/** Exact retained-upload navigation and bounded reader helpers.
 * Inputs: locator/descriptor and an HTTP response. Outputs: display data only.
 * Effects: bounded response reads; no identity, placement or processing authority.
 */
export interface UploadLocator { sha256: string; byte_length: number; name: string }
export interface UploadInspection extends UploadLocator {
  etag: string; content_type: string;
  preview_kind: "text" | "pdf" | "image" | "audio" | "video" | "unsupported";
  preview_url: string;
}
const SHA = /^[a-f0-9]{64}$/;
export const UPLOAD_TEXT_LIMIT = 250_000;

/** Read a retained-byte locator without reconstructing acquisition proof.
 * Input: URL query. Output: validated locator or null. Effects: none.
 * Choose on reload; the backend must reopen the object before displaying content.
 */
export function uploadLocatorFromSearch(search: URLSearchParams): UploadLocator | null {
  const sha256 = search.get("upload_sha256") ?? "";
  const rawLength = search.get("upload_bytes") ?? "";
  const name = search.get("upload_name") ?? "";
  const byte_length = Number(rawLength);
  return SHA.test(sha256) && /^\d+$/.test(rawLength) && Number.isSafeInteger(byte_length)
    && byte_length >= 0 && name.length > 0 && name.length <= 255 ? { sha256, byte_length, name } : null;
}

/** Preserve other selection context while setting or clearing a retained-byte locator.
 * Inputs: existing query and optional locator. Output: independent query. Effects: none.
 * Choose for upload navigation; a locator is never a signed acquisition receipt.
 */
export function withUploadLocator(search: URLSearchParams, locator: UploadLocator | null): URLSearchParams {
  const next = new URLSearchParams(search);
  for (const key of ["upload_sha256", "upload_bytes", "upload_name"]) next.delete(key);
  if (locator) {
    if (!SHA.test(locator.sha256) || !Number.isSafeInteger(locator.byte_length) || locator.byte_length < 0
        || !locator.name || locator.name.length > 255) throw new Error("The retained upload locator is invalid.");
    next.set("upload_sha256", locator.sha256); next.set("upload_bytes", String(locator.byte_length)); next.set("upload_name", locator.name);
  }
  return next;
}

/** Build the fixed inspection endpoint for one retained-byte locator.
 * Inputs: locator and display mode. Output: same-origin route. Effects: none.
 * Choose for metadata-only reopening; this does not start processing.
 */
export function uploadInspectionPath(locator: UploadLocator, mode: string): string {
  return "/api/proffer/upload-inspection?" + new URLSearchParams({ sha256: locator.sha256, expected_byte_length: String(locator.byte_length), name: locator.name, mode });
}

/** Reject a mismatched descriptor or arbitrary content URL before opening a reader.
 * Inputs: untrusted descriptor and expected locator. Output: exact descriptor. Effects: none.
 * Choose after every metadata refresh; no checksum is recomputed here.
 */
export function validateUploadInspection(value: unknown, locator: UploadLocator): UploadInspection {
  const data = value as UploadInspection;
  if (!data || data.sha256 !== locator.sha256 || data.byte_length !== locator.byte_length || data.name !== locator.name
      || data.etag !== '"' + locator.sha256 + '"' || typeof data.content_type !== "string"
      || !["text", "pdf", "image", "audio", "video", "unsupported"].includes(data.preview_kind)
      || typeof data.preview_url !== "string" || !data.preview_url.startsWith("/api/proffer/upload-content?")) {
    throw new Error("The retained upload reader did not confirm the selected object.");
  }
  const url = new URL(data.preview_url, "https://local.invalid");
  if (url.origin !== "https://local.invalid" || url.pathname !== "/api/proffer/upload-content"
      || url.hash || url.searchParams.get("sha256") !== locator.sha256
      || url.searchParams.get("expected_byte_length") !== String(locator.byte_length)
      || url.searchParams.get("name") !== locator.name
      || [...url.searchParams.keys()].some(key => !["sha256", "expected_byte_length", "name", "mode"].includes(key))
      || new Set(url.searchParams.keys()).size !== [...url.searchParams.keys()].length
      || (url.searchParams.has("mode") && !["LIVE", "DEV"].includes(url.searchParams.get("mode")!))) {
    throw new Error("The retained upload reader returned a different content locator.");
  }
  return data;
}

/** Read bounded text after exact ETag, range and length checks.
 * Inputs: descriptor, abort signal and optional fetch adapter. Output: text/truncation.
 * Effects: one bounded content request. Choose for text; media uses streaming readers.
 */
export async function readUploadText(inspection: UploadInspection, signal?: AbortSignal, request: typeof fetch = fetch): Promise<{ text: string; truncated: boolean }> {
  if (inspection.byte_length === 0) return { text: "", truncated: false };
  const length = Math.min(inspection.byte_length, UPLOAD_TEXT_LIMIT);
  const response = await request(inspection.preview_url, { signal, headers: { Range: `bytes=0-${length - 1}` } });
  if (response.status !== 206 || response.headers.get("ETag") !== inspection.etag
      || response.headers.get("Content-Range") !== `bytes 0-${length - 1}/${inspection.byte_length}`
      || response.headers.get("Content-Length") !== String(length)) {
    await response.body?.cancel(); throw new Error("The retained upload reader did not confirm the selected byte range.");
  }
  if (!response.body) throw new Error("The retained upload reader returned no content stream.");
  const reader = response.body.getReader(); const decoder = new TextDecoder(); let size = 0; let text = "";
  try {
    while (true) {
      const item = await reader.read(); if (item.done) break;
      size += item.value.byteLength;
      if (size > length) throw new Error("The retained upload reader exceeded the selected range.");
      text += decoder.decode(item.value, { stream: true });
    }
    if (size !== length) throw new Error("The retained upload reader ended before the selected range.");
    text += decoder.decode(); return { text, truncated: inspection.byte_length > length };
  } finally { await reader.cancel(); reader.releaseLock(); }
}
