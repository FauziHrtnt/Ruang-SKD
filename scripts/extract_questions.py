import os
import re
import sqlite3
from pathlib import Path
import fitz

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "02. Data"
DB_PATH = BASE_DIR / "data" / "cpns.db"


def extract_two_col(page: fitz.Page, top_margin: float = 20.0, bottom_margin: float = 28.0) -> str:
    """Extract text from a two-column page in left-then-right reading order."""
    w = page.rect.width
    h = page.rect.height
    blocks = page.get_text("blocks")
    left = [b for b in blocks if b[6] == 0 and b[0] < w * 0.48 and b[1] > top_margin and b[3] < h - bottom_margin]
    right = [b for b in blocks if b[6] == 0 and b[0] >= w * 0.48 and b[1] > top_margin and b[3] < h - bottom_margin]
    left.sort(key=lambda b: (b[1], b[0]))
    right.sort(key=lambda b: (b[1], b[0]))
    return "\n".join(b[4].strip() for b in left + right)


def clean_wrapped_text(text: str) -> str:
    """Normalize line wraps, join soft-hyphenated words, and collapse extra whitespace."""
    if not text:
        return ""
    text = text.replace("\u00ad", "-").replace("\xa0", " ").replace("\r\n", "\n").replace("\r", "\n")

    def join_hyphen(match: re.Match) -> str:
        left, right = match.group(1), match.group(2)
        if left.lower() == right.lower() or right[0].isupper():
            return f"{left}-{right}"
        return f"{left}{right}"

    text = re.sub(r"([A-Za-z]+)-\s*\n\s*([A-Za-z]+)", join_hyphen, text)
    raw_lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    raw_lines = [ln for ln in raw_lines if ln]
    if not raw_lines:
        return ""

    list_marker = re.compile(r"^(?:[a-z]\.|[1-9]\d?\)|[-•⇒]|Diketahui:|Ditanya:|Jawab:|Polanya:|Urutan )")
    merged: list[str] = [raw_lines[0]]
    for ln in raw_lines[1:]:
        if list_marker.match(ln):
            merged.append("\n" + ln)
        else:
            merged.append(" " + ln)
    return "".join(merged).strip()


def split_sequential_items(text: str, start_num: int = 1, max_num: int = 150) -> dict[int, str]:
    """
    Split text by sequential item markers like '1. ', '2. ', ... up to max_num.
    Searching sequentially prevents internal numbered lists (1., 2.) inside a question
    stem from splitting the question prematurely.
    """
    items: dict[int, str] = {}
    pos = 0
    current_num = None
    current_start = 0

    for n in range(start_num, max_num + 1):
        pattern = re.compile(rf"(?:^|\n){n}\.\s+")
        match = pattern.search(text, pos)
        if not match:
            # Try tolerating missing space or rare line format for current n
            continue
        if current_num is not None:
            items[current_num] = text[current_start:match.start()].strip()
        current_num = n
        current_start = match.end()
        pos = match.end()

    if current_num is not None:
        items[current_num] = text[current_start:].strip()
    return items


def parse_options_block(block: str, lowercase_only: bool = False) -> tuple[str, dict[str, str]] | None:
    """Extract question stem and options A..E from a question block."""
    opt_pattern = r"(?:^|\n)([a-e])\.\s+" if lowercase_only else r"(?:^|\n)([A-Ea-e])\.\s+"
    matches = list(re.finditer(opt_pattern, block))
    if not matches:
        return None

    # Find sequence starting with A/a
    seq_matches: list[re.Match] = []
    expected_letters = ["A", "B", "C", "D", "E"]
    idx = 0
    for m in matches:
        letter = m.group(1).upper()
        if idx < len(expected_letters) and letter == expected_letters[idx]:
            seq_matches.append(m)
            idx += 1
        elif letter == "A" and idx < 4:
            # Restart if a false 'A.' appeared earlier
            seq_matches = [m]
            idx = 1

    if len(seq_matches) < 4:
        return None

    stem = clean_wrapped_text(block[:seq_matches[0].start()])
    options: dict[str, str] = {}
    for i, m in enumerate(seq_matches):
        letter = m.group(1).upper()
        end = seq_matches[i + 1].start() if i + 1 < len(seq_matches) else len(block)
        opt_text = clean_wrapped_text(block[m.end():end])
        options[letter] = opt_text

    if not stem or not all(k in options and options[k] for k in ("A", "B", "C", "D")):
        return None
    return stem, options


def parse_simulasi_pdf(pdf_path: Path, paket_num: int) -> tuple[dict, list[dict]]:
    """Parse one 'N SIMULASI CPNS 2024.pdf' package."""
    doc = fitz.open(pdf_path)
    full_text = "\n".join(extract_two_col(page, top_margin=15, bottom_margin=20) for page in doc)
    full_text = full_text.replace("\r\n", "\n")

    # Find Pembahasan section
    pemb_match = re.search(r"(?:^|\n)Pembahasan\s*(?:\n|$)", full_text)
    if not pemb_match:
        raise ValueError(f"Bagian Pembahasan tidak ditemukan di {pdf_path.name}")

    q_section = full_text[:pemb_match.start()]
    a_section = full_text[pemb_match.end():]

    raw_questions = split_sequential_items(q_section, start_num=1, max_num=120)
    raw_answers = split_sequential_items(a_section, start_num=1, max_num=120)

    questions: list[dict] = []
    for num in sorted(raw_questions.keys()):
        parsed_q = parse_options_block(raw_questions[num], lowercase_only=True)
        ans_block = raw_answers.get(num, "")
        ans_match = re.search(r"Jawaban\s*:\s*([A-Ea-e])", ans_block)
        if not parsed_q or not ans_match:
            continue

        stem, opts = parsed_q
        correct = ans_match.group(1).upper()
        exp_match = re.search(r"Pembahasan\s*:\s*(.*)", ans_block, flags=re.DOTALL)
        explanation = clean_wrapped_text(exp_match.group(1)) if exp_match else clean_wrapped_text(ans_block)
        if not explanation:
            explanation = f"Jawaban terbaik adalah {correct}."

        if num <= 30:
            cat, subtest = "TWK", "Tes Wawasan Kebangsaan"
        elif num <= 65:
            cat, subtest = "TIU", "Tes Intelegensia Umum"
        else:
            cat, subtest = "TKP", "Tes Karakteristik Pribadi"

        scores = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0}
        if cat == "TKP":
            # Single-key TKP: best option = 5, others = 1..3 fallback or 5/0?
            # Give best option 5, other available options 1 (standard TKP minimum weight so TKP scoring stays 1-5)
            for k in opts:
                scores[k] = 5 if k == correct else 1
        else:
            scores[correct] = 5

        questions.append({
            "question_number": len(questions) + 1,
            "category": cat,
            "subtest": subtest,
            "passage_text": None,
            "question_text": stem,
            "option_a": opts["A"],
            "option_b": opts["B"],
            "option_c": opts["C"],
            "option_d": opts["D"],
            "option_e": opts.get("E"),
            "correct_option": correct,
            "score_a": scores["A"],
            "score_b": scores["B"],
            "score_c": scores["C"],
            "score_d": scores["D"],
            "score_e": scores["E"],
            "explanation": explanation,
        })

    pkg = {
        "slug": f"simulasi-skd-2024-paket-{paket_num}",
        "title": f"Simulasi TryOut SKD 2024 — Paket {paket_num}",
        "category": "SIMULASI",
        "subtest": "TWK • TIU • TKP Lengkap",
        "description": f"Simulasi CAT SKD CPNS paket {paket_num} berisi {len(questions)} soal (TWK, TIU, dan TKP) lengkap dengan kunci jawaban dan pembahasan.",
        "source_file": pdf_path.name,
        "duration_minutes": 100,
    }
    return pkg, questions


def get_pages_text(doc: fitz.Document, start_page_1idx: int, end_page_1idx: int) -> str:
    """Extract two-column text for 1-indexed inclusive page range from BANK SOAL HOTS."""
    parts = []
    for pno in range(start_page_1idx - 1, end_page_1idx):
        txt = extract_two_col(doc[pno], top_margin=24, bottom_margin=55)
        # Remove standalone page numbers and section banners
        cleaned_lines = []
        for ln in txt.split("\n"):
            s = ln.strip()
            if re.fullmatch(r"\d{1,3}", s) and int(s) == pno + 1:
                continue
            if re.match(r"^(TES WAWASAN KEBANGSAAN|TES INTELEGENSI UMUM|TES PEMAHAMAN WACANA|TES SKALA KEMATANGAN PRIBADI|SUBTES\s+[1-7I]+:)", s):
                continue
            cleaned_lines.append(ln)
        parts.append("\n".join(cleaned_lines))
    return "\n".join(parts)


def parse_bank_hots_subtest(
    doc: fitz.Document,
    slug: str,
    title: str,
    category: str,
    subtest: str,
    description: str,
    q_pages: tuple[int, int],
    a_pages: tuple[int, int],
    answer_style: str,
    is_wacana: bool = False,
) -> tuple[dict, list[dict]]:
    """Parse one subtest from BANK SOAL + PEMBAHASAN HOTS SKD CPNS.pdf."""
    q_text = get_pages_text(doc, q_pages[0], q_pages[1])
    a_text = get_pages_text(doc, a_pages[0], a_pages[1])

    # Handle Wacana passages before splitting questions
    passages_by_q: dict[int, str] = {}
    if is_wacana:
        wacana_markers = list(
            re.finditer(
                r"(?:Wacana|Teks)\s+berikut(?:\s+ini)?\s+untuk\s+menjawab\s+soal\s+nomor\s+(\d+)\s*[-–]\s*(\d+)\s*!",
                q_text,
                flags=re.IGNORECASE,
            )
        )
        for idx, wm in enumerate(wacana_markers):
            start_q, end_q = int(wm.group(1)), int(wm.group(2))
            # Passage runs from after marker until the start_q question marker
            next_q_match = re.search(rf"(?:^|\n){start_q}\.\s+", q_text[wm.end():])
            if next_q_match:
                raw_passage = q_text[wm.end(): wm.end() + next_q_match.start()]
                clean_p = clean_wrapped_text(raw_passage)
                for qn in range(start_q, end_q + 1):
                    passages_by_q[qn] = clean_p
        # Strip wacana header + passage blocks that sit between question numbers
        # so they don't bleed into the preceding question's option E
        for wm in reversed(wacana_markers):
            start_q = int(wm.group(1))
            next_q_match = re.search(rf"(?:^|\n){start_q}\.\s+", q_text[wm.end():])
            if next_q_match:
                q_text = q_text[:wm.start()] + "\n" + q_text[wm.end() + next_q_match.start():]

    raw_questions = split_sequential_items(q_text, start_num=1, max_num=60)
    raw_answers = split_sequential_items(a_text, start_num=1, max_num=60)

    questions: list[dict] = []
    for num in sorted(raw_questions.keys()):
        if num > 50:
            continue
        parsed_q = parse_options_block(raw_questions[num], lowercase_only=False)
        ans_block = raw_answers.get(num, "")
        if not parsed_q or not ans_block:
            continue

        stem, opts = parsed_q
        # Fix common PDF typo 'AWABAN:' -> 'JAWABAN:'
        ans_block_norm = re.sub(r"\bAWABAN\s*:", "JAWABAN:", ans_block)

        ans_match = re.search(r"JAWABAN\s*:\s*([A-Ea-e])", ans_block_norm, flags=re.IGNORECASE)
        if not ans_match:
            continue
        correct = ans_match.group(1).upper()

        if answer_style == "head":
            # JAWABAN: X at top, explanation below
            exp = ans_block_norm[ans_match.end():].strip()
            exp = re.sub(r"^Pembahasan\s*:\s*", "", exp, flags=re.IGNORECASE)
        else:
            # Explanation first, Jawaban: X at bottom
            exp = re.sub(r"JAWABAN\s*:\s*[A-Ea-e]\b", "", ans_block_norm, flags=re.IGNORECASE)
            exp = re.sub(r"^(?:Pembahasan|TIPS)\s*:\s*", "", exp.strip(), flags=re.IGNORECASE)
            exp = re.sub(r"\bTIPS\s*:\s*", "", exp)

        explanation = clean_wrapped_text(exp)
        if not explanation:
            explanation = f"Jawaban yang tepat adalah {correct}."

        scores = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0}
        scores[correct] = 5

        questions.append({
            "question_number": len(questions) + 1,
            "category": category,
            "subtest": subtest,
            "passage_text": passages_by_q.get(num),
            "question_text": stem,
            "option_a": opts["A"],
            "option_b": opts["B"],
            "option_c": opts["C"],
            "option_d": opts["D"],
            "option_e": opts.get("E"),
            "correct_option": correct,
            "score_a": scores["A"],
            "score_b": scores["B"],
            "score_c": scores["C"],
            "score_d": scores["D"],
            "score_e": scores["E"],
            "explanation": explanation,
        })

    pkg = {
        "slug": slug,
        "title": title,
        "category": category,
        "subtest": subtest,
        "description": description,
        "source_file": "BANK SOAL + PEMBAHASAN HOTS SKD CPNS.pdf",
        "duration_minutes": max(30, len(questions)),
    }
    return pkg, questions


def parse_bank_hots_tkp(doc: fitz.Document) -> tuple[dict, list[dict]]:
    """Parse TKP (Tes Skala Kematangan Pribadi) with 5-4-3-2-1 scoring table from page 261."""
    q_text = get_pages_text(doc, 123, 133)
    raw_questions = split_sequential_items(q_text, start_num=1, max_num=50)

    # Parse scoring table on page 261 (1-indexed 261 -> idx 260)
    table_text = extract_two_col(doc[260], top_margin=24, bottom_margin=55)
    # Match lines like '1. C E D B A' or '1.\nC\nE\nD\nB\nA'
    score_rows: dict[int, list[str]] = {}
    tokens = re.findall(r"\b(\d{1,2})\.\s*([A-E])\s+([A-E])\s+([A-E])\s+([A-E])\s+([A-E])\b", re.sub(r"\s+", " ", table_text))
    for row in tokens:
        num = int(row[0])
        score_rows[num] = list(row[1:])

    questions: list[dict] = []
    for num in sorted(raw_questions.keys()):
        parsed_q = parse_options_block(raw_questions[num], lowercase_only=False)
        weights_order = score_rows.get(num)
        if not parsed_q or not weights_order or len(weights_order) != 5:
            continue

        stem, opts = parsed_q
        scores = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0}
        for rank_idx, opt_letter in enumerate(weights_order):
            scores[opt_letter] = 5 - rank_idx

        best_opt = weights_order[0]
        explanation = (
            f"Skor skala kematangan pribadi per opsi — "
            f"Poin 5: {weights_order[0]} | Poin 4: {weights_order[1]} | "
            f"Poin 3: {weights_order[2]} | Poin 2: {weights_order[3]} | "
            f"Poin 1: {weights_order[4]}."
        )

        questions.append({
            "question_number": len(questions) + 1,
            "category": "TKP",
            "subtest": "Tes Skala Kematangan Pribadi",
            "passage_text": None,
            "question_text": stem,
            "option_a": opts["A"],
            "option_b": opts["B"],
            "option_c": opts["C"],
            "option_d": opts["D"],
            "option_e": opts.get("E"),
            "correct_option": best_opt,
            "score_a": scores["A"],
            "score_b": scores["B"],
            "score_c": scores["C"],
            "score_d": scores["D"],
            "score_e": scores["E"],
            "explanation": explanation,
        })

    pkg = {
        "slug": "hots-tkp-kematangan-pribadi",
        "title": "HOTS TKP — Tes Skala Kematangan Pribadi",
        "category": "TKP",
        "subtest": "Skala Kematangan Pribadi (Bobot 1–5)",
        "description": "Latihan soal HOTS TKP lengkap dengan sistem penilaian bertingkat poin 1 sampai 5 per pilihan jawaban.",
        "source_file": "BANK SOAL + PEMBAHASAN HOTS SKD CPNS.pdf",
        "duration_minutes": 45,
    }
    return pkg, questions


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        PRAGMA foreign_keys = ON;
        DROP TABLE IF EXISTS attempt_answers;
        DROP TABLE IF EXISTS attempts;
        DROP TABLE IF EXISTS questions;
        DROP TABLE IF EXISTS packages;

        CREATE TABLE packages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('SIMULASI', 'TWK', 'TIU', 'TKP')),
            subtest TEXT NOT NULL,
            description TEXT NOT NULL,
            source_file TEXT NOT NULL,
            duration_minutes INTEGER NOT NULL,
            question_count INTEGER NOT NULL DEFAULT 0,
            passing_grade_twk INTEGER NOT NULL DEFAULT 65,
            passing_grade_tiu INTEGER NOT NULL DEFAULT 80,
            passing_grade_tkp INTEGER NOT NULL DEFAULT 166
        );

        CREATE TABLE questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            package_id INTEGER NOT NULL REFERENCES packages(id) ON DELETE CASCADE,
            question_number INTEGER NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('TWK', 'TIU', 'TKP')),
            subtest TEXT NOT NULL,
            passage_text TEXT,
            question_text TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            option_e TEXT,
            correct_option TEXT NOT NULL CHECK(correct_option IN ('A', 'B', 'C', 'D', 'E')),
            score_a INTEGER NOT NULL DEFAULT 0,
            score_b INTEGER NOT NULL DEFAULT 0,
            score_c INTEGER NOT NULL DEFAULT 0,
            score_d INTEGER NOT NULL DEFAULT 0,
            score_e INTEGER NOT NULL DEFAULT 0,
            explanation TEXT NOT NULL,
            visual_spec TEXT,
            UNIQUE(package_id, question_number)
        );

        CREATE TABLE attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            package_id INTEGER NOT NULL REFERENCES packages(id) ON DELETE CASCADE,
            mode TEXT NOT NULL CHECK(mode IN ('cat', 'learn')),
            started_at TEXT NOT NULL,
            finished_at TEXT NOT NULL,
            duration_seconds INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            answered_count INTEGER NOT NULL,
            correct_count INTEGER NOT NULL,
            twk_score INTEGER NOT NULL DEFAULT 0,
            tiu_score INTEGER NOT NULL DEFAULT 0,
            tkp_score INTEGER NOT NULL DEFAULT 0,
            total_score INTEGER NOT NULL DEFAULT 0,
            max_score INTEGER NOT NULL DEFAULT 0,
            passed_passing_grade INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE attempt_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attempt_id INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
            question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            selected_option TEXT CHECK(selected_option IN ('A', 'B', 'C', 'D', 'E')),
            is_doubtful INTEGER NOT NULL DEFAULT 0,
            is_correct INTEGER NOT NULL DEFAULT 0,
            score_earned INTEGER NOT NULL DEFAULT 0
        );

        CREATE INDEX idx_questions_package ON questions(package_id, question_number);
        CREATE INDEX idx_attempt_answers_attempt ON attempt_answers(attempt_id);
        CREATE INDEX idx_attempts_package ON attempts(package_id);
        """
    )


KEY_CORRECTIONS: dict[tuple[str, int], str] = {
    ("simulasi-skd-2024-paket-1", 36): "C",
    ("simulasi-skd-2024-paket-1", 37): "B",
    ("simulasi-skd-2024-paket-1", 40): "B",
    ("simulasi-skd-2024-paket-2", 46): "A",
    ("simulasi-skd-2024-paket-2", 57): "C",
    ("simulasi-skd-2024-paket-3", 48): "D",
    ("simulasi-skd-2024-paket-4", 38): "C",
    ("simulasi-skd-2024-paket-5", 33): "B",
    ("simulasi-skd-2024-paket-5", 36): "B",
    ("simulasi-skd-2024-paket-6", 33): "A",
    ("simulasi-skd-2024-paket-6", 50): "B",
    ("simulasi-skd-2024-paket-6", 53): "B",
    ("simulasi-skd-2024-paket-6", 55): "B",
    ("simulasi-skd-2024-paket-6", 58): "A",
    ("simulasi-skd-2024-paket-7", 39): "B",
    ("simulasi-skd-2024-paket-7", 45): "D",
    ("simulasi-skd-2024-paket-7", 59): "B",
    ("simulasi-skd-2024-paket-8", 41): "B",
    ("simulasi-skd-2024-paket-8", 53): "B",
    ("simulasi-skd-2024-paket-9", 43): "B",
    ("simulasi-skd-2024-paket-10", 35): "B",
    ("simulasi-skd-2024-paket-10", 51): "D",
    ("simulasi-skd-2024-paket-10", 52): "B",
}

EXPLANATION_CORRECTIONS: dict[tuple[str, int], str] = {
    ("simulasi-skd-2024-paket-1", 37): "Pola berkelompok 3 huruf dengan huruf kedua dan ketiga kembar: (K, L, L), (M, N, N), (O, P, P). Kelompok berikutnya dimulai dengan Q, R, R sehingga dua huruf selanjutnya adalah Q dan R.",
    ("simulasi-skd-2024-paket-5", 33): "Pola berkelompok 3 huruf dengan huruf kedua dan ketiga kembar: (C, D, D), (E, F, F), (G, H, H). Kelompok berikutnya dimulai dengan I, J, J sehingga dua huruf selanjutnya adalah I dan J.",
    ("simulasi-skd-2024-paket-6", 53): "Pola berkelompok 3 huruf dengan huruf kedua dan ketiga kembar: (T, U, U), (V, W, W), (X, Y, Y). Kelompok berikutnya dimulai dengan Z, A, A (berputar setelah Z) sehingga dua huruf selanjutnya adalah Z dan A.",
    ("simulasi-skd-2024-paket-8", 53): "Pola berkelompok 3 huruf dengan huruf kedua dan ketiga kembar: (R, S, S), (T, U, U), (V, W, W). Kelompok berikutnya dimulai dengan X, Y, Y sehingga dua huruf selanjutnya adalah X dan Y.",
}


def insert_package(conn: sqlite3.Connection, pkg: dict, questions: list[dict]) -> None:
    slug = pkg["slug"]
    for q in questions:
        override = KEY_CORRECTIONS.get((slug, q["question_number"]))
        if override and q["category"] != "TKP":
            q["correct_option"] = override
            for letter in ("A", "B", "C", "D", "E"):
                q[f"score_{letter.lower()}"] = 5 if letter == override else 0
        exp_override = EXPLANATION_CORRECTIONS.get((slug, q["question_number"]))
        if exp_override:
            q["explanation"] = exp_override
    if not questions:
        print(f"[SKIP] {pkg['slug']}: 0 soal")
        return
    cur = conn.execute(
        """
        INSERT INTO packages (slug, title, category, subtest, description, source_file, duration_minutes, question_count)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            pkg["slug"],
            pkg["title"],
            pkg["category"],
            pkg["subtest"],
            pkg["description"],
            pkg["source_file"],
            pkg["duration_minutes"],
            len(questions),
        ),
    )
    package_id = cur.lastrowid
    conn.executemany(
        """
        INSERT INTO questions (
            package_id, question_number, category, subtest, passage_text,
            question_text, option_a, option_b, option_c, option_d, option_e,
            correct_option, score_a, score_b, score_c, score_d, score_e, explanation
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                package_id,
                q["question_number"],
                q["category"],
                q["subtest"],
                q["passage_text"],
                q["question_text"],
                q["option_a"],
                q["option_b"],
                q["option_c"],
                q["option_d"],
                q["option_e"],
                q["correct_option"],
                q["score_a"],
                q["score_b"],
                q["score_c"],
                q["score_d"],
                q["score_e"],
                q["explanation"],
            )
            for q in questions
        ],
    )
    print(f"[OK] {pkg['slug']:38s} | {pkg['category']:8s} | {len(questions):3d} soal")


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    # 1. Extract 10 Simulasi TryOut SKD 2024 packages
    sim_dir = DATA_DIR / "Simulasi & TryOut CPNS"
    for i in range(1, 11):
        pdf_path = sim_dir / f"{i} SIMULASI CPNS 2024.pdf"
        if pdf_path.exists():
            pkg, qs = parse_simulasi_pdf(pdf_path, i)
            insert_package(conn, pkg, qs)

    # 2. Extract BANK SOAL + PEMBAHASAN HOTS SKD CPNS.pdf
    hots_path = DATA_DIR / "BANK SOAL + PEMBAHASAN HOTS SKD CPNS.pdf"
    if hots_path.exists():
        doc = fitz.open(hots_path)
        subtests = [
            ("hots-twk-pancasila", "HOTS TWK — Pancasila", "TWK", "Pancasila", "Latihan soal HOTS TWK Subtes Pancasila beserta pembahasan.", (3, 12), (136, 145), "head", False),
            ("hots-twk-sejarah", "HOTS TWK — Sejarah Indonesia", "TWK", "Sejarah Indonesia", "Latihan soal HOTS TWK Subtes Sejarah Indonesia beserta pembahasan.", (12, 19), (145, 153), "head", False),
            ("hots-twk-nkri", "HOTS TWK — NKRI", "TWK", "NKRI", "Latihan soal HOTS TWK Subtes Negara Kesatuan Republik Indonesia.", (19, 27), (153, 161), "head", False),
            ("hots-twk-uud-1945", "HOTS TWK — UUD 1945 & Tata Perundang-Undangan", "TWK", "UUD 1945 & Perundangan", "Latihan soal HOTS TWK Subtes UUD 1945 dan Tata Perundang-Undangan RI.", (27, 35), (161, 169), "head", False),
            ("hots-twk-konstitusi", "HOTS TWK — Konstitusi RI", "TWK", "Konstitusi RI", "Latihan soal HOTS TWK Subtes Konstitusi RI beserta pembahasan.", (35, 45), (170, 179), "head", False),
            ("hots-twk-bhinneka", "HOTS TWK — Bhinneka Tunggal Ika", "TWK", "Bhinneka Tunggal Ika", "Latihan soal HOTS TWK Subtes Bhinneka Tunggal Ika beserta pembahasan.", (45, 55), (179, 187), "head", False),
            ("hots-twk-otonomi-daerah", "HOTS TWK — Otonomi Daerah", "TWK", "Otonomi Daerah", "Latihan soal HOTS TWK Subtes Otonomi Daerah beserta pembahasan.", (55, 63), (187, 197), "head", False),
            ("hots-tiu-sinonim", "HOTS TIU — Sinonim", "TIU", "Sinonim (Persamaan Kata)", "Latihan soal HOTS TIU Subtes Sinonim beserta penjelasan arti kata.", (65, 69), (198, 201), "tail", False),
            ("hots-tiu-antonim", "HOTS TIU — Antonim", "TIU", "Antonim (Lawan Kata)", "Latihan soal HOTS TIU Subtes Antonim beserta penjelasan makna.", (69, 73), (201, 204), "tail", False),
            ("hots-tiu-analogi", "HOTS TIU — Analogi", "TIU", "Analogi (Padanan Kata)", "Latihan soal HOTS TIU Subtes Analogi verbal beserta pembahasan.", (73, 77), (204, 208), "head", False),
            ("hots-tiu-deret-bilangan", "HOTS TIU — Deret Bilangan", "TIU", "Deret Bilangan", "Latihan soal HOTS TIU Subtes Deret Bilangan beserta pola penyelesaian.", (77, 81), (208, 220), "tail", False),
            ("hots-tiu-deret-huruf", "HOTS TIU — Deret Huruf", "TIU", "Deret Huruf", "Latihan soal HOTS TIU Subtes Deret Huruf beserta pola abjad.", (81, 85), (221, 234), "tail", False),
            ("hots-tiu-aritmetika-sosial", "HOTS TIU — Aritmetika Sosial", "TIU", "Aritmetika Sosial", "Latihan soal HOTS TIU Subtes Aritmetika Sosial beserta rumus langkah demi langkah.", (86, 93), (234, 251), "tail", False),
            ("hots-tiu-pemahaman-wacana", "HOTS TIU — Pemahaman Wacana", "TIU", "Pemahaman Wacana", "Latihan soal HOTS TIU Pemahaman Wacana lengkap dengan teks bacaan & pembahasan.", (95, 121), (252, 260), "head", True),
        ]
        for item in subtests:
            pkg, qs = parse_bank_hots_subtest(doc, *item)
            insert_package(conn, pkg, qs)

        pkg_tkp, qs_tkp = parse_bank_hots_tkp(doc)
        insert_package(conn, pkg_tkp, qs_tkp)

    conn.commit()
    total_pkgs = conn.execute("SELECT COUNT(*) FROM packages").fetchone()[0]
    total_qs = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    print(f"\nTOTAL: {total_pkgs} paket, {total_qs} soal tersimpan di {DB_PATH}")
    conn.close()


if __name__ == "__main__":
    main()
