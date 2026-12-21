#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    // No custom commands are registered. The desktop shell deliberately exposes
    // no generic IPC surface until a narrow, approved Python bridge exists.
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("error while running the Fayd Al-Ruh desktop shell");
}
