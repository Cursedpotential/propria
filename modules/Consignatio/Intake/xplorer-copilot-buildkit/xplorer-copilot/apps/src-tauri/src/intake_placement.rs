//! Relay bounded placement requests through the single governed placement service.
//!
//! Inputs are allowlisted route DTOs, never arbitrary URLs or renderer credentials.
//! Outputs are unchanged backend objects or typed blockers. Effects are one HTTP
//! request and, on the hosted engine only, a mounted credential read. Choose this
//! bridge for permanent placement; it never substitutes local filesystem actions.

use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::future::Future;
use std::io::Read;
use std::net::{IpAddr, SocketAddr};
use std::path::Path;
use std::sync::LazyLock;
use std::time::Duration;

pub const MAX_REQUEST_BYTES: usize = 1024 * 1024;
const MAX_RESPONSE_BYTES: usize = 2 * 1024 * 1024;
static REQUEST_SLOTS: LazyLock<tokio::sync::Semaphore> =
    LazyLock::new(|| tokio::sync::Semaphore::new(2));

/// Carry one placement action with operating policy separate from the backend body.
/// Inputs: exact method/path, object or null body, LIVE/DEV mode. Outputs: relay DTO.
/// Effects: none; choose for both native and hosted Intake clients.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PlacementRequest {
    pub method: String,
    pub path: String,
    pub body: Option<Value>,
    pub mode: String,
}

/// Preserve a placement failure and its backend resolution context without credentials.
/// Inputs: safe code/message/status and optional backend JSON. Outputs: client error.
/// Effects: none; choose over flattening an actionable blocker into a success record.
#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PlacementError {
    pub code: String,
    pub message: String,
    pub status: u16,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub detail: Option<Value>,
}

/// Construct a local failure without configuration or secret-bearing exception text.
/// Inputs: static public text and HTTP status. Output: typed error. Effects: none.
fn error(code: &str, message: &str, status: u16) -> PlacementError {
    PlacementError {
        code: code.into(),
        message: message.into(),
        status,
        detail: None,
    }
}

/// Recognize a bounded opaque identity that cannot normalize to a different URL path.
/// Input: one ID segment. Output: validity. Effects: none; choose before URL assembly.
fn valid_id(id: &str) -> bool {
    !matches!(id, "." | "..")
        && (1..=256).contains(&id.len())
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_.:-".contains(&b))
}

/// Validate the complete placement DTO before credentials, DNS, or HTTP dispatch.
/// Input: client DTO. Output: validation result. Effects: none; use on both hops.
pub fn validate_request(request: &PlacementRequest) -> Result<(), PlacementError> {
    let parts: Vec<_> = request.path.split('/').collect();
    let allowed = match (request.method.as_str(), parts.as_slice()) {
        ("GET", ["", "units" | "operations" | "receipts", id]) => valid_id(id),
        ("PATCH", ["", "units", id]) => valid_id(id),
        ("POST", ["", "units" | "plans" | "admission"]) => true,
        ("POST", ["", "operations", id, "execute" | "recover"]) => valid_id(id),
        _ => false,
    };
    if !allowed {
        return Err(error(
            "invalid_request",
            "Unsupported shared placement operation",
            422,
        ));
    }
    if !matches!(request.mode.as_str(), "LIVE" | "DEV") {
        return Err(error(
            "invalid_request",
            "Placement operating mode must be LIVE or DEV",
            422,
        ));
    }
    if request.mode == "DEV" && request.method != "GET" {
        return Err(error("dev_write_blocked", "Development writes require an isolated data workspace; no canonical placement write was dispatched", 409));
    }
    if request.body.as_ref().is_some_and(|body| !body.is_object())
        || (request.method == "GET" && request.body.is_some())
        || (request.method != "GET" && request.body.is_none())
    {
        return Err(error(
            "invalid_request",
            "Placement reads require a null body and writes require a JSON object",
            422,
        ));
    }
    if serde_json::to_vec(request)
        .map_err(|_| error("invalid_request", "Invalid placement JSON", 422))?
        .len()
        > MAX_REQUEST_BYTES
    {
        return Err(error(
            "request_too_large",
            "Placement request exceeds 1 MiB",
            413,
        ));
    }
    Ok(())
}

/// Identify the Tailnet address ranges accepted by the desktop endpoint policy.
/// Input: parsed address. Output: membership. Effects: none; never admits loopback.
fn tailscale_ip(ip: IpAddr) -> bool {
    match ip {
        IpAddr::V4(ip) => (u32::from(ip) & 0xffc0_0000) == 0x6440_0000,
        IpAddr::V6(ip) => {
            let s = ip.segments();
            (s[0], s[1], s[2]) == (0xfd7a, 0x115c, 0xa1e0)
        }
    }
}

/// Build a configured endpoint while preserving its explicit reverse-proxy prefix.
/// Inputs: base and native/hosted policy. Output: URL. Effects: none; no default host.
fn endpoint(base: &str, suffix: &str, native: bool) -> Result<reqwest::Url, PlacementError> {
    let mut url = reqwest::Url::parse(base).map_err(|_| {
        error(
            "invalid_configuration",
            "Placement service URL is invalid",
            503,
        )
    })?;
    if !matches!(url.scheme(), "http" | "https")
        || url.host_str().is_none()
        || !url.username().is_empty()
        || url.password().is_some()
        || url.query().is_some()
        || url.fragment().is_some()
        || base.contains('\\')
        || url.path().contains('%')
        || base.split('/').any(|p| matches!(p, "." | ".."))
    {
        return Err(error(
            "invalid_configuration",
            "Placement base URL must have no credentials, query, fragment or ambiguous path",
            503,
        ));
    }
    if native {
        let host = url.host_str().unwrap().trim_matches(['[', ']']);
        let trusted = match host.parse::<IpAddr>() {
            Ok(ip) => tailscale_ip(ip),
            Err(_) => url.scheme() == "https" && host.ends_with(".ts.net"),
        };
        if !trusted {
            return Err(error(
                "invalid_configuration",
                "Native placement endpoint must be a Tailnet address or HTTPS ts.net host",
                503,
            ));
        }
    }
    let path = format!("{}{}", url.path().trim_end_matches('/'), suffix);
    url.set_path(&path);
    Ok(url)
}

/// Read a bounded regular mounted token without exposing its path or value in errors.
/// Input: absolute token file. Output: bearer value. Effects: file read, hosted only.
fn service_token(path: &Path) -> Result<String, PlacementError> {
    let fail = || {
        error(
            "authentication_unavailable",
            "Shared placement authentication is unavailable",
            503,
        )
    };
    if !path.is_absolute() {
        return Err(fail());
    }
    let metadata = std::fs::symlink_metadata(path).map_err(|_| fail())?;
    if !path.is_absolute()
        || !metadata.file_type().is_file()
        || !(32..=4098).contains(&metadata.len())
    {
        return Err(fail());
    }
    let file = std::fs::File::open(path).map_err(|_| fail())?;
    if !file.metadata().map_err(|_| fail())?.is_file() {
        return Err(fail());
    }
    let mut bytes = Vec::new();
    file.take(4099)
        .read_to_end(&mut bytes)
        .map_err(|_| fail())?;
    token_bytes(&bytes).ok_or_else(fail)
}

/// Validate only bearer-safe token bytes with optional terminal CR/LF characters.
/// Input: bounded file bytes. Output: secret string or rejection. Effects: none.
fn token_bytes(bytes: &[u8]) -> Option<String> {
    if bytes.len() > 4098 {
        return None;
    }
    let token = std::str::from_utf8(bytes)
        .ok()?
        .trim_end_matches(['\r', '\n']);
    let core = token.trim_end_matches('=');
    if !(32..=4096).contains(&core.len())
        || token.len() - core.len() > 2
        || !core
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"-._~+/".contains(&b))
    {
        return None;
    }
    Some(token.to_owned())
}

/// Retain an outbound action without deriving Debug for its optional bearer secret.
/// Inputs: validated route and private connection settings. Output: one HTTP action.
/// Effects: none; choose inside the bridge, never serialize it to a client.
struct Outbound {
    method: reqwest::Method,
    url: reqwest::Url,
    body: Option<Value>,
    mode: String,
    bearer: Option<String>,
    native: bool,
}

/// Carry bounded raw response bytes for shared parsing and injectable synthetic tests.
/// Inputs: status and bytes. Output: transport response. Effects: none.
struct WireResponse {
    status: u16,
    bytes: Vec<u8>,
}

/// Reject every non-Tailnet DNS answer and pin the complete approved address set.
/// Inputs: DNS answers. Output: at most 16 addresses. Effects: none; desktop only.
fn approved_addresses(
    addresses: impl IntoIterator<Item = SocketAddr>,
) -> Result<Vec<SocketAddr>, PlacementError> {
    let mut result = Vec::new();
    for address in addresses {
        if !tailscale_ip(address.ip()) || result.len() >= 16 {
            return Err(error(
                "invalid_configuration",
                "Placement hostname resolved outside the Tailnet",
                503,
            ));
        }
        if !result.contains(&address) {
            result.push(address);
        }
    }
    if result.is_empty() {
        return Err(error(
            "unavailable",
            "Placement hostname has no Tailnet address",
            503,
        ));
    }
    Ok(result)
}

/// Send one bounded HTTP action without redirects, ambient proxies, or retries.
/// Input: private outbound action. Output: bounded raw response. Effects: HTTP/DNS.
async fn send_once(out: Outbound) -> Result<WireResponse, PlacementError> {
    let mut builder = reqwest::Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .read_timeout(Duration::from_secs(15))
        .connect_timeout(Duration::from_secs(5))
        .timeout(Duration::from_secs(15));
    if out.native {
        let host = out.url.host_str().unwrap().trim_matches(['[', ']']);
        if host.parse::<IpAddr>().is_err() {
            let port = out.url.port_or_known_default().unwrap();
            let addresses = tokio::time::timeout(
                Duration::from_secs(5),
                tokio::net::lookup_host((host, port)),
            )
            .await
            .map_err(|_| error("timeout", "Placement hostname lookup timed out", 504))?
            .map_err(|_| error("unavailable", "Cannot resolve placement hostname", 503))?;
            let addresses = approved_addresses(addresses)?;
            builder = builder.resolve_to_addrs(host, &addresses);
        }
    }
    let client = builder.build().map_err(|_| {
        error(
            "client_error",
            "Cannot initialize placement connection",
            503,
        )
    })?;
    let mut request = client
        .request(out.method, out.url)
        .header("X-Propria-Operating-Mode", &out.mode)
        .query(&[("mode", &out.mode)]);
    if let Some(token) = out.bearer {
        request = request.bearer_auth(token);
    }
    if let Some(body) = out.body {
        request = request.json(&body);
    }
    let mut response = request.send().await.map_err(network_error)?;
    let status = response.status().as_u16();
    if response
        .content_length()
        .is_some_and(|size| size > MAX_RESPONSE_BYTES as u64)
    {
        return Err(error(
            "response_too_large",
            "Placement response exceeds 2 MiB",
            502,
        ));
    }
    let mut bytes = Vec::new();
    while let Some(chunk) = response.chunk().await.map_err(network_error)? {
        if bytes.len().saturating_add(chunk.len()) > MAX_RESPONSE_BYTES {
            return Err(error(
                "response_too_large",
                "Placement response exceeds 2 MiB",
                502,
            ));
        }
        bytes.extend_from_slice(&chunk);
    }
    Ok(WireResponse { status, bytes })
}

/// Convert transport failures into safe, explicit retry/recovery guidance.
/// Input: reqwest error. Output: typed failure. Effects: none; no URL/body logging.
fn network_error(cause: reqwest::Error) -> PlacementError {
    if cause.is_timeout() {
        error("timeout", "Placement request timed out; retain the same operation and recover in Sources before retrying execution", 504)
    } else {
        error("unavailable", "Shared placement service is unavailable; retain the same unit and operation for recovery in Sources", 503)
    }
}

/// Remove an exact bearer echo from recursively retained upstream JSON strings.
/// Inputs: backend JSON and this request's token. Output: sanitized JSON in place.
/// Effects: memory only; choose before exposing any upstream blocker to a client.
fn redact(value: &mut Value, secret: Option<&str>) {
    match value {
        Value::String(text) => {
            if let Some(secret) = secret {
                *text = text.replace(secret, "[redacted]");
            }
        }
        Value::Array(values) => {
            for v in values {
                redact(v, secret);
            }
        }
        Value::Object(values) => {
            for v in values.values_mut() {
                redact(v, secret);
            }
        }
        _ => {}
    }
}

/// Decode an exact backend object and preserve typed failure/blocker details.
/// Inputs: bounded response and optional token echo filter. Output: object or error.
/// Effects: none; redirects and malformed payloads can never become placement proof.
fn checked_response(response: WireResponse, secret: Option<&str>) -> Result<Value, PlacementError> {
    if response.bytes.len() > MAX_RESPONSE_BYTES {
        return Err(error(
            "response_too_large",
            "Placement response exceeds 2 MiB",
            502,
        ));
    }
    let mut payload: Value = serde_json::from_slice(&response.bytes).map_err(|_| {
        if !(200..300).contains(&response.status) {
            error("backend_error", "Placement service rejected the request without a JSON blocker; placement remains unverified", response.status)
        } else {
            error("invalid_response", "Placement service returned invalid JSON; placement remains unverified", 502)
        }
    })?;
    redact(&mut payload, secret);
    if !(200..300).contains(&response.status) {
        if let Ok(mut typed) = serde_json::from_value::<PlacementError>(payload.clone()) {
            typed.status = response.status;
            return Err(typed);
        }
        let mut failure = error("backend_error", "Shared placement service rejected the request; inspect its blocker and resume the same operation", response.status);
        failure.detail = Some(payload);
        return Err(failure);
    }
    if !payload.is_object() {
        return Err(error(
            "invalid_response",
            "Placement service returned a non-object record; placement remains unverified",
            502,
        ));
    }
    Ok(payload)
}

/// Validate and dispatch exactly once through an injectable preparation/sender seam.
/// Inputs: DTO, private preparation, one sender. Output: exact record or safe error.
/// Effects: at most one prepare/send; choose in production and server-free tests.
async fn relay_with<P, PF, S, SF>(
    request: PlacementRequest,
    prepare: P,
    sender: S,
) -> Result<Value, PlacementError>
where
    P: FnOnce(PlacementRequest) -> PF,
    PF: Future<Output = Result<Outbound, PlacementError>>,
    S: FnOnce(Outbound) -> SF,
    SF: Future<Output = Result<WireResponse, PlacementError>>,
{
    validate_request(&request)?;
    let _permit = REQUEST_SLOTS.try_acquire().map_err(|_| {
        error(
            "busy",
            "Two placement requests are already active; retain the same operation and retry status",
            429,
        )
    })?;
    let out = prepare(request).await?;
    let secret = out.bearer.clone();
    let response = sender(out).await?;
    checked_response(response, secret.as_deref())
}

/// Relay a hosted Intake action to the authenticated shared Go placement service.
/// Input: validated client DTO. Output: exact backend object or typed blocker.
/// Effects: mounted credential read and one HTTP request; use from hosted routing.
pub async fn hosted_placement_request(request: PlacementRequest) -> Result<Value, PlacementError> {
    relay_with(
        request,
        |request| async move {
            let base = std::env::var("PROFFER_PLACEMENT_URL")
                .ok()
                .filter(|s| !s.trim().is_empty())
                .ok_or_else(|| {
                    error(
                        "not_configured",
                        "Shared placement service is not configured; preserve local originals",
                        503,
                    )
                })?;
            let url = endpoint(
                base.trim(),
                &format!("/reference-import/placement{}", request.path),
                false,
            )?;
            let token_path =
                std::env::var("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE").unwrap_or_default();
            let token = service_token(Path::new(&token_path))?;
            Ok(Outbound {
                method: reqwest::Method::from_bytes(request.method.as_bytes()).unwrap(),
                url,
                body: request.body,
                mode: request.mode,
                bearer: Some(token),
                native: false,
            })
        },
        send_once,
    )
    .await
}

/// Forward desktop placement to the explicitly configured hosted Intake engine.
/// Inputs: allowlisted method/path, object/null body, LIVE/DEV operating mode.
/// Output: exact shared backend record or typed blocker. Effects: one Tailnet HTTP
/// request; choose for permanent placement, without desktop service credentials.
#[tauri::command]
pub async fn intake_placement_request(
    method: String,
    path: String,
    body: Option<Value>,
    mode: String,
) -> Result<Value, PlacementError> {
    relay_with(PlacementRequest { method, path, body, mode }, |request| async move {
        let base = std::env::var("INTAKE_PLACEMENT_API_URL").ok().filter(|s| !s.trim().is_empty())
            .ok_or_else(|| error("not_configured", "Native Intake placement is not connected; preserve local originals and configure the hosted service", 503))?;
        let url = endpoint(base.trim(), "/api/intake_placement_request", true)?;
        Ok(Outbound { method: reqwest::Method::POST, url, mode: request.mode.clone(),
            body: Some(serde_json::to_value(request).unwrap()), bearer: None, native: true })
    }, send_once).await
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::sync::atomic::{AtomicUsize, Ordering};
    static RELAY_TEST_LOCK: tokio::sync::Mutex<()> = tokio::sync::Mutex::const_new(());

    fn request(method: &str, path: &str) -> PlacementRequest {
        PlacementRequest {
            method: method.into(),
            path: path.into(),
            body: (method != "GET").then(|| json!({})),
            mode: "LIVE".into(),
        }
    }

    fn outbound(request: PlacementRequest) -> Outbound {
        Outbound {
            method: reqwest::Method::POST,
            url: reqwest::Url::parse("https://intake.example.ts.net").unwrap(),
            body: request.body,
            mode: request.mode,
            bearer: None,
            native: true,
        }
    }

    #[test]
    fn exact_routes_and_ids_only() {
        for (method, path) in [
            ("GET", "/units/unit:1"),
            ("GET", "/operations/op-1"),
            ("GET", "/receipts/op_1"),
            ("PATCH", "/units/u"),
            ("POST", "/units"),
            ("POST", "/plans"),
            ("POST", "/admission"),
            ("POST", "/operations/o/execute"),
            ("POST", "/operations/o/recover"),
        ] {
            assert!(
                validate_request(&request(method, path)).is_ok(),
                "{method} {path}"
            );
        }
        for path in [
            "/units/.",
            "/units/..",
            "/units/a%2fb",
            "/units/a?mode=DEV",
            "/units/a#x",
            "/units/a/",
            "//units/a",
            "/units/a/b",
            "/units/a\\b",
            "/units/ümlaut",
            "/units/",
        ] {
            assert!(validate_request(&request("GET", path)).is_err(), "{path}");
        }
        assert!(validate_request(&request("GET", &format!("/units/{}", "a".repeat(257)))).is_err());
        assert!(validate_request(&request("DELETE", "/units/u")).is_err());
    }

    #[test]
    fn body_and_mode_are_independent_and_bounded() {
        let mut r = request("POST", "/plans");
        r.body = Some(json!({"mode":"retain", "source_unit_id":"u"}));
        assert!(validate_request(&r).is_ok());
        r.mode = "DEV".into();
        assert_eq!(validate_request(&r).unwrap_err().code, "dev_write_blocked");
        r = request("GET", "/units/u");
        r.mode = "DEV".into();
        assert!(validate_request(&r).is_ok());
        r.mode = "REAL".into();
        assert!(validate_request(&r).is_err());
        r = request("POST", "/plans");
        r.body = Some(json!([]));
        assert!(validate_request(&r).is_err());
        r.body = None;
        assert!(validate_request(&r).is_err());
        r.body = Some(json!({"large":"x".repeat(MAX_REQUEST_BYTES)}));
        assert_eq!(validate_request(&r).unwrap_err().status, 413);
        r = request("GET", "/units/u");
        r.body = Some(json!({}));
        assert!(validate_request(&r).is_err());
    }

    #[test]
    fn explicit_urls_preserve_prefix_and_reject_untrusted_native_hosts() {
        assert_eq!(
            endpoint(
                "https://intake.example.ts.net/prefix/",
                "/api/intake_placement_request",
                true
            )
            .unwrap()
            .path(),
            "/prefix/api/intake_placement_request"
        );
        assert!(endpoint(
            "http://100.91.190.107:8790",
            "/api/intake_placement_request",
            true
        )
        .is_ok());
        assert!(endpoint(
            "http://placement:8080/prefix",
            "/reference-import/placement/plans",
            false
        )
        .is_ok());
        for base in [
            "",
            "http://localhost:8790",
            "http://127.0.0.1",
            "https://example.com",
            "http://intake.example.ts.net",
            "https://user:pass@intake.example.ts.net",
            "https://intake.example.ts.net?x=y",
            "https://intake.example.ts.net/#x",
            "https://intake.example.ts.net/a/../b",
            "https://intake.example.ts.net/a%2fb",
        ] {
            assert!(
                endpoint(base, "/api/intake_placement_request", true).is_err(),
                "{base}"
            );
        }
    }

    #[test]
    fn dns_requires_all_addresses_to_be_tailnet() {
        assert!(approved_addresses(["100.91.190.107:443".parse().unwrap()]).is_ok());
        for ip in ["127.0.0.1:443", "192.168.1.1:443", "8.8.8.8:443"] {
            assert!(approved_addresses([
                "100.91.190.107:443".parse().unwrap(),
                ip.parse().unwrap()
            ])
            .is_err());
        }
        assert!(approved_addresses(Vec::<SocketAddr>::new()).is_err());
    }

    #[test]
    fn token_content_and_path_are_bounded() {
        assert!(token_bytes(format!("{}==\r\n", "a".repeat(32)).as_bytes()).is_some());
        for token in [
            "short".into(),
            "a".repeat(4099),
            format!("{}\r\nInjected", "a".repeat(32)),
            format!("{}=bad", "a".repeat(32)),
            " ".repeat(32),
        ] {
            assert!(token_bytes(token.as_bytes()).is_none());
        }
        assert!(service_token(Path::new("relative-token-file")).is_err());
        assert!(service_token(Path::new(".")).is_err());
    }

    #[test]
    fn mounted_regular_token_is_read_and_oversized_files_fail() {
        let dir =
            std::env::temp_dir().join(format!("placement-token-fixture-{}", std::process::id()));
        assert!(dir.is_absolute());
        #[cfg(windows)]
        assert!(
            dir.to_string_lossy().to_ascii_lowercase().starts_with("e:"),
            "Synthetic token fixtures require an E: TEMP path"
        );
        std::fs::create_dir_all(&dir).unwrap();
        let file = dir.join("synthetic-token.txt");
        let token = "synthetic_token_".repeat(3);
        std::fs::write(&file, format!("{token}\r\n")).unwrap();
        assert_eq!(service_token(&file).unwrap(), token);
        assert!(service_token(&dir).is_err());
        let oversized = dir.join("oversized-synthetic-token.txt");
        std::fs::write(&oversized, "a".repeat(4099)).unwrap();
        assert!(service_token(&oversized).is_err());
        // Retain these synthetic files on the E: task temp drive for inspection.
    }

    #[test]
    fn exact_success_and_upstream_blockers_are_preserved() {
        let payload =
            json!({"operation_id":"op-1", "state":"incomplete", "members":[{"state":"missing"}]});
        assert_eq!(
            checked_response(
                WireResponse {
                    status: 200,
                    bytes: serde_json::to_vec(&payload).unwrap()
                },
                None
            )
            .unwrap(),
            payload
        );
        let payload = json!({"error":"blocked", "blocker":{"code":"missing_member","action":"locate_member", "operation_id":"op-1"}});
        let failure = checked_response(
            WireResponse {
                status: 409,
                bytes: serde_json::to_vec(&payload).unwrap(),
            },
            None,
        )
        .unwrap_err();
        assert_eq!(failure.status, 409);
        assert_eq!(failure.detail.unwrap(), payload);
        for bytes in [
            b"[]".to_vec(),
            b"not json".to_vec(),
            vec![b'x'; MAX_RESPONSE_BYTES + 1],
        ] {
            assert!(checked_response(WireResponse { status: 200, bytes }, None).is_err());
        }
        assert!(checked_response(
            WireResponse {
                status: 302,
                bytes: b"{}".to_vec()
            },
            None
        )
        .is_err());
    }

    #[test]
    fn hosted_typed_errors_and_token_echoes_are_safe() {
        let payload = json!({"code":"backend_error", "message":"blocked", "status":409, "detail":{"blocker":{"action":"recover","echo":"secret-value"}}});
        let e = checked_response(
            WireResponse {
                status: 409,
                bytes: serde_json::to_vec(&payload).unwrap(),
            },
            Some("secret-value"),
        )
        .unwrap_err();
        assert_eq!(e.detail.unwrap()["blocker"]["echo"], "[redacted]");
    }

    #[test]
    fn non_json_rejections_preserve_status_without_exposing_raw_bytes() {
        let e = checked_response(
            WireResponse {
                status: 503,
                bytes: b"private upstream diagnostics".to_vec(),
            },
            None,
        )
        .unwrap_err();
        assert_eq!(e.status, 503);
        assert!(e.detail.is_none());
        assert!(!e.message.contains("private upstream"));
    }

    #[tokio::test]
    async fn invalid_and_dev_writes_never_prepare_or_send() {
        let _test_guard = RELAY_TEST_LOCK.lock().await;
        for mut r in [
            request("POST", "/operations/o/execute"),
            request("DELETE", "/units/u"),
        ] {
            r.mode = "DEV".into();
            let e = relay_with(
                r,
                |_| async { panic!("must not read config/credentials") },
                |_| async { panic!("must not send") },
            )
            .await
            .unwrap_err();
            assert!(matches!(e.status, 409 | 422));
        }
    }

    #[tokio::test]
    async fn two_active_slots_block_a_third_before_preparation() {
        let _test_guard = RELAY_TEST_LOCK.lock().await;
        let occupied = REQUEST_SLOTS.acquire_many(2).await.unwrap();
        let e = relay_with(
            request("GET", "/operations/o"),
            |_| async { panic!("busy request must not read credentials") },
            |_| async { panic!("busy request must not send") },
        )
        .await
        .unwrap_err();
        assert_eq!(e.status, 429);
        drop(occupied);
        assert_eq!(REQUEST_SLOTS.available_permits(), 2);
    }

    #[tokio::test]
    async fn execute_timeout_dispatches_once_without_retry() {
        let _test_guard = RELAY_TEST_LOCK.lock().await;
        let calls = AtomicUsize::new(0);
        let e = relay_with(
            request("POST", "/operations/o/execute"),
            |r| async { Ok(outbound(r)) },
            |_| async {
                calls.fetch_add(1, Ordering::SeqCst);
                Err(error("timeout", "recover same operation", 504))
            },
        )
        .await
        .unwrap_err();
        assert_eq!(e.status, 504);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }

    #[tokio::test]
    async fn recovery_dispatches_once_and_returns_same_record() {
        let _test_guard = RELAY_TEST_LOCK.lock().await;
        let calls = AtomicUsize::new(0);
        let record = json!({"operation_id":"o", "state":"incomplete"});
        let value = relay_with(
            request("POST", "/operations/o/recover"),
            |r| async { Ok(outbound(r)) },
            |_| async {
                calls.fetch_add(1, Ordering::SeqCst);
                Ok(WireResponse {
                    status: 200,
                    bytes: serde_json::to_vec(&record).unwrap(),
                })
            },
        )
        .await
        .unwrap();
        assert_eq!(value, record);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }
}
