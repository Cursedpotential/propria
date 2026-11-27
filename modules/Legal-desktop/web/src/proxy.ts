// Defense-in-depth for the public Logto (oauth2-proxy)/Traefik ingress.
// Tailnet hosts remain direct and are deliberately not redirected to the sign-in.
// Byline: Codex · GPT-5 · 2026-09-12

import { NextRequest, NextResponse } from "next/server";
import { isPublicLegalRequest, portalIdentityToken, signBffRequest } from "@/lib/auth/bff-signature";

export async function proxy(request: NextRequest): Promise<NextResponse> {
  if (isPublicLegalRequest(request)) {
    const token = portalIdentityToken(request);
    if (!token) {
      return NextResponse.json(
        { detail: "Authenticated public UI session required" },
        { status: 401, headers: { "cache-control": "no-store" } },
      );
    }

    try {
      const apiBase = process.env.LEGAL_API_INTERNAL_URL ?? "http://127.0.0.1:8010";
      const target = "/v1/auth/whoami";
      const identity = await fetch(`${apiBase.replace(/\/$/, "")}${target}`, {
        headers: {
          authorization: `Bearer ${token}`,
          ...signBffRequest("GET", target, new Uint8Array(), token),
        },
        cache: "no-store",
      });
      if (!identity.ok) {
        return NextResponse.json(
          { detail: "Invalid or expired public UI session" },
          { status: 401, headers: { "cache-control": "no-store" } },
        );
      }
    } catch {
      return NextResponse.json(
        { detail: "Public UI authorization unavailable" },
        { status: 503, headers: { "cache-control": "no-store" } },
      );
    }
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
