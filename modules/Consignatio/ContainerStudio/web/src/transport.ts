/** Browser mode uses HTTP; Tauri sends the same Unit API calls through its native bridge to the Platform API (/api/studio). */
export function inDesktop(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

type DesktopResponse = { status: number; content_type: string; body_b64: string };

export async function apiFetch(path: string, options?: RequestInit): Promise<Response> {
  if (!inDesktop()) return fetch(path, options);
  const { invoke } = await import("@tauri-apps/api/core");
  const method = options?.method || "GET";
  if (method !== "GET" && method !== "POST") throw new Error("Unsupported desktop request method");
  if (options?.body !== null && options?.body !== undefined && typeof options.body !== "string")
    throw new Error("Desktop requests require JSON text");
  // No URL, credentials, namespace, database selection or arbitrary headers are
  // accepted by the native bridge. Mutations are never automatically replayed.
  const response = await invoke<DesktopResponse>("backend_request", {
    request: { method, path, body: options?.body ? JSON.parse(options.body as string) : null },
  });
  const binary = atob(response.body_b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return new Response(bytes.buffer, { status: response.status, headers: { "Content-Type": response.content_type } });
}

export async function downloadApi(path: string, filename: string): Promise<boolean> {
  if (inDesktop()) {
    const { invoke } = await import("@tauri-apps/api/core");
    const result = await invoke<{ saved: boolean }>("backend_save_export", { path, filename });
    return result.saved;
  }
  const response = await apiFetch(path);
  if (!response.ok) {
    const problem = (await response.json().catch(() => ({}))) as { detail?: string };
    throw new Error(problem.detail || `Export failed (${response.status})`);
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return true;
}
