use std::collections::HashMap;
use std::path::Path;
use std::sync::Mutex;

use chrono::Utc;
use rusqlite::{params, Connection, OptionalExtension};

use crate::models::{
    AnswerReviewItem, AttemptDetail, AttemptSummary, DashboardStats, PackageSummary,
    QuestionPublic, QuestionRecord, SubmitAttemptRequest,
};
use crate::scoring::{aggregate_attempt_scores, evaluate_answer, normalize_option, option_scores_for};

pub struct Database {
    conn: Mutex<Connection>,
}

impl Database {
    pub fn open(path: &Path) -> Result<Self, rusqlite::Error> {
        let conn = Connection::open(path)?;
        conn.execute_batch("PRAGMA foreign_keys = ON; PRAGMA journal_mode = WAL;")?;
        Ok(Self {
            conn: Mutex::new(conn),
        })
    }

    pub fn get_stats(&self) -> Result<DashboardStats, rusqlite::Error> {
        let conn = self.conn.lock().expect("database mutex poisoned");
        let total_packages: i64 = conn.query_row("SELECT COUNT(*) FROM packages", [], |r| r.get(0))?;
        let total_questions: i64 = conn.query_row("SELECT COUNT(*) FROM questions", [], |r| r.get(0))?;
        let total_attempts: i64 = conn.query_row("SELECT COUNT(*) FROM attempts", [], |r| r.get(0))?;
        let passed_attempts: i64 = conn.query_row(
            "SELECT COUNT(*) FROM attempts WHERE passed_passing_grade = 1",
            [],
            |r| r.get(0),
        )?;
        let best_total_score: i64 = conn.query_row(
            "SELECT COALESCE(MAX(total_score), 0) FROM attempts",
            [],
            |r| r.get(0),
        )?;
        let average_accuracy_pct: f64 = conn.query_row(
            "SELECT COALESCE(AVG(CASE WHEN max_score > 0 THEN (total_score * 100.0 / max_score) ELSE 0 END), 0.0) FROM attempts",
            [],
            |r| r.get(0),
        )?;

        Ok(DashboardStats {
            total_packages,
            total_questions,
            total_attempts,
            passed_attempts,
            average_accuracy_pct: (average_accuracy_pct * 10.0).round() / 10.0,
            best_total_score,
        })
    }

    pub fn list_packages(&self) -> Result<Vec<PackageSummary>, rusqlite::Error> {
        let conn = self.conn.lock().expect("database mutex poisoned");
        let mut stmt = conn.prepare(
            "SELECT
                p.id, p.slug, p.title, p.category, p.subtest, p.description, p.source_file,
                p.duration_minutes, p.question_count, p.passing_grade_twk, p.passing_grade_tiu, p.passing_grade_tkp,
                (SELECT COUNT(*) FROM attempts a WHERE a.package_id = p.id) AS attempt_count,
                (SELECT MAX(a.total_score) FROM attempts a WHERE a.package_id = p.id) AS best_score,
                (SELECT a.id FROM attempts a WHERE a.package_id = p.id ORDER BY a.id DESC LIMIT 1) AS last_attempt_id,
                (SELECT a.passed_passing_grade FROM attempts a WHERE a.package_id = p.id ORDER BY a.id DESC LIMIT 1) AS last_passed
            FROM packages p
            ORDER BY
                CASE p.category WHEN 'SIMULASI' THEN 1 WHEN 'TWK' THEN 2 WHEN 'TIU' THEN 3 ELSE 4 END,
                p.id ASC",
        )?;

        let rows = stmt.query_map([], map_package_row)?;
        rows.collect()
    }

    pub fn get_package_questions_by_slug(
        &self,
        slug: &str,
    ) -> Result<Option<(PackageSummary, Vec<QuestionPublic>)>, rusqlite::Error> {
        let conn = self.conn.lock().expect("database mutex poisoned");
        let Some(pkg) = Self::fetch_package_by_slug_locked(&conn, slug)? else {
            return Ok(None);
        };

        let mut stmt = conn.prepare(
            "SELECT id, question_number, category, subtest, passage_text, question_text,
                    option_a, option_b, option_c, option_d, option_e
             FROM questions
             WHERE package_id = ?1
             ORDER BY RANDOM()",
        )?;

        let questions = stmt
            .query_map(params![pkg.id], |row| {
                Ok(QuestionPublic {
                    id: row.get(0)?,
                    question_number: row.get(1)?,
                    category: row.get(2)?,
                    subtest: row.get(3)?,
                    passage_text: row.get(4)?,
                    question_text: row.get(5)?,
                    option_a: row.get(6)?,
                    option_b: row.get(7)?,
                    option_c: row.get(8)?,
                    option_d: row.get(9)?,
                    option_e: row.get(10)?,
                })
            })?
            .collect::<Result<Vec<_>, _>>()?;

        Ok(Some((pkg, questions)))
    }

    pub fn get_question_by_id(&self, question_id: i64) -> Result<Option<QuestionRecord>, rusqlite::Error> {
        let conn = self.conn.lock().expect("database mutex poisoned");
        conn.query_row(
            "SELECT id, question_number, category, subtest, passage_text, question_text,
                    option_a, option_b, option_c, option_d, option_e,
                    correct_option, score_a, score_b, score_c, score_d, score_e, explanation, visual_spec
             FROM questions WHERE id = ?1",
            params![question_id],
            map_question_record,
        )
        .optional()
    }

    pub fn create_attempt(&self, req: &SubmitAttemptRequest) -> Result<Option<AttemptDetail>, rusqlite::Error> {
        let mut conn = self.conn.lock().expect("database mutex poisoned");
        let Some(pkg) = Self::fetch_package_by_id_locked(&conn, req.package_id)? else {
            return Ok(None);
        };

        let mut stmt = conn.prepare(
            "SELECT id, question_number, category, subtest, passage_text, question_text,
                    option_a, option_b, option_c, option_d, option_e,
                    correct_option, score_a, score_b, score_c, score_d, score_e, explanation, visual_spec
             FROM questions WHERE package_id = ?1 ORDER BY question_number ASC",
        )?;
        let questions: Vec<QuestionRecord> = stmt
            .query_map(params![pkg.id], map_question_record)?
            .collect::<Result<Vec<_>, _>>()?;
        drop(stmt);

        if questions.is_empty() {
            return Ok(None);
        }

        let answer_map: HashMap<i64, (Option<String>, bool)> = req
            .answers
            .iter()
            .map(|item| {
                let opt = item.selected_option.as_deref().and_then(normalize_option);
                let doubtful = item.is_doubtful.unwrap_or(false);
                (item.question_id, (opt, doubtful))
            })
            .collect();

        let mut evaluated = Vec::with_capacity(questions.len());
        let mut doubtful_flags = Vec::with_capacity(questions.len());
        for q in questions {
            let (selected, doubtful) = answer_map.get(&q.id).cloned().unwrap_or((None, false));
            let (is_correct, score_earned) = evaluate_answer(&q, selected.as_deref());
            doubtful_flags.push(doubtful);
            evaluated.push((q, selected, is_correct, score_earned));
        }

        let totals = aggregate_attempt_scores(&pkg, &evaluated);
        let finished_at = Utc::now().to_rfc3339();
        let safe_duration = req.duration_seconds.clamp(0, 86_400);

        let tx = conn.transaction()?;
        tx.execute(
            "INSERT INTO attempts (
                package_id, mode, started_at, finished_at, duration_seconds,
                total_questions, answered_count, correct_count,
                twk_score, tiu_score, tkp_score, total_score, max_score, passed_passing_grade
            ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14)",
            params![
                pkg.id,
                req.mode,
                req.started_at,
                finished_at,
                safe_duration,
                evaluated.len() as i64,
                totals.answered_count,
                totals.correct_count,
                totals.twk_score,
                totals.tiu_score,
                totals.tkp_score,
                totals.total_score,
                totals.max_score,
                if totals.passed_passing_grade { 1 } else { 0 },
            ],
        )?;
        let attempt_id = tx.last_insert_rowid();

        {
            let mut insert_ans = tx.prepare(
                "INSERT INTO attempt_answers (
                    attempt_id, question_id, selected_option, is_doubtful, is_correct, score_earned
                ) VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
            )?;
            for ((q, selected, is_correct, score_earned), doubtful) in
                evaluated.iter().zip(doubtful_flags.iter())
            {
                insert_ans.execute(params![
                    attempt_id,
                    q.id,
                    selected.as_deref(),
                    if *doubtful { 1 } else { 0 },
                    if *is_correct { 1 } else { 0 },
                    score_earned,
                ])?;
            }
        }
        tx.commit()?;

        Self::fetch_attempt_detail_locked(&conn, attempt_id)
    }

    pub fn list_attempts(&self, category: Option<&str>) -> Result<Vec<AttemptSummary>, rusqlite::Error> {
        let conn = self.conn.lock().expect("database mutex poisoned");
        let base_sql = "SELECT
                a.id, a.package_id, p.slug, p.title, p.category, a.mode,
                a.started_at, a.finished_at, a.duration_seconds,
                a.total_questions, a.answered_count, a.correct_count,
                a.twk_score, a.tiu_score, a.tkp_score, a.total_score, a.max_score, a.passed_passing_grade
            FROM attempts a
            JOIN packages p ON p.id = a.package_id";

        if let Some(cat) = category {
            let sql = format!("{base_sql} WHERE p.category = ?1 ORDER BY a.id DESC");
            let mut stmt = conn.prepare(&sql)?;
            let rows = stmt.query_map(params![cat], map_attempt_summary)?;
            rows.collect()
        } else {
            let sql = format!("{base_sql} ORDER BY a.id DESC");
            let mut stmt = conn.prepare(&sql)?;
            let rows = stmt.query_map([], map_attempt_summary)?;
            rows.collect()
        }
    }

    pub fn get_attempt_detail(&self, attempt_id: i64) -> Result<Option<AttemptDetail>, rusqlite::Error> {
        let conn = self.conn.lock().expect("database mutex poisoned");
        Self::fetch_attempt_detail_locked(&conn, attempt_id)
    }

    pub fn delete_attempt(&self, attempt_id: i64) -> Result<bool, rusqlite::Error> {
        let conn = self.conn.lock().expect("database mutex poisoned");
        let affected = conn.execute("DELETE FROM attempts WHERE id = ?1", params![attempt_id])?;
        Ok(affected > 0)
    }

    fn fetch_package_by_slug_locked(
        conn: &Connection,
        slug: &str,
    ) -> Result<Option<PackageSummary>, rusqlite::Error> {
        conn.query_row(
            "SELECT
                p.id, p.slug, p.title, p.category, p.subtest, p.description, p.source_file,
                p.duration_minutes, p.question_count, p.passing_grade_twk, p.passing_grade_tiu, p.passing_grade_tkp,
                (SELECT COUNT(*) FROM attempts a WHERE a.package_id = p.id),
                (SELECT MAX(a.total_score) FROM attempts a WHERE a.package_id = p.id),
                (SELECT a.id FROM attempts a WHERE a.package_id = p.id ORDER BY a.id DESC LIMIT 1),
                (SELECT a.passed_passing_grade FROM attempts a WHERE a.package_id = p.id ORDER BY a.id DESC LIMIT 1)
             FROM packages p WHERE p.slug = ?1",
            params![slug],
            map_package_row,
        )
        .optional()
    }

    fn fetch_package_by_id_locked(
        conn: &Connection,
        id: i64,
    ) -> Result<Option<PackageSummary>, rusqlite::Error> {
        conn.query_row(
            "SELECT
                p.id, p.slug, p.title, p.category, p.subtest, p.description, p.source_file,
                p.duration_minutes, p.question_count, p.passing_grade_twk, p.passing_grade_tiu, p.passing_grade_tkp,
                (SELECT COUNT(*) FROM attempts a WHERE a.package_id = p.id),
                (SELECT MAX(a.total_score) FROM attempts a WHERE a.package_id = p.id),
                (SELECT a.id FROM attempts a WHERE a.package_id = p.id ORDER BY a.id DESC LIMIT 1),
                (SELECT a.passed_passing_grade FROM attempts a WHERE a.package_id = p.id ORDER BY a.id DESC LIMIT 1)
             FROM packages p WHERE p.id = ?1",
            params![id],
            map_package_row,
        )
        .optional()
    }

    fn fetch_attempt_detail_locked(
        conn: &Connection,
        attempt_id: i64,
    ) -> Result<Option<AttemptDetail>, rusqlite::Error> {
        let attempt = conn
            .query_row(
                "SELECT
                    a.id, a.package_id, p.slug, p.title, p.category, a.mode,
                    a.started_at, a.finished_at, a.duration_seconds,
                    a.total_questions, a.answered_count, a.correct_count,
                    a.twk_score, a.tiu_score, a.tkp_score, a.total_score, a.max_score, a.passed_passing_grade
                 FROM attempts a
                 JOIN packages p ON p.id = a.package_id
                 WHERE a.id = ?1",
                params![attempt_id],
                map_attempt_summary,
            )
            .optional()?;

        let Some(attempt) = attempt else {
            return Ok(None);
        };

        let Some(package) = Self::fetch_package_by_id_locked(conn, attempt.package_id)? else {
            return Ok(None);
        };

        let mut stmt = conn.prepare(
            "SELECT
                q.id, q.question_number, q.category, q.subtest, q.passage_text, q.question_text,
                q.option_a, q.option_b, q.option_c, q.option_d, q.option_e,
                q.correct_option, q.score_a, q.score_b, q.score_c, q.score_d, q.score_e, q.explanation, q.visual_spec,
                aa.selected_option, aa.is_doubtful, aa.is_correct, aa.score_earned
             FROM attempt_answers aa
             JOIN questions q ON q.id = aa.question_id
             WHERE aa.attempt_id = ?1
             ORDER BY q.question_number ASC",
        )?;

        let answers = stmt
            .query_map(params![attempt_id], |row| {
                let q = map_question_record(row)?;
                let selected_option: Option<String> = row.get(19)?;
                let is_doubtful: i64 = row.get(20)?;
                let is_correct: i64 = row.get(21)?;
                let score_earned: i64 = row.get(22)?;
                let visual_spec = q
                    .visual_spec
                    .as_deref()
                    .and_then(|s| serde_json::from_str::<serde_json::Value>(s).ok());
                Ok(AnswerReviewItem {
                    question_id: q.id,
                    question_number: q.question_number,
                    category: q.category.clone(),
                    subtest: q.subtest.clone(),
                    passage_text: q.passage_text.clone(),
                    question_text: q.question_text.clone(),
                    option_a: q.option_a.clone(),
                    option_b: q.option_b.clone(),
                    option_c: q.option_c.clone(),
                    option_d: q.option_d.clone(),
                    option_e: q.option_e.clone(),
                    selected_option,
                    is_doubtful: is_doubtful != 0,
                    correct_option: q.correct_option.clone(),
                    is_correct: is_correct != 0,
                    score_earned,
                    option_scores: option_scores_for(&q),
                    explanation: q.explanation,
                    visual_spec,
                })
            })?
            .collect::<Result<Vec<_>, _>>()?;

        Ok(Some(AttemptDetail {
            attempt,
            package,
            answers,
        }))
    }
}

fn map_package_row(row: &rusqlite::Row<'_>) -> Result<PackageSummary, rusqlite::Error> {
    let last_passed: Option<i64> = row.get(15)?;
    Ok(PackageSummary {
        id: row.get(0)?,
        slug: row.get(1)?,
        title: row.get(2)?,
        category: row.get(3)?,
        subtest: row.get(4)?,
        description: row.get(5)?,
        source_file: row.get(6)?,
        duration_minutes: row.get(7)?,
        question_count: row.get(8)?,
        passing_grade_twk: row.get(9)?,
        passing_grade_tiu: row.get(10)?,
        passing_grade_tkp: row.get(11)?,
        attempt_count: row.get(12)?,
        best_score: row.get(13)?,
        last_attempt_id: row.get(14)?,
        last_passed: last_passed.map(|v| v != 0),
    })
}

fn map_question_record(row: &rusqlite::Row<'_>) -> Result<QuestionRecord, rusqlite::Error> {
    Ok(QuestionRecord {
        id: row.get(0)?,
        question_number: row.get(1)?,
        category: row.get(2)?,
        subtest: row.get(3)?,
        passage_text: row.get(4)?,
        question_text: row.get(5)?,
        option_a: row.get(6)?,
        option_b: row.get(7)?,
        option_c: row.get(8)?,
        option_d: row.get(9)?,
        option_e: row.get(10)?,
        correct_option: row.get(11)?,
        score_a: row.get(12)?,
        score_b: row.get(13)?,
        score_c: row.get(14)?,
        score_d: row.get(15)?,
        score_e: row.get(16)?,
        explanation: row.get(17)?,
        visual_spec: row.get(18)?,
    })
}

fn map_attempt_summary(row: &rusqlite::Row<'_>) -> Result<AttemptSummary, rusqlite::Error> {
    let passed: i64 = row.get(17)?;
    Ok(AttemptSummary {
        id: row.get(0)?,
        package_id: row.get(1)?,
        package_slug: row.get(2)?,
        package_title: row.get(3)?,
        package_category: row.get(4)?,
        mode: row.get(5)?,
        started_at: row.get(6)?,
        finished_at: row.get(7)?,
        duration_seconds: row.get(8)?,
        total_questions: row.get(9)?,
        answered_count: row.get(10)?,
        correct_count: row.get(11)?,
        twk_score: row.get(12)?,
        tiu_score: row.get(13)?,
        tkp_score: row.get(14)?,
        total_score: row.get(15)?,
        max_score: row.get(16)?,
        passed_passing_grade: passed != 0,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn opens_real_cpns_database_with_all_packages() {
        let db = Database::open(Path::new("data/cpns.db")).expect("failed to open data/cpns.db");
        let stats = db.get_stats().expect("stats query failed");
        assert_eq!(stats.total_packages, 25);
        assert_eq!(stats.total_questions, 1837);

        let packages = db.list_packages().expect("list_packages failed");
        assert_eq!(packages.len(), 25);

        let first = db
            .get_package_questions_by_slug("simulasi-skd-2024-paket-1")
            .expect("query failed")
            .expect("package missing");
        assert_eq!(first.1.len() as i64, first.0.question_count);
    }

    #[test]
    fn shuffles_question_order_across_sessions() {
        let db = Database::open(Path::new("data/cpns.db")).expect("failed to open data/cpns.db");
        let run1 = db
            .get_package_questions_by_slug("simulasi-skd-2024-paket-1")
            .expect("query 1 failed")
            .expect("package missing")
            .1;
        let run2 = db
            .get_package_questions_by_slug("simulasi-skd-2024-paket-1")
            .expect("query 2 failed")
            .expect("package missing")
            .1;

        let ids1: Vec<i64> = run1.iter().map(|q| q.id).collect();
        let ids2: Vec<i64> = run2.iter().map(|q| q.id).collect();
        assert_eq!(ids1.len(), ids2.len());
        assert_ne!(ids1, ids2, "urutan soal seharusnya teracak di tiap sesi");
    }
}
