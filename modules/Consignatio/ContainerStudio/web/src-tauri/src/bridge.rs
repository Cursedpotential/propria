//! One supervised Python backend; no database handle or credentials in the renderer.
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{path::PathBuf, sync::{Arc, Mutex, atomic::{AtomicBool, Ordering}}, time::Duration};
use tauri::{AppHandle, Manager};
use tauri_plugin_shell::{ShellExt, process::{CommandChild, CommandEvent}};
use tokio::sync::{mpsc, oneshot, watch};

const PROTOCOL: &str = "container-studio.desktop/v1";
const MAX_REQUEST: usize = 1024 * 1024;
const MAX_FRAME: usize = 34 * 1024 * 1024;
const STARTUP_TIMEOUT: Duration = Duration::from_secs(120);
const REQUEST_TIMEOUT: Duration = Duration::from_secs(600);
const SHUTDOWN_TIMEOUT: Duration = Duration::from_secs(30);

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

struct Work {
    request: ApiRequest,
    reply: oneshot::Sender<Result<ApiResponse, String>>,
}

#[derive(Clone)]
pub struct DesktopBridge {
    tx: mpsc::Sender<Work>,
    stop: watch::Sender<bool>,
    finished: watch::Receiver<bool>,
    closing: Arc<AtomicBool>,
    status: Arc<Mutex<String>>,
    pub protected_paths: Arc<Mutex<Vec<PathBuf>>>,
}

fn id_valid(value: &str) -> bool {
    !value.is_empty() && value.len() <= 128 && value.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
}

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

pub fn export_path_allowed(path: &str) -> bool {
    allowed_path("GET", path) && (path.ends_with("/manifest.yaml") || path.ends_with("/sidecars.zip")
        || path.ends_with("/bundle?kept_only=true"))
}

fn set_status(status: &Mutex<String>, message: &str) {
    if let Ok(mut current) = status.lock() { *current = message.into(); }
}

async fn read_frame(events: &mut tauri::async_runtime::Receiver<CommandEvent>) -> Result<Value, String> {
    loop {
        match events.recv().await {
            Some(CommandEvent::Stdout(bytes)) => {
                if bytes.is_empty() { continue; }
                if bytes.len() > MAX_FRAME { return Err("Backend response exceeds desktop frame limit".into()); }
                return serde_json::from_slice(&bytes).map_err(|_| "Invalid backend protocol frame".into());
            }
            // Never forward arbitrary source text, tokens or SDK logs to a UI event.
            Some(CommandEvent::Stderr(_)) => continue,
            Some(CommandEvent::Terminated(_)) | None => return Err("Backend process exited; no request was replayed".into()),
            Some(CommandEvent::Error(_)) => return Err("Backend process transport failed".into()),
            _ => continue,
        }
    }
}

impl DesktopBridge {
    pub fn start(app: &AppHandle) -> Result<Self, String> {
        let directory = app.path().app_data_dir().map_err(|_| "Cannot determine application data directory")?;
        let directory = directory.to_str().ok_or("Application data path is not valid Unicode")?;
        // The sidecar is a bundled executable, not a shell command or system Python.
        let (events, child) = app.shell().sidecar("container-studio-core")
            .map_err(|_| "Bundled backend not found. Build the sidecar before running Tauri.")?
            .args(["--stdio", "--state-dir", directory])
            .set_process_group(true).kill_on_drop(true)
            .spawn().map_err(|_| "Unable to start the bundled backend")?;
        let (tx, jobs) = mpsc::channel(32);
        let (stop, stop_rx) = watch::channel(false);
        let (finished_tx, finished) = watch::channel(false);
        let status = Arc::new(Mutex::new("starting".into()));
        let protected_paths = Arc::new(Mutex::new(Vec::new()));
        let manager = Self { tx, stop, finished, closing: Arc::new(AtomicBool::new(false)),
            status: status.clone(), protected_paths: protected_paths.clone() };
        tauri::async_runtime::spawn(worker(events, child, jobs, stop_rx, finished_tx, status, protected_paths));
        Ok(manager)
    }

    pub fn status(&self) -> String {
        self.status.lock().map(|s| s.clone()).unwrap_or_else(|_| "unavailable".into())
    }

    pub fn finished(&self) -> bool { *self.finished.borrow() }

    pub fn begin_shutdown(&self) -> bool {
        if self.closing.swap(true, Ordering::SeqCst) { return false; }
        let _ = self.stop.send(true);
        true
    }

    pub async fn wait_finished(&self) {
        let mut done = self.finished.clone();
        while !*done.borrow() {
            if done.changed().await.is_err() { break; }
        }
    }

    pub async fn request(&self, request: ApiRequest) -> Result<ApiResponse, String> {
        if self.closing.load(Ordering::SeqCst) { return Err("Workspace is closing".into()); }
        if !allowed_path(&request.method, &request.path) { return Err("Endpoint not allowed".into()); }
        if request.body.as_ref().is_some_and(|body| !body.is_null() && (!body.is_object() || request.method != "POST")) {
            return Err("Only POST requests can carry a JSON object body".into());
        }
        if serde_json::to_vec(&request).map_err(|_| "Cannot encode request")?.len() > MAX_REQUEST - 128 {
            return Err("Desktop request too large".into());
        }
        let (reply, result) = oneshot::channel();
        self.tx.try_send(Work { request, reply }).map_err(|_| "Backend queue full or backend stopped; request not submitted")?;
        result.await.map_err(|_| "Backend unavailable; inspect before retrying a write")?
    }
}

async fn worker(
    mut events: tauri::async_runtime::Receiver<CommandEvent>, mut child: CommandChild,
    mut jobs: mpsc::Receiver<Work>, mut stop: watch::Receiver<bool>, done: watch::Sender<bool>,
    status: Arc<Mutex<String>>, protected: Arc<Mutex<Vec<PathBuf>>>,
) {
    let startup = tokio::time::timeout(STARTUP_TIMEOUT, read_frame(&mut events)).await;
    let ready = match startup {
        Ok(Ok(ref frame)) if frame["kind"] == "ready" && frame["protocol"] == PROTOCOL => true,
        _ => false,
    };
    if !ready {
        set_status(&status, "startup_failed");
        let _ = child.kill();
        let _ = done.send(true);
        return;
    }
    if let Ok(Ok(frame)) = startup {
        if let Some(paths) = frame["protected_paths"].as_array() {
            if let Ok(mut current) = protected.lock() {
                *current = paths.iter().filter_map(Value::as_str).map(PathBuf::from).collect();
            }
        }
        set_status(&status, if frame["database_ready"] == true { "ready" } else { "database_unavailable" });
    }
    let mut sequence: u64 = 0;
    let mut failed = false;
    loop {
        if *stop.borrow() { break; }
        tokio::select! {
            biased;
            _ = stop.changed() => break,
            event = events.recv() => {
                match event {
                    Some(CommandEvent::Stderr(_)) => {},
                    _ => { failed = true; break; }
                }
            }
            work = jobs.recv() => {
                let Some(work) = work else { break; };
                sequence += 1;
                let id = sequence.to_string();
                let mut request = json!({"id": id, "method": work.request.method,
                    "path": work.request.path, "body": work.request.body}).to_string().into_bytes();
                request.push(b'\n');
                if child.write(&request).is_err() {
                    let _ = work.reply.send(Err("Backend write failed; outcome may be unknown".into()));
                    failed = true; break;
                }
                let result = tokio::select! {
                    response = tokio::time::timeout(REQUEST_TIMEOUT, read_frame(&mut events)) => response,
                    _ = stop.changed() => {
                        let _ = work.reply.send(Err("Application is closing; the submitted request may finish before shutdown".into()));
                        break;
                    }
                };
                let response = match result {
                    Ok(Ok(frame)) if frame["kind"] == "response" && frame["id"] == id =>
                        serde_json::from_value::<ApiResponse>(frame).map_err(|_| "Invalid response envelope".into()),
                    Ok(Err(error)) => Err(error),
                    _ => Err("Backend timed out or returned a mismatched response. Outcome unknown; not replayed.".into()),
                };
                failed = response.is_err();
                let _ = work.reply.send(response);
                if failed { break; }
            }
        }
    }
    set_status(&status, if failed { "failed" } else { "closing" });
    jobs.close();
    while let Ok(work) = jobs.try_recv() {
        let _ = work.reply.send(Err("Workspace is closing; queued request was not submitted".into()));
    }
    // Drain the in-flight operation before asking the Python owner to close.
    // A timeout is NOT retried. Forced shutdown is deliberately observable.
    let _ = child.write(b"{\"kind\":\"shutdown\"}\n");
    let graceful = tokio::time::timeout(SHUTDOWN_TIMEOUT, async {
        let mut stopped = false;
        loop {
            match events.recv().await {
                Some(CommandEvent::Stdout(bytes)) => {
                    if let Ok(frame) = serde_json::from_slice::<Value>(&bytes) {
                        if frame["kind"] == "stopped" { stopped = true; }
                    }
                },
                Some(CommandEvent::Terminated(_)) | None => return stopped,
                Some(CommandEvent::Error(_)) => return false,
                _ => {},
            }
        }
    }).await.unwrap_or(false);
    let _ = child.kill(); // includes PyInstaller child process group if still alive
    set_status(&status, if !graceful { "unclean_stop" } else if failed { "failed_closed" } else { "closed" });
    let _ = done.send(true);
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
}
