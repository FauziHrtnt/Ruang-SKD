mod db;
mod models;
mod routes;
mod scoring;

use std::net::SocketAddr;
use std::path::PathBuf;
use std::sync::Arc;

use axum::{http::HeaderValue, Router};
use tower_http::services::{ServeDir, ServeFile};
use tower_http::set_header::SetResponseHeaderLayer;

use crate::db::Database;
use crate::routes::{api_router, AppState};

const DEFAULT_PORT: u16 = 3000;

pub fn build_app(database: Database) -> Router {
    let base_dir = resolve_base_dir();
    build_app_with_static(database, base_dir.join("static"))
}

fn build_app_with_static(database: Database, static_dir: PathBuf) -> Router {
    let state = Arc::new(AppState {
        db: Arc::new(database),
    });

    let spa_fallback = ServeDir::new(&static_dir)
        .not_found_service(ServeFile::new(static_dir.join("index.html")));

    Router::new()
        .nest("/api", api_router(state))
        .fallback_service(spa_fallback)
        .layer(SetResponseHeaderLayer::overriding(
            axum::http::header::X_CONTENT_TYPE_OPTIONS,
            HeaderValue::from_static("nosniff"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            axum::http::header::X_FRAME_OPTIONS,
            HeaderValue::from_static("DENY"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            axum::http::header::REFERRER_POLICY,
            HeaderValue::from_static("strict-origin-when-cross-origin"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            axum::http::header::CACHE_CONTROL,
            HeaderValue::from_static("no-store, must-revalidate"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            axum::http::header::CONTENT_SECURITY_POLICY,
            HeaderValue::from_static(
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none';",
            ),
        ))
}

#[tokio::main]
async fn main() {
    let base_dir = resolve_base_dir();
    let db_path = base_dir.join("data").join("cpns.db");
    if !db_path.exists() {
        panic!("Database {:?} belum tersedia. Pastikan folder 'data' berada di samping aplikasi.", db_path);
    }

    let database = Database::open(&db_path)
        .unwrap_or_else(|err| panic!("Gagal membuka database {:?}: {err}", db_path));

    let app = build_app_with_static(database, base_dir.join("static"));

    let port = std::env::var("PORT")
        .ok()
        .and_then(|v| v.parse::<u16>().ok())
        .unwrap_or(DEFAULT_PORT);

    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .unwrap_or_else(|err| panic!("Gagal membuka port {port} (kemungkinan Ruang-SKD sudah berjalan di jendela lain): {err}"));

    println!("============================================================");
    println!("  RUANG-SKD — Latihan & Simulasi CAT CPNS");
    println!("  Belajar CPNS server berjalan di http://{addr}");
    println!("  Buka alamat di atas pada browser Anda.");
    println!("  Biarkan jendela ini tetap terbuka selama belajar.");
    println!("  Tekan Ctrl+C atau tutup jendela ini untuk berhenti.");
    println!("============================================================");
    axum::serve(listener, app).await.expect("Server berhenti tak terduga");
}

fn resolve_base_dir() -> PathBuf {
    let cwd = PathBuf::from(".");
    if cwd.join("data").join("cpns.db").exists() && cwd.join("static").exists() {
        return cwd;
    }
    if let Ok(exe_path) = std::env::current_exe() {
        if let Some(exe_dir) = exe_path.parent() {
            if exe_dir.join("data").join("cpns.db").exists() && exe_dir.join("static").exists() {
                return exe_dir.to_path_buf();
            }
        }
    }
    cwd
}

#[cfg(test)]
mod tests {
    use super::*;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};

    async fn http_request(
        addr: SocketAddr,
        method: &str,
        path: &str,
        body: Option<&str>,
    ) -> (String, String) {
        let mut stream = tokio::net::TcpStream::connect(addr)
            .await
            .expect("connect failed");

        let req = match body {
            Some(json) => format!(
                "{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{json}",
                json.len()
            ),
            None => format!(
                "{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
            ),
        };

        stream.write_all(req.as_bytes()).await.expect("write failed");
        let mut buf = Vec::new();
        stream.read_to_end(&mut buf).await.expect("read failed");
        let raw = String::from_utf8_lossy(&buf).into_owned();
        let (headers, resp_body) = raw.split_once("\r\n\r\n").unwrap_or((&raw, ""));
        (headers.to_string(), resp_body.to_string())
    }

    #[tokio::test]
    async fn end_to_end_http_and_static_serving_flow() {
        let temp_db = std::env::temp_dir().join(format!(
            "belajar_cpns_e2e_{}.db",
            std::process::id()
        ));
        std::fs::copy("data/cpns.db", &temp_db).expect("copy cpns.db failed");

        let database = Database::open(&temp_db).expect("open temp db failed");
        let app = build_app(database);
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind failed");
        let addr = listener.local_addr().expect("local_addr failed");

        let server_handle = tokio::spawn(async move {
            let _ = axum::serve(listener, app).await;
        });

        let (hdr, index_html) = http_request(addr, "GET", "/", None).await;
        assert!(hdr.starts_with("HTTP/1.1 200 OK"), "{hdr}");
        assert!(hdr.to_lowercase().contains("x-frame-options: DENY".to_lowercase().as_str()));
        assert!(hdr.to_lowercase().contains("content-security-policy:"));
        assert!(index_html.contains(r#"<script type="module" src="/js/app.js"#));

        let (css_hdr, _) = http_request(addr, "GET", "/styles/app.css", None).await;
        assert!(css_hdr.starts_with("HTTP/1.1 200 OK"));

        let (js_hdr, _) = http_request(addr, "GET", "/js/app.js", None).await;
        assert!(js_hdr.starts_with("HTTP/1.1 200 OK"));

        let (diag_hdr, _) = http_request(addr, "GET", "/js/components/mathDiagrams.js", None).await;
        assert!(diag_hdr.starts_with("HTTP/1.1 200 OK"));

        let (_, stats_body) = http_request(addr, "GET", "/api/stats", None).await;
        let stats: serde_json::Value = serde_json::from_str(&stats_body).expect("stats json");
        assert_eq!(stats["total_packages"], 25);
        assert_eq!(stats["total_questions"], 1837);

        let (_, q_body) = http_request(
            addr,
            "GET",
            "/api/packages/hots-tkp-kematangan-pribadi/questions",
            None,
        )
        .await;
        let pkg_data: serde_json::Value = serde_json::from_str(&q_body).expect("questions json");
        let first_q = &pkg_data["questions"][0];
        assert!(first_q.get("correct_option").is_none());
        let first_q_id = first_q["id"].as_i64().expect("question id");
        let pkg_id = pkg_data["package"]["id"].as_i64().expect("package id");

        let check_payload = serde_json::json!({ "selected_option": "A" }).to_string();
        let (chk_hdr, chk_body) = http_request(
            addr,
            "POST",
            &format!("/api/questions/{first_q_id}/check"),
            Some(&check_payload),
        )
        .await;
        assert!(chk_hdr.starts_with("HTTP/1.1 200 OK"));
        let chk_json: serde_json::Value = serde_json::from_str(&chk_body).expect("check json");
        assert!(chk_json["score_earned"].as_i64().unwrap_or(0) >= 1);
        assert!(!chk_json["explanation"].as_str().unwrap_or("").is_empty());

        let submit_payload = serde_json::json!({
            "package_id": pkg_id,
            "mode": "learn",
            "started_at": "2026-12-03T15:00:00Z",
            "duration_seconds": 45,
            "answers": [
                {
                    "question_id": first_q_id,
                    "selected_option": "A",
                    "is_doubtful": false
                }
            ]
        })
        .to_string();
        let (sub_hdr, sub_body) = http_request(addr, "POST", "/api/attempts", Some(&submit_payload)).await;
        assert!(sub_hdr.starts_with("HTTP/1.1 201 Created"), "{sub_hdr}");
        let detail: serde_json::Value = serde_json::from_str(&sub_body).expect("attempt detail");
        let attempt_id = detail["attempt"]["id"].as_i64().expect("attempt id");

        let (_, math_chk_body) = http_request(
            addr,
            "POST",
            "/api/questions/37/check",
            Some(&serde_json::json!({ "selected_option": "B" }).to_string()),
        )
        .await;
        let math_chk: serde_json::Value = serde_json::from_str(&math_chk_body).expect("math check json");
        assert!(math_chk["is_correct"].as_bool().unwrap_or(false));
        assert_eq!(math_chk["visual_spec"]["type"], "series_groups");

        let (hist_hdr, hist_body) = http_request(addr, "GET", "/api/attempts", None).await;
        assert!(hist_hdr.starts_with("HTTP/1.1 200 OK"));
        let hist: serde_json::Value = serde_json::from_str(&hist_body).expect("attempts json");
        assert!(hist
            .as_array()
            .expect("array")
            .iter()
            .any(|item| item["id"].as_i64() == Some(attempt_id)));

        let (del_hdr, _) =
            http_request(addr, "DELETE", &format!("/api/attempts/{attempt_id}"), None).await;
        assert!(del_hdr.starts_with("HTTP/1.1 204 No Content"), "{del_hdr}");

        server_handle.abort();
        let _ = std::fs::remove_file(&temp_db);
    }
}
