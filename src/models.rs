use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackageSummary {
    pub id: i64,
    pub slug: String,
    pub title: String,
    pub category: String,
    pub subtest: String,
    pub description: String,
    pub source_file: String,
    pub duration_minutes: i64,
    pub question_count: i64,
    pub passing_grade_twk: i64,
    pub passing_grade_tiu: i64,
    pub passing_grade_tkp: i64,
    pub attempt_count: i64,
    pub best_score: Option<i64>,
    pub last_attempt_id: Option<i64>,
    pub last_passed: Option<bool>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QuestionPublic {
    pub id: i64,
    pub question_number: i64,
    pub category: String,
    pub subtest: String,
    pub passage_text: Option<String>,
    pub question_text: String,
    pub option_a: String,
    pub option_b: String,
    pub option_c: String,
    pub option_d: String,
    pub option_e: Option<String>,
}

#[derive(Debug, Clone)]
pub struct QuestionRecord {
    pub id: i64,
    pub question_number: i64,
    pub category: String,
    pub subtest: String,
    pub passage_text: Option<String>,
    pub question_text: String,
    pub option_a: String,
    pub option_b: String,
    pub option_c: String,
    pub option_d: String,
    pub option_e: Option<String>,
    pub correct_option: String,
    pub score_a: i64,
    pub score_b: i64,
    pub score_c: i64,
    pub score_d: i64,
    pub score_e: i64,
    pub explanation: String,
    pub visual_spec: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct PackageQuestionsResponse {
    pub package: PackageSummary,
    pub questions: Vec<QuestionPublic>,
}

#[derive(Debug, Deserialize)]
pub struct CheckQuestionRequest {
    pub selected_option: String,
}

#[derive(Debug, Clone, Copy, Serialize)]
pub struct OptionScores {
    pub a: i64,
    pub b: i64,
    pub c: i64,
    pub d: i64,
    pub e: i64,
}

#[derive(Debug, Serialize)]
pub struct CheckQuestionResponse {
    pub question_id: i64,
    pub selected_option: String,
    pub correct_option: String,
    pub is_correct: bool,
    pub score_earned: i64,
    pub option_scores: OptionScores,
    pub explanation: String,
    pub visual_spec: Option<serde_json::Value>,
}

#[derive(Debug, Deserialize)]
pub struct SubmitAnswerItem {
    pub question_id: i64,
    pub selected_option: Option<String>,
    pub is_doubtful: Option<bool>,
}

#[derive(Debug, Deserialize)]
pub struct SubmitAttemptRequest {
    pub package_id: i64,
    pub mode: String,
    pub started_at: String,
    pub duration_seconds: i64,
    pub answers: Vec<SubmitAnswerItem>,
}

#[derive(Debug, Clone, Serialize)]
pub struct AttemptSummary {
    pub id: i64,
    pub package_id: i64,
    pub package_slug: String,
    pub package_title: String,
    pub package_category: String,
    pub mode: String,
    pub started_at: String,
    pub finished_at: String,
    pub duration_seconds: i64,
    pub total_questions: i64,
    pub answered_count: i64,
    pub correct_count: i64,
    pub twk_score: i64,
    pub tiu_score: i64,
    pub tkp_score: i64,
    pub total_score: i64,
    pub max_score: i64,
    pub passed_passing_grade: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct AnswerReviewItem {
    pub question_id: i64,
    pub question_number: i64,
    pub category: String,
    pub subtest: String,
    pub passage_text: Option<String>,
    pub question_text: String,
    pub option_a: String,
    pub option_b: String,
    pub option_c: String,
    pub option_d: String,
    pub option_e: Option<String>,
    pub selected_option: Option<String>,
    pub is_doubtful: bool,
    pub correct_option: String,
    pub is_correct: bool,
    pub score_earned: i64,
    pub option_scores: OptionScores,
    pub explanation: String,
    pub visual_spec: Option<serde_json::Value>,
}

#[derive(Debug, Serialize)]
pub struct AttemptDetail {
    pub attempt: AttemptSummary,
    pub package: PackageSummary,
    pub answers: Vec<AnswerReviewItem>,
}

#[derive(Debug, Serialize)]
pub struct DashboardStats {
    pub total_packages: i64,
    pub total_questions: i64,
    pub total_attempts: i64,
    pub passed_attempts: i64,
    pub average_accuracy_pct: f64,
    pub best_total_score: i64,
}

#[derive(Debug, Serialize)]
pub struct ApiErrorBody {
    pub error: String,
}
