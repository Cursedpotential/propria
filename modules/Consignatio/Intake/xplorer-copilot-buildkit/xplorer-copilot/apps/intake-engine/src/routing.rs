//! Byline: Claude Code · Opus 5 · 2026-09-17
//!
//! Engine-native commands and `catalog://` routing. A command whose path arguments are
//! `catalog://…` is answered here (listing/stat/writes from the catalog, reads by handing the
//! resolved B2 path to the donor handler); everything else goes to the donor handler untouched.

use crate::catalog::{self, is_catalog, CatalogEntry};
use crate::Engine;
use serde_json::{json, Map, Value};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;

pub type Outcome = Result<Value, (u16, String)>;

fn s(args: &Map<String, Value>, camel: &str, snake: &str) -> Option<String> {
    args.get(camel)
        .or_else(|| args.get(snake))
        .and_then(|v| v.as_str())
        .map(|v| v.to_string())
}

fn bad(msg: impl Into<String>) -> (u16, String) {
    (422, msg.into())
}

fn to_value<T: serde::Serialize>(v: T) -> Outcome {
    serde_json::to_value(v).map_err(|e| (500, e.to_string()))
}

async fn donor(engine: &Arc<Engine>, name: &str, args: Map<String, Value>) -> Outcome {
    let f = engine
        .commands
        .get(name)
        .copied()
        .ok_or_else(|| (501, format!("{name} has no donor handler")))?;
    f(tauri::CommandCtx { app: engine.app.clone(), args })
        .await
        .map_err(|e| (422, e))
}

fn catalog(engine: &Engine) -> Result<&catalog::Catalog, (u16, String)> {
    engine.catalog.as_deref().ok_or_else(|| {
        (
            503,
            format!(
                "catalog:// is unavailable: {}",
                engine.catalog_error.as_deref().unwrap_or("catalog not connected")
            ),
        )
    })
}

/// Engine-native commands (not in the donor).
pub async fn engine_command(engine: &Arc<Engine>, name: &str, args: &Map<String, Value>) -> Option<Outcome> {
    Some(match name {
        "intake_engine_info" => Ok(json!({
            "mount_root": engine.mount_root,
            "b2_root": engine.catalog.as_ref().map(|c| c.b2_root.clone()),
            "catalog": engine.catalog.is_some(),
            "catalog_error": engine.catalog_error,
            "commands": engine.commands.len(),
            // Content Search (filesystem_index_search) needs the Intake filesystem index service;
            // the UI reads this instead of firing searches that can only fail (2026-09-18).
            "filesystem_search": std::env::var("INTAKE_FILESYSTEM_API_URL").is_ok_and(|v| !v.trim().is_empty()),
            // Index-first Content Search over the chats index (PG FTS + Weaviate), 2026-09-18.
            "chat_index": true,
            // Name search over the whole catalog and all of B2 (owner 2026-09-22 18:54 EDT).
            "name_search": {
                "available": engine.catalog.is_some(),
                "scopes": crate::name_search::scopes(),
                "scan_cap": crate::name_search::SCAN_CAP,
            },
            "timeline": std::env::var("INTAKE_SURREAL_PASSWORD_FILE").is_ok(),
            "live_folder_search": {
                "max_files": crate::live_search::MAX_FILES,
                "max_bytes": crate::live_search::MAX_BYTES,
                "max_file_bytes": crate::live_search::MAX_FILE_BYTES,
                "progress_event": crate::live_search::PROGRESS_EVENT,
            },
        })),
        // The magnifying glass searches names everywhere, not just the open folder (2026-09-22).
        "intake_search_names" => crate::name_search::search_names(engine, args).await,
        "intake_placement_request" => placement_request(args).await,
        "intake_chat_index_info" => crate::chat_search::index_info(engine).await,
        "intake_chat_search" => crate::chat_search::search(engine, args).await,
        "intake_chat_event" => crate::chat_search::event(engine, args).await,
        "intake_timeline" => crate::timeline::timeline(engine, args).await,
        "intake_timeline_day_counts" => crate::timeline::day_counts(engine, args).await,
        "intake_live_folder_search" => crate::live_search::live_folder_search(engine, args).await,
        // Every caller of the donor's content grep gets the capped live scan (never the whole mount).
        "grep_search" => crate::live_search::grep_search(engine, args).await,
        "intake_file_metadata" => {
            let Some(path) = s(args, "path", "path") else {
                return Some(Err(bad("path is required")));
            };
            file_metadata(engine, &path).await
        }
        // Volumes a browser sees: the storage mount, the B2 bucket and catalog://, never the container root.
        "list_drives" => {
            let b2 = engine
                .catalog
                .as_ref()
                .map(|c| c.b2_root.clone())
                .unwrap_or_else(|| engine.mount_root.join("b2/salem-data"));
            Ok(json!([
                {"letter": "", "label": "B2 salem-data", "path": b2, "total_space": 0, "free_space": 0},
                {"letter": "", "label": "Storage (OpenList)", "path": engine.mount_root, "total_space": 0, "free_space": 0},
                {"letter": "", "label": "Catalog", "path": "catalog://", "total_space": 0, "free_space": 0},
            ]))
        }
        "intake_catalog_lookup" => {
            let Some(path) = s(args, "path", "path") else {
                return Some(Err(bad("path is required")));
            };
            catalog_lookup(engine, &path).await
        }
        // Smart Suggestions: the donor asks the model, and the model is only as good as
        // what it is told, so the engine adds what the catalog knows about this folder's
        // files before handing the call on (Claude Code · Opus 5 · 2026-09-22).
        "analyze_directory" => {
            let Some(path) = s(args, "path", "path") else {
                return Some(Err(bad("path is required")));
            };
            if is_catalog(&path) {
                // catalog:// keeps its existing answer; nothing here changes it.
                return None;
            }
            analyze_directory(engine, &path, args.clone()).await
        }
        _ => return None,
    })
}

/// Decode placement arguments as an exact shared DTO, never a filesystem path request.
/// Inputs: hosted command object. Output: validated route DTO or typed safe error.
/// Effects: none; choose before the shared placement service and its credential read.
fn placement_arguments(
    args: &Map<String, Value>,
) -> Result<xplorer::intake_placement::PlacementRequest, xplorer::intake_placement::PlacementError>
{
    let request = serde_json::from_value::<xplorer::intake_placement::PlacementRequest>(
        Value::Object(args.clone()),
    )
    .map_err(|_| xplorer::intake_placement::PlacementError {
        code: "invalid_request".into(),
        message: "Placement arguments must contain only method, path, body and mode".into(),
        status: 422,
        detail: None,
    })?;
    xplorer::intake_placement::validate_request(&request)?;
    Ok(request)
}

/// Invoke the shared hosted placement core and preserve its HTTP status and blocker JSON.
/// Input: exact client DTO. Output: backend record or serialized typed error.
/// Effects: one service relay; choose instead of catalog or donor filesystem handlers.
async fn placement_request(args: &Map<String, Value>) -> Outcome {
    let result = match placement_arguments(args) {
        Ok(request) => xplorer::intake_placement::hosted_placement_request(request).await,
        Err(error) => Err(error),
    };
    result.map_err(|error| {
        (
            error.status,
            serde_json::to_string(&error)
                .unwrap_or_else(|_| "Placement failure could not be encoded".into()),
        )
    })
}

#[cfg(test)]
mod placement_routing_tests {
    use super::*;

    #[test]
    fn placement_path_is_a_route_not_a_mount_path() {
        let args = json!({"method":"GET", "path":"/units/unit:1", "body":null, "mode":"LIVE"});
        assert_eq!(
            placement_arguments(args.as_object().unwrap()).unwrap().path,
            "/units/unit:1"
        );
    }

    #[test]
    fn placement_never_admits_filesystem_or_unknown_arguments() {
        for args in [
            json!({"method":"GET", "path":"/srv/openlist/file", "body":null, "mode":"LIVE"}),
            json!({"method":"GET", "path":"/units/u", "body":null, "mode":"LIVE", "token":"renderer-secret"}),
            json!({"method":"POST", "path":"/operations/o/execute", "body":{}, "mode":"DEV"}),
        ] {
            assert!(placement_arguments(args.as_object().unwrap()).is_err());
        }
    }
}

/// Files directly inside `dir`, as (name, real path), bounded by the same cap the
/// prompt's listing uses so the facts cover exactly the files the model will see.
async fn folder_files(dir: &Path) -> std::io::Result<Vec<(String, PathBuf)>> {
    let mut entries = tokio::fs::read_dir(dir).await?;
    let mut out = Vec::new();
    while let Some(entry) = entries.next_entry().await? {
        if out.len() >= xplorer::organizer_agent::MAX_LISTING_ENTRIES {
            break;
        }
        if entry.metadata().await.map(|m| m.is_file()).unwrap_or(false) {
            out.push((entry.file_name().to_string_lossy().to_string(), entry.path()));
        }
    }
    Ok(out)
}

// Byline: Codex · GPT-6 · 2026-09-23. A model prompt is about one selected
// folder. Count its direct children before the donor's synchronous listing so a
// huge FUSE directory cannot occupy the engine indefinitely.
const ANALYZE_MAX_ENTRIES: usize = 400;
const ANALYZE_LIST_TIMEOUT: Duration = Duration::from_secs(5);

async fn check_analysis_entries(dir: &Path, max_entries: usize) -> Result<(), String> {
    let mut entries = tokio::fs::read_dir(dir)
        .await
        .map_err(|e| format!("cannot list the selected folder: {e}"))?;
    for seen in 0..=max_entries {
        match entries.next_entry().await {
            Ok(None) => return Ok(()),
            Ok(Some(_)) if seen == max_entries => {
                return Err(format!(
                    "this folder has more than {max_entries} direct entries; select a smaller folder"
                ));
            }
            Ok(Some(_)) => {}
            Err(e) => return Err(format!("cannot list the selected folder: {e}")),
        }
    }
    Ok(())
}

async fn check_analysis_scope(engine: &Engine, path: &Path) -> Result<(), (u16, String)> {
    if path == engine.mount_root
        || engine.catalog.as_ref().is_some_and(|cat| path == cat.b2_root)
    {
        return Err(bad("select a folder below the storage or B2 root for Smart Suggestions"));
    }
    tokio::time::timeout(
        ANALYZE_LIST_TIMEOUT,
        check_analysis_entries(path, ANALYZE_MAX_ENTRIES),
    )
    .await
    .map_err(|_| (503, "the selected folder did not list within 5 seconds".into()))?
    .map_err(bad)
}

/// Add `catalogFacts` to the donor's `analyze_directory` call when the catalog has
/// anything to say about this folder. A catalog that is down, slow or silent is not
/// an error: the analyze goes ahead without those facts.
async fn analyze_directory(engine: &Arc<Engine>, path: &str, mut args: Map<String, Value>) -> Outcome {
    check_analysis_scope(engine, Path::new(path)).await?;
    if let Some(cat) = engine.catalog.as_deref() {
        match folder_files(Path::new(path)).await {
            Ok(files) if !files.is_empty() => match cat.folder_facts(&files).await {
                Ok(Value::Null) => tracing::debug!("no catalog facts for {path}"),
                Ok(facts) => {
                    args.insert("catalogFacts".into(), facts);
                }
                Err(e) => tracing::warn!("catalog facts for {path}: {e}"),
            },
            Ok(_) => {}
            Err(e) => tracing::warn!("listing {path} for catalog facts: {e}"),
        }
    }
    donor(engine, "analyze_directory", args).await
}

#[cfg(test)]
mod analysis_bounds_tests {
    use super::*;

    #[tokio::test]
    async fn direct_entry_limit_rejects_large_folder_without_descending() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("target")
            .join(format!("intake-analysis-{}-{nonce}", std::process::id()));
        let child = root.join("child");
        tokio::fs::create_dir_all(&child).await.unwrap();
        for name in ["one", "two", "three"] {
            tokio::fs::write(root.join(name), b"fixture").await.unwrap();
        }
        // A deep tree is out of scope: only the root's direct children count.
        assert!(check_analysis_entries(&child, 1).await.is_ok());
        assert!(check_analysis_entries(&root, 3).await.unwrap_err().contains("more than 3"));
        // The test fixture is deliberately retained for inspection under the
        // task's temporary directory; agent cleanup never permanently deletes.
    }
}

async fn real_path(engine: &Arc<Engine>, path: &str) -> Result<PathBuf, (u16, String)> {
    if is_catalog(path) {
        let cat = catalog(engine)?;
        cat.resolve_file(path).await.map(|(p, _)| p).map_err(bad)
    } else {
        Ok(PathBuf::from(path))
    }
}

async fn file_metadata(engine: &Arc<Engine>, path: &str) -> Outcome {
    if is_catalog(path) {
        let cat = catalog(engine)?;
        let entry = cat.stat(path).await.map_err(bad)?.ok_or_else(|| bad(format!("{path} does not exist")))?;
        if entry.is_dir {
            let (bytes, files, dirs) = cat.dir_totals(path).await.map_err(bad)?;
            return Ok(json!({ "catalog_entry": entry, "catalog_totals": {"bytes": bytes, "files": files, "dirs": dirs} }));
        }
    }
    let real = real_path(engine, path).await?;
    let hint = is_catalog(path).then(|| catalog::name_of(path.trim_end_matches('/')));
    let mut v = crate::media::file_metadata(&real, hint.as_deref()).await;
    if is_catalog(path) {
        let recorded = catalog(engine)?.stat(path).await.map_err(bad)?.and_then(|e| e.modified);
        if let Some(Value::Object(p)) = v.get_mut("properties") {
            catalog_dates(p, recorded);
        }
    }
    if let Value::Object(m) = &mut v {
        m.insert("resolved_path".into(), json!(real));
    }
    Ok(v)
}

/// A catalog file's dates are the ones the catalog recorded for that occurrence, not the vault
/// object's B2 upload time; unrecorded dates are null / "Unknown" (Claude Code · Opus 5 · 2026-09-18).
fn catalog_dates(p: &mut Map<String, Value>, modified: Option<u64>) {
    let formatted = modified
        .and_then(|ts| chrono::DateTime::from_timestamp(ts as i64, 0))
        .map(|t| t.format("%Y-%m-%d %H:%M UTC").to_string())
        .unwrap_or_else(|| "Unknown".into());
    p.insert("modified".into(), json!(modified));
    p.insert("modified_formatted".into(), json!(formatted));
    for k in ["created", "accessed"] {
        p.insert(k.into(), Value::Null);
        p.insert(format!("{k}_formatted"), json!("Unknown"));
    }
}

async fn catalog_lookup(engine: &Arc<Engine>, path: &str) -> Outcome {
    let cat = catalog(engine)?;
    let real = real_path(engine, path).await?;
    if !real.starts_with(&cat.b2_root) {
        return Ok(json!({
            "b2_key": null,
            "occurrences": [],
            "count": 0,
            "note": format!("only files under {} are in the catalog", cat.b2_root.display()),
        }));
    }
    cat.lookup_b2_path(&real).await.map_err(bad)
}

/// True when any path-like argument is a catalog:// path.
pub fn touches_catalog(args: &Map<String, Value>) -> bool {
    args.values().any(|v| match v {
        Value::String(s) => is_catalog(s),
        Value::Array(a) => a.iter().any(|x| x.as_str().is_some_and(is_catalog)),
        _ => false,
    })
}

fn file_props(entry: &CatalogEntry) -> Value {
    json!({
        "name": entry.name, "path": entry.path, "size": entry.size, "is_dir": entry.is_dir,
        // Only the modification time is recorded; created/accessed are unknown, not copies of it.
        "created": null, "modified": entry.modified, "accessed": null,
        "readonly": false, "hidden": entry.name.starts_with('.'),
        "file_type": entry.file_type, "mime_type": entry.mime_type,
    })
}

async fn stat_required(cat: &catalog::Catalog, path: &str) -> Result<CatalogEntry, (u16, String)> {
    cat.stat(path)
        .await
        .map_err(bad)?
        .ok_or_else(|| (404, format!("{path} does not exist")))
}

/// Replace the path argument with the resolved B2 path and call the donor handler.
async fn donor_on_resolved(engine: &Arc<Engine>, name: &str, mut args: Map<String, Value>, keys: &[&str]) -> Outcome {
    for k in keys {
        if let Some(Value::String(p)) = args.get(*k).cloned() {
            if is_catalog(&p) {
                let real = real_path(engine, &p).await?;
                args.insert((*k).to_string(), json!(real));
            }
        }
    }
    donor(engine, name, args).await
}

async fn transfer(engine: &Arc<Engine>, source: &str, dest: &str, is_move: bool) -> Outcome {
    let cat = catalog(engine)?;
    match (is_catalog(source), is_catalog(dest)) {
        (true, true) if is_move => cat.move_within(source, dest).await.map(|_| Value::Null).map_err(bad),
        (true, true) => Err(bad(
            "catalog:// records where files were found; copying inside it would invent a new occurrence. Copy to a B2 folder instead.",
        )),
        (true, false) if is_move => cat.relocate_out(source, Path::new(dest)).await.map(|_| Value::Null).map_err(bad),
        (true, false) => cat.copy_out(source, Path::new(dest)).await.map(|_| Value::Null).map_err(bad),
        (false, true) => cat.import_in(Path::new(source), dest, is_move).await.map(|_| Value::Null).map_err(bad),
        (false, false) => unreachable!(),
    }
}

/// Handle a donor command whose arguments include a catalog:// path.
pub async fn catalog_command(engine: &Arc<Engine>, name: &str, args: Map<String, Value>) -> Outcome {
    let cat = catalog(engine)?;
    let path = s(&args, "path", "path")
        .or_else(|| s(&args, "dirPath", "dir_path"))
        .or_else(|| s(&args, "filePath", "file_path"))
        .or_else(|| s(&args, "folderPath", "folder_path"))
        .or_else(|| s(&args, "archivePath", "archive_path"))
        .unwrap_or_default();
    match name {
        "read_directory" | "get_files_in_directory" => to_value(cat.list(&path).await.map_err(bad)?),
        "file_exist" => to_value(cat.stat(&path).await.map_err(bad)?.is_some()),
        "is_dir" => to_value(stat_required(cat, &path).await?.is_dir),
        "get_file_properties" | "get_file_meta_data" => {
            let entry = stat_required(cat, &path).await?;
            Ok(file_props(&entry))
        }
        "get_detailed_file_properties" => {
            let entry = stat_required(cat, &path).await?;
            if entry.is_dir {
                let (bytes, _, _) = cat.dir_totals(&path).await.map_err(bad)?;
                return Ok(json!({
                    "path": entry.path, "name": entry.name, "file_type": "Folder", "size": bytes,
                    "size_formatted": format!("{bytes} bytes"), "created": null, "modified": null, "accessed": null,
                    "created_formatted": "Unknown", "modified_formatted": "Unknown", "accessed_formatted": "Unknown",
                    "permissions": {"readable": true, "writable": true, "executable": false, "mode": null},
                    "is_directory": true, "is_hidden": false, "is_readonly": false, "extension": null, "mime_type": null,
                    "attributes": {"archive": false, "compressed": false, "encrypted": false, "hidden": false, "system": false, "temporary": false}
                }));
            }
            let mut v = donor_on_resolved(engine, name, args, &["filePath", "file_path"]).await?;
            if let Value::Object(m) = &mut v {
                m.insert("path".into(), json!(entry.path));
                m.insert("name".into(), json!(entry.name));
                catalog_dates(m, entry.modified);
            }
            Ok(v)
        }
        "read_text_file" | "read_binary_file" | "extract_document_text" | "compute_file_hash" | "get_image_info"
        | "is_archive" | "get_archive_info" | "list_sqlite_tables" | "get_sqlite_table_columns"
        | "query_sqlite_table" => {
            donor_on_resolved(engine, name, args, &["path", "filePath", "file_path", "archivePath", "archive_path", "dbPath", "db_path"]).await
        }
        "calculate_folder_size" | "get_dir_size" | "get_directory_size" | "get_directory_item_count" => {
            let (bytes, files, dirs) = cat.dir_totals(&path).await.map_err(bad)?;
            match name {
                "calculate_folder_size" => Ok(json!({"total_size": bytes, "file_count": files, "dir_count": dirs, "is_cached": true, "cache_timestamp": 0})),
                "get_dir_size" => Ok(json!({"total_size": bytes, "file_count": files, "dir_count": dirs})),
                "get_directory_size" => Ok(json!(bytes)),
                _ => Ok(json!(files + dirs)),
            }
        }
        "rename" => {
            let old = s(&args, "oldPath", "old_path").ok_or_else(|| bad("oldPath is required"))?;
            let new = s(&args, "newPath", "new_path").ok_or_else(|| bad("newPath is required"))?;
            transfer(engine, &old, &new, true).await
        }
        "move_file" | "move_with_progress" | "copy" | "copy_with_progress" | "accelerated_copy_file"
        | "accelerated_copy_directory" => {
            let src = s(&args, "source", "source").ok_or_else(|| bad("source is required"))?;
            let dst = s(&args, "destination", "destination").ok_or_else(|| bad("destination is required"))?;
            let is_move = name.starts_with("move");
            transfer(engine, &src, &dst, is_move).await?;
            if name.ends_with("_progress") || name.starts_with("accelerated") {
                Ok(json!(format!("catalog-{}", chrono::Utc::now().timestamp_millis())))
            } else {
                Ok(Value::Null)
            }
        }
        "remove_file" | "remove_dir" | "move_to_trash" | "secure_delete" => {
            cat.delete(&path).await.map_err(bad)?;
            Ok(Value::Null)
        }
        "create_dir_recursive" => {
            cat.mkdir(&path).await.map_err(bad)?;
            Ok(Value::Null)
        }
        "get_rename_destination" => {
            let dir = s(&args, "destinationDir", "destination_dir").ok_or_else(|| bad("destinationDir is required"))?;
            let file = s(&args, "fileName", "file_name").ok_or_else(|| bad("fileName is required"))?;
            to_value(cat.unique_name(&dir, &file).await.map_err(bad)?)
        }
        "check_conflicts" => {
            let dir = s(&args, "destinationDir", "destination_dir").ok_or_else(|| bad("destinationDir is required"))?;
            let sources: Vec<String> = args
                .get("sources")
                .and_then(|v| serde_json::from_value(v.clone()).ok())
                .unwrap_or_default();
            let mut conflicts = Vec::new();
            let existing: Vec<CatalogEntry> = if is_catalog(&dir) {
                cat.list(&dir).await.map_err(bad)?
            } else {
                Vec::new()
            };
            for src in sources {
                let src_name = catalog::name_of(src.trim_end_matches('/'));
                let src_entry = if is_catalog(&src) { cat.stat(&src).await.map_err(bad)? } else { None };
                let dest_entry: Option<Value> = if is_catalog(&dir) {
                    existing.iter().find(|e| e.name == src_name).map(|e| json!({"path": e.path, "name": e.name, "is_dir": e.is_dir, "size": e.size, "modified": e.modified}))
                } else {
                    let target = Path::new(&dir).join(&src_name);
                    tokio::fs::metadata(&target).await.ok().map(|m| json!({
                        "path": target, "name": src_name, "is_dir": m.is_dir(), "size": m.len(),
                        "modified": m.modified().ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map(|d| d.as_secs()).unwrap_or(0),
                    }))
                };
                if let Some(dest) = dest_entry {
                    let source = match src_entry {
                        Some(e) => json!({"path": e.path, "name": e.name, "is_dir": e.is_dir, "size": e.size, "modified": e.modified}),
                        None => json!({"path": src, "name": src_name, "is_dir": false, "size": 0, "modified": 0}),
                    };
                    conflicts.push(json!({"source": source, "destination": dest}));
                }
            }
            Ok(Value::Array(conflicts))
        }
        // Git and folder-size caches have nothing to report for catalog entries (not a git work tree,
        // sizes come from the listing itself); tags are keyed by real paths.
        "get_cached_folder_sizes" | "get_file_tags_batch" => Ok(json!({})),
        "find_git_repository" | "get_ai_index_entry" | "trigger_ai_indexing" => Ok(Value::Null),
        "get_git_status" => Ok(json!([])),
        // Harmless UI side effects on a virtual tree.
        "add_to_recent_folders" | "watch_directory" | "unwatch_directory" | "start_watching" | "stop_watching"
        | "set_search_context" | "add_whitelisted_path" | "index_directory" | "add_recent_file" => donor_passthrough_or_null(engine, name, args).await,
        _ => Err((
            501,
            format!(
                "{name} is not available on catalog:// paths (catalog:// supports list, open/preview, metadata, copy/move/rename/delete and new folder)"
            ),
        )),
    }
}

async fn donor_passthrough_or_null(engine: &Arc<Engine>, name: &str, args: Map<String, Value>) -> Outcome {
    if name == "add_to_recent_folders" {
        return donor(engine, name, args).await;
    }
    Ok(Value::Null)
}

/// Argument keys that carry filesystem paths from the browser.
fn is_path_key(k: &str) -> bool {
    let k = k.to_ascii_lowercase();
    ["path", "source", "destination", "dir", "folder", "target", "cwd", "root", "file"]
        .iter()
        .any(|w| k.contains(w))
}

/// Confine every absolute path a browser sends to the storage mount (or catalog://). The engine's
/// own state volume and the container filesystem are not browsable (owner decision 3/6, 2026-09-17).
pub fn confine_args(engine: &Engine, args: &Map<String, Value>) -> Result<(), String> {
    fn check(engine: &Engine, key: &str, v: &str) -> Result<(), String> {
        if !v.starts_with('/') {
            // Bare names ("report.pdf") and catalog:// are fine; a relative or foreign path would
            // resolve against the engine's working directory, outside the storage root.
            if v.contains('/') && !crate::catalog::is_catalog(v) {
                return Err(format!("{key}: {v} must be an absolute path under the storage root or a catalog:// path"));
            }
            return Ok(());
        }
        let p = Path::new(v);
        if p.components().any(|c| matches!(c, std::path::Component::ParentDir)) {
            return Err(format!("{key}: '..' is not allowed in paths"));
        }
        if p.starts_with(&engine.mount_root) {
            Ok(())
        } else {
            Err(format!(
                "{key}: {v} is outside the storage root {} (the hosted engine only works on B2 storage and catalog://)",
                engine.mount_root.display()
            ))
        }
    }
    for (k, v) in args {
        if !is_path_key(k) {
            continue;
        }
        match v {
            Value::String(s) => check(engine, k, s)?,
            Value::Array(a) => {
                for x in a {
                    if let Some(s) = x.as_str() {
                        check(engine, k, s)?;
                    }
                }
            }
            _ => {}
        }
    }
    Ok(())
}
