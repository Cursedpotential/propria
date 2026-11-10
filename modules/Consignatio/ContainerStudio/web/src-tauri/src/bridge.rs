//! Forward the desktop UI's Unit API calls to the one Container Studio: the Platform API mount at /api/studio.
//!
//! Byline: Claude Code · Opus 5.5 · 2026-11-10 (owner: the desktop app calls the API; the bundled Python
//! sidecar and its private embedded database were archived under archive/2026-11-10-standalone-app-and-desktop-sidecar).
//! The renderer never sees a URL, credential or database handle; it names a Unit API path and this bridge checks
//! it against the same allowlist the sidecar used, then sends it over the tailnet (no login on the tailnet by design).
use base64::{engine::general_purpose::STANDARD, Engine};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::time::Duration;

/// Default Platform API mount; override with CONTAINER_STUDIO_API_BASE (no trailing slash).
pub const DEFAULT_BASE: &str = "https://workbench.tilapia-skilift.ts.net/api/studio";
const MAX_REQUEST: usize = 1024 * 1024;
const MAX_RESPONSE: usize = 34 * 1024 * 1024;
const REQUEST_TIMEOUT: Duration = Duration::from_secs(600);

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ApiRequest {
    pub method: String,
    pub path: String,
    #[serde(default)]
    pub body: Option<Value>,
}

#[derive(Clone, Deserialize, Serialize)]
pub struct ApiResponse {
    pub status: u16,
    pub content_type: String,
    pub body_b64: String,
}

#[derive(Clone)]
pub struct DesktopBridge {
    client: reqwest::Client,
    base: String,
}

fn id_valid(value: &str) -> bool {
    !value.is_empty() && value.len() <= 128 && value.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
}

/// Unit API routes the desktop UI may call; everything else is refused before any network call.
pub fn allowed_path(method: &str, path: &str) -> bool {
    if path.len() > 8192 || path.contains('\\') || path.contains('#') { return false; }
    let path = path.split('?').next().unwrap_or("");
    if !path.starts_with("/api/") { return false; }
    let parts: Vec<_> = path[5..].split('/').collect();
    match (method, parts.as_slice()) {
        ("GET", ["health" | "settings" | "scan-roots" | "containers" | "packages" | "roster" | "findings"]) => true,
        ("GET", ["platform", "outbox"]) => true,
        ("GET", ["containers" | "packages", id]) => id_valid(id),
        ("GET", ["containers", id, "manifest" | "sidecars.zip"]) => id_valid(id),
        ("GET", ["packages", id, "manifest" | "manifest.yaml"]) => id_valid(id),
        ("GET", ["units", id, "bundle"]) => id_valid(id),
        ("POST", ["scans" | "triage"]) => true,
        ("POST", ["platform", "stage", id]) => id_valid(id),
        _ => false,
    }
}

/// Export routes whose bytes the desktop may save to a local file.
pub fn export_path_allowed(path: &str) -> bool {
    allowed_path("GET", path) && (path.ends_with("/manifest.yaml") || path.ends_with("/sidecars.zip")
        || path.ends_with("/bundle?kept_only=true"))
}

impl DesktopBridge {
    /// Build the HTTP client for the Platform API mount. Inputs: optional base override. Side effects: none.
    pub fn new(base: Option<String>) -> Result<Self, String> {
        let base = base.filter(|b| !b.trim().is_empty()).unwrap_or_else(|| DEFAULT_BASE.into());
        let base = base.trim().trim_end_matches('/').to_string();
        if !(base.starts_with("https://") || base.starts_with("http://")) {
            return Err("CONTAINER_STUDIO_API_BASE must be an http(s) URL".into());
        }
        let client = reqwest::Client::builder().timeout(REQUEST_TIMEOUT).build()
            .map_err(|_| "Cannot build the HTTP client")?;
        Ok(Self { client, base })
    }

    pub fn base(&self) -> &str { &self.base }

    /// Send one allowlisted Unit API call to /api/studio and return status, content type and base64 body.
    /// Writes are never retried; a transport error means the outcome is unknown.
    pub async fn request(&self, request: ApiRequest) -> Result<ApiResponse, String> {
        if !allowed_path(&request.method, &request.path) { return Err("Endpoint not allowed".into()); }
        if request.body.as_ref().is_some_and(|body| !body.is_null() && (!body.is_object() || request.method != "POST")) {
            return Err("Only POST requests can carry a JSON object body".into());
        }
        if serde_json::to_vec(&request).map_err(|_| "Cannot encode request")?.len() > MAX_REQUEST {
            return Err("Desktop request too large".into());
        }
        let url = format!("{}{}", self.base, request.path);
        let builder = match request.method.as_str() {
            "GET" => self.client.get(&url),
            "POST" => {
                let b = self.client.post(&url);
                match &request.body { Some(body) if !body.is_null() => b.json(body), _ => b }
            }
            _ => return Err("Unsupported method".into()),
        };
        let response = builder.send().await.map_err(|e| {
            if request.method == "POST" { format!("Platform API unreachable at {}; outcome unknown, not replayed: {e}", self.base) }
            else { format!("Platform API unreachable at {}: {e}", self.base) }
        })?;
        let status = response.status().as_u16();
        let content_type = response.headers().get(reqwest::header::CONTENT_TYPE)
            .and_then(|v| v.to_str().ok()).unwrap_or("application/octet-stream").to_string();
        let bytes = response.bytes().await.map_err(|e| format!("Response read failed: {e}"))?;
        if bytes.len() > MAX_RESPONSE { return Err("Response exceeds desktop limit".into()); }
        Ok(ApiResponse { status, content_type, body_b64: STANDARD.encode(&bytes) })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_unit_api_routes_are_allowed() {
        assert!(allowed_path("GET", "/api/packages/a1/manifest.yaml"));
        assert!(allowed_path("POST", "/api/triage"));
        assert!(!allowed_path("GET", "https://example.com/api/health"));
        assert!(!allowed_path("GET", "/api/%2e%2e/config"));
        assert!(!allowed_path("POST", "/api/settings"));
        assert!(!allowed_path("DELETE", "/api/packages/a"));
        assert!(export_path_allowed("/api/units/a/bundle?kept_only=true"));
        assert!(!export_path_allowed("/api/settings"));
    }
    /// Live: the real Platform API answers /api/health through the bridge (tailnet). Run with --ignored.
    #[test]
    #[ignore]
    fn live_health_through_platform_api() {
        let bridge = DesktopBridge::new(std::env::var("CONTAINER_STUDIO_API_BASE").ok()).unwrap();
        let response = tauri::async_runtime::block_on(bridge.request(ApiRequest {
            method: "GET".into(), path: "/api/health".into(), body: None })).unwrap();
        let body = String::from_utf8(STANDARD.decode(response.body_b64).unwrap()).unwrap();
        assert_eq!(response.status, 200, "{body}");
        assert!(body.contains("\"mode\":\"hosted\""), "{body}");
    }
    #[test]
    fn base_must_be_http() {
        assert!(DesktopBridge::new(Some("file:///x".into())).is_err());
        assert_eq!(DesktopBridge::new(None).unwrap().base(), DEFAULT_BASE);
    }
}
