fn main() {
    let attributes = tauri_build::Attributes::new().app_manifest(
        tauri_build::AppManifest::new().commands(&[
            "backend_request", "backend_save_export", "desktop_status",
        ]),
    );
    tauri_build::try_build(attributes).expect("Tauri build configuration must validate");
}
