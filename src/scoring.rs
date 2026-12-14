use crate::models::{OptionScores, PackageSummary, QuestionRecord};

pub const MAX_POINTS_PER_QUESTION: i64 = 5;
pub const DRILL_PASS_PERCENTAGE: f64 = 0.65;

/// Normalize and validate an option letter (`A`..`E`).
pub fn normalize_option(raw: &str) -> Option<String> {
    let trimmed = raw.trim().to_uppercase();
    match trimmed.as_str() {
        "A" | "B" | "C" | "D" | "E" => Some(trimmed),
        _ => None,
    }
}

/// Return the option-level score map for a question.
pub fn option_scores_for(question: &QuestionRecord) -> OptionScores {
    OptionScores {
        a: question.score_a,
        b: question.score_b,
        c: question.score_c,
        d: question.score_d,
        e: question.score_e,
    }
}

/// Evaluate a user's selected option against ground truth in the database.
pub fn evaluate_answer(question: &QuestionRecord, selected: Option<&str>) -> (bool, i64) {
    let Some(opt) = selected.and_then(normalize_option) else {
        return (false, 0);
    };

    let score = match opt.as_str() {
        "A" => question.score_a,
        "B" => question.score_b,
        "C" => question.score_c,
        "D" => question.score_d,
        "E" => question.score_e,
        _ => 0,
    };
    let is_correct = opt == question.correct_option;
    (is_correct, score)
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ScoreTotals {
    pub answered_count: i64,
    pub correct_count: i64,
    pub twk_score: i64,
    pub tiu_score: i64,
    pub tkp_score: i64,
    pub total_score: i64,
    pub max_score: i64,
    pub passed_passing_grade: bool,
}

/// Aggregate category scores and determine passing grade status.
pub fn aggregate_attempt_scores(
    package: &PackageSummary,
    evaluated: &[(QuestionRecord, Option<String>, bool, i64)],
) -> ScoreTotals {
    let mut answered_count = 0;
    let mut correct_count = 0;
    let mut twk_score = 0;
    let mut tiu_score = 0;
    let mut tkp_score = 0;

    for (q, selected, is_correct, score) in evaluated {
        if selected.is_some() {
            answered_count += 1;
        }
        if *is_correct {
            correct_count += 1;
        }
        match q.category.as_str() {
            "TWK" => twk_score += score,
            "TIU" => tiu_score += score,
            "TKP" => tkp_score += score,
            _ => {}
        }
    }

    let total_score = twk_score + tiu_score + tkp_score;
    let max_score = (evaluated.len() as i64) * MAX_POINTS_PER_QUESTION;

    let passed_passing_grade = if package.category == "SIMULASI" {
        twk_score >= package.passing_grade_twk
            && tiu_score >= package.passing_grade_tiu
            && tkp_score >= package.passing_grade_tkp
    } else if max_score > 0 {
        (total_score as f64) >= (max_score as f64) * DRILL_PASS_PERCENTAGE
    } else {
        false
    };

    ScoreTotals {
        answered_count,
        correct_count,
        twk_score,
        tiu_score,
        tkp_score,
        total_score,
        max_score,
        passed_passing_grade,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_question(id: i64, category: &str, correct: &str) -> QuestionRecord {
        let is_tkp = category == "TKP";
        QuestionRecord {
            id,
            question_number: id,
            category: category.to_string(),
            subtest: category.to_string(),
            passage_text: None,
            question_text: "Contoh soal".to_string(),
            option_a: "A".to_string(),
            option_b: "B".to_string(),
            option_c: "C".to_string(),
            option_d: "D".to_string(),
            option_e: Some("E".to_string()),
            correct_option: correct.to_string(),
            score_a: if is_tkp { 5 } else if correct == "A" { 5 } else { 0 },
            score_b: if is_tkp { 4 } else if correct == "B" { 5 } else { 0 },
            score_c: if is_tkp { 3 } else if correct == "C" { 5 } else { 0 },
            score_d: if is_tkp { 2 } else if correct == "D" { 5 } else { 0 },
            score_e: if is_tkp { 1 } else if correct == "E" { 5 } else { 0 },
            explanation: "Pembahasan".to_string(),
            visual_spec: None,
        }
    }

    fn sample_package(category: &str) -> PackageSummary {
        PackageSummary {
            id: 1,
            slug: "test".to_string(),
            title: "Test".to_string(),
            category: category.to_string(),
            subtest: "Test".to_string(),
            description: "Test".to_string(),
            source_file: "test.pdf".to_string(),
            duration_minutes: 100,
            question_count: 100,
            passing_grade_twk: 65,
            passing_grade_tiu: 80,
            passing_grade_tkp: 166,
            attempt_count: 0,
            best_score: None,
            last_attempt_id: None,
            last_passed: None,
        }
    }

    #[test]
    fn evaluates_twk_and_tkp_scores_accurately() {
        let twk = sample_question(1, "TWK", "D");
        assert_eq!(evaluate_answer(&twk, Some("d")), (true, 5));
        assert_eq!(evaluate_answer(&twk, Some("A")), (false, 0));
        assert_eq!(evaluate_answer(&twk, None), (false, 0));

        let tkp = sample_question(2, "TKP", "A");
        assert_eq!(evaluate_answer(&tkp, Some("A")), (true, 5));
        assert_eq!(evaluate_answer(&tkp, Some("C")), (false, 3));
        assert_eq!(evaluate_answer(&tkp, Some("E")), (false, 1));
    }

    #[test]
    fn validates_passing_grade_for_simulasi() {
        let pkg = sample_package("SIMULASI");
        let mut evaluated = Vec::new();
        for i in 1..=13 {
            let q = sample_question(i, "TWK", "A");
            evaluated.push((q, Some("A".to_string()), true, 5)); // 13 * 5 = 65
        }
        for i in 14..=29 {
            let q = sample_question(i, "TIU", "A");
            evaluated.push((q, Some("A".to_string()), true, 5)); // 16 * 5 = 80
        }
        for i in 30..=63 {
            let q = sample_question(i, "TKP", "A");
            evaluated.push((q, Some("A".to_string()), true, 5)); // 34 * 5 = 170 >= 166
        }
        let totals = aggregate_attempt_scores(&pkg, &evaluated);
        assert_eq!(totals.twk_score, 65);
        assert_eq!(totals.tiu_score, 80);
        assert_eq!(totals.tkp_score, 170);
        assert!(totals.passed_passing_grade);
    }

    #[test]
    fn fails_simulasi_if_one_category_below_passing_grade() {
        let pkg = sample_package("SIMULASI");
        let evaluated = vec![
            (sample_question(1, "TWK", "A"), Some("A".to_string()), true, 5), // 5 < 65
            (sample_question(2, "TIU", "A"), Some("A".to_string()), true, 5),
            (sample_question(3, "TKP", "A"), Some("A".to_string()), true, 5),
        ];
        let totals = aggregate_attempt_scores(&pkg, &evaluated);
        assert!(!totals.passed_passing_grade);
    }
}
