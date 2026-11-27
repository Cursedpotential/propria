// Server-only request authentication for the private advocatio API.
// Byline: Codex · GPT-5 · 2026-09-12

import { createHash, createHmac, randomBytes } from "node:crypto";

export type BffSignatureHeaders = {
  "x-legal-bff-timestamp": string;
  "x-legal-bff-nonce": string;
  "x-legal-bff-signature": string;
};

export function isPublicLegalRequest(request: Request): boolean {
  const configured = process.env.LEGAL_PUBLIC_HOST?.trim().toLowerCase();
  const host = request.headers.get("host")?.trim().toLowerCase().replace(/:\d+$/, "");
  return Boolean(configured) && host === configured?.replace(/:\d+$/, "");
}

export function portalIdentityToken(request: Request): string | undefined {
  return request.headers.get("authorization")?.match(/^Bearer\s+(\S+)$/i)?.[1];
}

export function signBffRequest(
  method: string,
  target: string,
  body: Uint8Array,
  identityToken?: string,
): BffSignatureHeaders {
  const secret = process.env.LEGAL_BFF_SIGNING_SECRET ?? "";
  if (Buffer.byteLength(secret, "utf8") < 32) {
    throw new Error("LEGAL_BFF_SIGNING_SECRET must be at least 32 bytes");
  }
  const timestamp = Math.floor(Date.now() / 1000).toString();
  const nonce = randomBytes(16).toString("hex");
  const bodyHash = createHash("sha256").update(body).digest("hex");
  const fields = [timestamp, nonce, method.toUpperCase(), target, bodyHash];
  if (identityToken !== undefined) {
    fields.push(createHash("sha256").update(identityToken).digest("hex"));
  }
  const message = fields.join("\n");
  const signature = createHmac("sha256", secret).update(message).digest("hex");
  return {
    "x-legal-bff-timestamp": timestamp,
    "x-legal-bff-nonce": nonce,
    "x-legal-bff-signature": signature,
  };
}
