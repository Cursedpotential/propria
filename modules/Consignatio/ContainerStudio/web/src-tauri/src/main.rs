#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
//! Container Studio desktop shell: the UI plus a bounded bridge to the Platform API at /api/studio.
//! Byline: Claude Code · Opus 5.5 · 2026-11-10 (sidecar removed; one Container Studio, served by the Platform API).
mod bridge;
use base64::{engine::general_purpose::STANDARD, Engine};
use bridge::{ApiRequest, ApiResponse, DesktopBridge};
use serde_json::{json, Value};
use std::{fs::OpenOptions, io::Write, path::PathBuf};
use tauri::{Manager, State};
use tauri_plugin_dialog::DialogExt;

/// Forward one allowlisted Unit API call to the Platform API.
#[tauri::command]
async fn backend_request(request: ApiRequest, state: State<'_, DesktopBridge>) -> Result<ApiResponse, String> {
    state.request(request).await
}

/// Report where the desktop sends its calls; the database belongs to the Platform API.
#[tauri::command]
fn desktop_status(state: State<'_, DesktopBridge>) -> Value {
    json!({"status": "ready", "transport": "platform_api", "base": state.base(), "database_owner": "platform_api"})
}

/// Fetch an export from the Platform API and save it to a new local file chosen by the user (never overwrites).
#[tauri::command]
async fn backend_save_export(app: tauri::AppHandle, state: State<'_, DesktopBridge>, path: String, filename: String) -> Result<Value, String> {
    if !bridge::export_path_allowed(&path) { return Err("Only manifest and unit exports can be saved".into()); }
    if filename.is_empty() || filename.len() > 180 || filename.chars().any(|c| matches!(c, '/' | '\\' | ':')) || filename == "." || filename == ".." {
        return Err("Invalid export filename".into());
    }
    let response = state.request(ApiRequest { method: "GET".into(), path, body: None }).await?;
    if response.status != 200 { return Err(format!("Export rejected by the Platform API (HTTP {})", response.status)); }
    let bytes = STANDARD.decode(&response.body_b64).map_err(|_| "Invalid export encoding")?;
    tauri::async_runtime::spawn_blocking(move || {
        let selected = app.dialog().file().set_file_name(&filename).set_title("Save generated export").blocking_save_file();
        let Some(selected) = selected else { return Ok(json!({"saved": false})); };
        let output = selected.into_path().map_err(|_| "Only local export destinations are supported")?;
        let parent = output.parent().ok_or("Invalid export destination")?.canonicalize().map_err(|_| "Destination directory is unavailable")?;
        let name = output.file_name().ok_or("Invalid filename")?;
        let target: PathBuf = parent.join(name);
        // Do not overwrite even when a dialog permits choosing an existing name.
        let mut file = OpenOptions::new().write(true).create_new(true).open(&target)
            .map_err(|_| "Choose a new filename; existing files are never overwritten")?;
        if file.write_all(&bytes).and_then(|_| file.sync_all()).is_err() {
            return Err("Export write failed; a partial file may remain".into());
        }
        Ok(json!({"saved": true, "bytes": bytes.len()}))
    }).await.map_err(|_| "Save dialog task failed")?
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.set_focus();
            }
        }))
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![backend_request, backend_save_export, desktop_status])
        .setup(|app| {
            let bridge = DesktopBridge::new(std::env::var("CONTAINER_STUDIO_API_BASE").ok())
                .map_err(std::io::Error::other)?;
            app.manage(bridge);
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Container Studio desktop could not start");
}
