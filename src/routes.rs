use std::sync::Arc;

use axum::{
    extract::{Path, Query, State},
    http::StatusCode,
    response::{IntoResponse, Response},
    routing::{delete, get, post},
    Json, Router,
};
use serde::Deserialize;

use crate::db::Database;
use crate::models::{
    ApiErrorBody, CheckQuestionRequest, CheckQuestionResponse, PackageQuestionsResponse,
    SubmitAttemptRequest,
};
use crate::scoring::{evaluate_answer, normalize_option, option_scores_for};

pub struct AppState {
    pub db: Arc<Database>,
}

pub fn api_router(state: Arc<AppState>) -> Router {
    Router::new()
        .route("/health", get(health_check))
        .route("/stats", get(get_stats))
        .route("/packages", get(list_packages))
        .route("/packages/:slug/questions", get(get_package_questions))
        .route("/questions/:id/check", post(check_single_question))
        .route("/attempts", get(list_attempts).post(submit_attempt))
        .route("/attempts/:id", get(get_attempt_detail))
        .route("/attempts/:id", delete(delete_attempt))
        .with_state(state)
}

fn error_response(status: StatusCode, message: impl Into<String>) -> Response {
    (
        status,
        Json(ApiErrorBody {
            error: message.into(),
        }),
    )
        .into_response()
}

fn internal_error(err: rusqlite::Error) -> Response {
    eprintln!("Database error: {err}");
    error_response(
        StatusCode::INTERNAL_SERVER_ERROR,
        "Terjadi kesalahan pada database lokal.",
    )
}

async fn health_check() -> Json<serde_json::Value> {
    Json(serde_json::json!({ "status": "ok" }))
}

async fn get_stats(State(state): State<Arc<AppState>>) -> Response {
    match state.db.get_stats() {
        Ok(stats) => Json(stats).into_response(),
        Err(err) => internal_error(err),
    }
}

async fn list_packages(State(state): State<Arc<AppState>>) -> Response {
    match state.db.list_packages() {
        Ok(pkgs) => Json(pkgs).into_response(),
        Err(err) => internal_error(err),
    }
}

async fn get_package_questions(
    State(state): State<Arc<AppState>>,
    Path(slug): Path<String>,
) -> Response {
    let clean_slug = slug.trim();
    if clean_slug.is_empty() || clean_slug.len() > 100 {
        return error_response(StatusCode::BAD_REQUEST, "Slug paket soal tidak valid.");
    }

    match state.db.get_package_questions_by_slug(clean_slug) {
        Ok(Some((package, questions))) => {
            Json(PackageQuestionsResponse { package, questions }).into_response()
        }
        Ok(None) => error_response(StatusCode::NOT_FOUND, "Paket soal tidak ditemukan."),
        Err(err) => internal_error(err),
    }
}

async fn check_single_question(
    State(state): State<Arc<AppState>>,
    Path(question_id): Path<i64>,
    Json(payload): Json<CheckQuestionRequest>,
) -> Response {
    let Some(selected) = normalize_option(&payload.selected_option) else {
        return error_response(
            StatusCode::BAD_REQUEST,
            "Pilihan jawaban harus berupa huruf A, B, C, D, atau E.",
        );
    };

    let question = match state.db.get_question_by_id(question_id) {
        Ok(Some(q)) => q,
        Ok(None) => return error_response(StatusCode::NOT_FOUND, "Soal tidak ditemukan."),
        Err(err) => return internal_error(err),
    };

    let (is_correct, score_earned) = evaluate_answer(&question, Some(&selected));
    let visual_spec = question
        .visual_spec
        .as_deref()
        .and_then(|s| serde_json::from_str::<serde_json::Value>(s).ok());
    Json(CheckQuestionResponse {
        question_id: question.id,
        selected_option: selected,
        correct_option: question.correct_option.clone(),
        is_correct,
        score_earned,
        option_scores: option_scores_for(&question),
        explanation: question.explanation,
        visual_spec,
    })
    .into_response()
}

#[derive(Debug, Deserialize)]
struct AttemptFilterQuery {
    category: Option<String>,
}

async fn list_attempts(
    State(state): State<Arc<AppState>>,
    Query(query): Query<AttemptFilterQuery>,
) -> Response {
    let valid_cat = match query.category.as_deref().map(str::trim) {
        None | Some("") => None,
        Some("SIMULASI") => Some("SIMULASI"),
        Some("TWK") => Some("TWK"),
        Some("TIU") => Some("TIU"),
        Some("TKP") => Some("TKP"),
        Some(_) => {
            return error_response(
                StatusCode::BAD_REQUEST,
                "Kategori filter harus SIMULASI, TWK, TIU, atau TKP.",
            );
        }
    };

    match state.db.list_attempts(valid_cat) {
        Ok(list) => Json(list).into_response(),
        Err(err) => internal_error(err),
    }
}

async fn submit_attempt(
    State(state): State<Arc<AppState>>,
    Json(payload): Json<SubmitAttemptRequest>,
) -> Response {
    let mode = payload.mode.trim().to_lowercase();
    if mode != "cat" && mode != "learn" {
        return error_response(StatusCode::BAD_REQUEST, "Mode pengerjaan harus 'cat' atau 'learn'.");
    }
    if payload.started_at.trim().is_empty() || payload.started_at.len() > 64 {
        return error_response(StatusCode::BAD_REQUEST, "Timestamp mulai tidak valid.");
    }

    let normalized_req = SubmitAttemptRequest {
        mode,
        ..payload
    };

    match state.db.create_attempt(&normalized_req) {
        Ok(Some(detail)) => (StatusCode::CREATED, Json(detail)).into_response(),
        Ok(None) => error_response(StatusCode::NOT_FOUND, "Paket soal tidak ditemukan."),
        Err(err) => internal_error(err),
    }
}

async fn get_attempt_detail(
    State(state): State<Arc<AppState>>,
    Path(attempt_id): Path<i64>,
) -> Response {
    match state.db.get_attempt_detail(attempt_id) {
        Ok(Some(detail)) => Json(detail).into_response(),
        Ok(None) => error_response(StatusCode::NOT_FOUND, "Riwayat pengerjaan tidak ditemukan."),
        Err(err) => internal_error(err),
    }
}

async fn delete_attempt(
    State(state): State<Arc<AppState>>,
    Path(attempt_id): Path<i64>,
) -> Response {
    match state.db.delete_attempt(attempt_id) {
        Ok(true) => StatusCode::NO_CONTENT.into_response(),
        Ok(false) => error_response(StatusCode::NOT_FOUND, "Riwayat pengerjaan tidak ditemukan."),
        Err(err) => internal_error(err),
    }
}
