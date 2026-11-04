#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
mod bridge;
use base64::{engine::general_purpose::STANDARD, Engine};
use bridge::{ApiRequest, ApiResponse, DesktopBridge};
use serde_json::{json, Value};
use std::{fs::OpenOptions, io::Write, path::PathBuf};
use tauri::{Manager, State};
use tauri_plugin_dialog::DialogExt;

#[tauri::command]
async fn backend_request(request: ApiRequest, state: State<'_, DesktopBridge>) -> Result<ApiResponse, String> {
    state.request(request).await
}

#[tauri::command]
fn desktop_status(state: State<'_, DesktopBridge>) -> Value {
    json!({"status": state.status(), "transport": "private_stdio", "database_owner": "python_backend"})
}

#[tauri::command]
async fn backend_save_export(app: tauri::AppHandle, state: State<'_, DesktopBridge>, path: String, filename: String) -> Result<Value, String> {
    if !bridge::export_path_allowed(&path) { return Err("Only manifest and unit exports can be saved".into()); }
    if filename.is_empty() || filename.len() > 180 || filename.chars().any(|c| matches!(c, '/' | '\\' | ':')) || filename == "." || filename == ".." {
        return Err("Invalid export filename".into());
    }
    let response = state.request(ApiRequest { method: "GET".into(), path, body: None }).await?;
    if response.status != 200 { return Err(format!("Export rejected by backend (HTTP {})", response.status)); }
    let bytes = STANDARD.decode(&response.body_b64).map_err(|_| "Invalid export encoding")?;
    let protected = state.protected_paths.lock().map_err(|_| "Cannot check protected source paths")?.clone();
    if protected.is_empty() { return Err("Protected-path handshake is missing; save refused".into()); }
    tauri::async_runtime::spawn_blocking(move || {
        let selected = app.dialog().file().set_file_name(&filename).set_title("Save generated export (outside originals)").blocking_save_file();
        let Some(selected) = selected else { return Ok(json!({"saved": false})); };
        let output = selected.into_path().map_err(|_| "Only local export destinations are supported")?;
        let parent = output.parent().ok_or("Invalid export destination")?.canonicalize().map_err(|_| "Destination directory is unavailable")?;
        let name = output.file_name().ok_or("Invalid filename")?;
        let target: PathBuf = parent.join(name);
        for source in protected {
            let source = source.canonicalize().unwrap_or(source);
            if target.starts_with(&source) { return Err("Cannot save generated files inside scanned originals or the workspace database".into()); }
        }
        // Do not overwrite even when a dialog permits choosing an existing name.
        let mut file = OpenOptions::new().write(true).create_new(true).open(&target)
            .map_err(|_| "Choose a new filename; existing files are never overwritten")?;
        if file.write_all(&bytes).and_then(|_| file.sync_all()).is_err() {
            return Err("Export write failed; a partial derivative may remain".into());
        }
        Ok(json!({"saved": true, "bytes": bytes.len()}))
    }).await.map_err(|_| "Save dialog task failed")?
}

fn main() {
    let app = tauri::Builder::default()
        // Register before the backend starts so second launches cannot own a DB.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.set_focus();
            }
        }))
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![backend_request, backend_save_export, desktop_status])
        .setup(|app| {
            let backend = DesktopBridge::start(app.handle()).map_err(std::io::Error::other)?;
            app.manage(backend);
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("Container Studio desktop could not start");
    app.run(|handle, event| {
        if let tauri::RunEvent::ExitRequested { api, .. } = event {
            let backend = handle.state::<DesktopBridge>();
            if backend.finished() { return; }
            api.prevent_exit();
            if backend.begin_shutdown() {
                let backend = backend.inner().clone();
                let handle = handle.clone();
                tauri::async_runtime::spawn(async move {
                    backend.wait_finished().await;
                    handle.exit(0);
                });
            }
        }
    });
}
