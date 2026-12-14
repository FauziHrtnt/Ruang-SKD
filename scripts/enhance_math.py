"""
Enhance all math & series TIU questions in data/cpns.db:
1. Verify/correct demonstrable PDF key errors across Simulasi 1-10.
2. Format clear, readable step-by-step Indonesian calculations (Diketahui / Langkah / Kesimpulan).
3. Fix scrambled PDF math typography (e.g. '250C' -> '25°C', mangled equation dumps).
4. Attach deterministic JSON `visual_spec` for interactive SVG illustrations in the web UI.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from fractions import Fraction
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "cpns.db"


def fmt_num(val: float | int | Fraction) -> str:
    if isinstance(val, Fraction):
        if val.denominator == 1:
            return str(val.numerator)
        val = float(val)
    if isinstance(val, int) or (isinstance(val, float) and val.is_integer()):
        return str(int(round(val)))
    s = f"{val:.4f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def fmt_rp(val: float | int) -> str:
    return f"Rp {int(round(val)):,}".replace(",", ".")


def parse_id_num(s: str) -> float:
    cleaned = s.strip().replace(" ", "")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
    else:
        cleaned = cleaned.replace(",", ".")
    return float(cleaned)


def match_numeric_option(opts: dict[str, str], target: float, unit_hint: str = "") -> str | None:
    best_matches = []
    for k, raw in opts.items():
        if not raw:
            continue
        m = re.search(r"[-+]?\d[\d.,]*", raw.replace("–", "-"))
        if not m:
            continue
        try:
            v = parse_id_num(m.group(0))
        except ValueError:
            continue
        if abs(v - target) <= max(0.05, abs(target) * 0.005):
            best_matches.append(k)
    if len(best_matches) == 1:
        return best_matches[0]
    return None


def update_key_if_unique(
    opts: dict[str, str],
    target: float,
    current_key: str,
) -> str:
    found = match_numeric_option(opts, target)
    if found and found != current_key:
        return found
    return current_key


def parse_series_tokens(text: str) -> list[str]:
    cleaned = text.strip().replace("…", "...").replace("–", "-")
    if cleaned.endswith(".") and not cleaned.endswith("..."):
        cleaned = cleaned[:-1]
    if "," not in cleaned and "-" in cleaned:
        parts = [p.strip() for p in cleaned.split("-") if p.strip()]
    else:
        parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    return parts


def parse_float_or_none(tok: str) -> float | None:
    if "..." in tok or ".." in tok:
        return None
    try:
        return float(tok.replace(",", "."))
    except ValueError:
        return None


def split_answer_values(ans_text: str) -> list[str]:
    if not ans_text:
        return []
    cleaned = ans_text.replace("dan", ",").replace("-", ",").replace("–", ",")
    # Wait: keep negative signs like -1 intact if formatted as "90 dan -1"
    if "dan" in ans_text:
        return [p.strip() for p in ans_text.split("dan") if p.strip()]
    if "," in ans_text:
        return [p.strip() for p in ans_text.split(",") if p.strip()]
    if re.search(r"\d-\d", ans_text):
        return [p.strip() for p in ans_text.split("-") if p.strip()]
    return [ans_text.strip()]


def build_number_series_spec(
    qid: int,
    slug: str,
    qnum: int,
    qtext: str,
    opts: dict[str, str],
    corr: str,
    exp: str,
) -> tuple[str, str, dict | None]:
    tokens = parse_series_tokens(qtext)
    nums = [parse_float_or_none(t) for t in tokens]

    # Grouped incremental series e.g. 8-9-10-8-9-10-11-8-9-10-11-12-...-...
    m_grp = re.match(
        r"^(\d+)-(\d+)-(\d+)-\1-\2-\3-(\d+)-\1-\2-\3-\4-(\d+)-\.\.\.-\.\.\.$",
        qtext.strip().replace("–", "-"),
    )
    if m_grp:
        a, b, c, d, e = m_grp.group(1), m_grp.group(2), m_grp.group(3), m_grp.group(4), m_grp.group(5)
        start_next = f"{a}-{b}"
        next_seq = f"{int(e)+1}-{int(e)+2}"
        # Prefer start_next if it exists in options (like Paket 10 #40: 5-6), else next_seq if present
        new_key = corr
        found_start = [k for k, v in opts.items() if v.strip() == start_next]
        found_seq = [k for k, v in opts.items() if v.strip() == next_seq]
        if len(found_start) == 1:
            new_key = found_start[0]
            conclusion = f"Setelah {e}, kelompok ke-4 dimulai kembali dari angka awal yaitu {a} dan {b} ({a}-{b}, opsi {new_key})."
            targets = [a, b]
        elif len(found_seq) == 1:
            new_key = found_seq[0]
            conclusion = (
                f"Secara pola kelompok bertingkat, setelah {e} seharusnya dimulai kembali dari {a} dan {b}. "
                f"Namun karena pada pilihan A–E tidak tersedia {a}-{b}, maka lanjutan berurutan setelah {e} adalah {next_seq} (opsi {new_key})."
            )
            targets = [str(int(e) + 1), str(int(e) + 2)]
        else:
            conclusion = f"Lanjutan yang tercatat adalah opsi {corr} ({opts.get(corr, '')})."
            targets = split_answer_values(opts.get(corr, ""))

        new_exp = (
            f"Pola Deret Kelompok Bertingkat:\n"
            f"• Kelompok 1: {a}, {b}, {c} (3 angka)\n"
            f"• Kelompok 2: {a}, {b}, {c}, {d} (4 angka)\n"
            f"• Kelompok 3: {a}, {b}, {c}, {d}, {e} (5 angka)\n\n"
            f"Kesimpulan:\n{conclusion}"
        )
        spec = {
            "type": "series_groups",
            "title": "Ilustrasi Pola Kelompok Bertingkat",
            "groups": [
                {"label": "Kelompok 1", "items": [a, b, c]},
                {"label": "Kelompok 2", "items": [a, b, c, d]},
                {"label": "Kelompok 3", "items": [a, b, c, d, e]},
                {"label": "Kelompok 4 / Lanjutan", "items": targets, "isTarget": True},
            ],
            "note": conclusion,
        }
        return new_key, new_exp, spec

    # Alternating pattern with missing middle slots like "3, 6, ..., ..., 12, 14, 24, 16, 48, 18."
    if len(nums) == 10 and nums[2] is None and nums[3] is None and all(x is not None for x in (nums[0], nums[1], nums[4], nums[5], nums[6], nums[7], nums[8], nums[9])):
        n0, n1, n4, n5, n6, n7, n8, n9 = nums[0], nums[1], nums[4], nums[5], nums[6], nums[7], nums[8], nums[9]
        # Check odd indices (0, 2, 4, 6, 8): n0 * 2 = t2, t2 * 2 = n4, n4 * 2 = n6, n6 * 2 = n8
        if n0 * 4 == n4 and n4 * 2 == n6 and n6 * 2 == n8:
            t2 = n0 * 2
            d_even = n7 - n5
            if abs((n9 - n7) - d_even) < 0.01 or n1 + 2 * d_even == n5:
                t3 = n5 - d_even if n5 - d_even != n1 else n1 + d_even
                # Fallback check with options
                ans_text = opts.get(corr, "")
                filled = [fmt_num(n0), fmt_num(n1), fmt_num(t2), fmt_num(n1 + (n5 - n1) / 2 if abs((n5 - n1) - 2 * d_even) < 0.1 else (n5 + n1) / 2), fmt_num(n4), fmt_num(n5), fmt_num(n6), fmt_num(n7), fmt_num(n8), fmt_num(n9)]
                t3_val = (n1 + n5) / 2 if abs((n5 - n1) / 2 - (n7 - n5)) < 1 else (n5 - (n7 - n5))
                cand_str = f"{fmt_num(t2)}, {fmt_num(t3_val)}"
                filled[3] = fmt_num(t3_val)
                arcs = []
                for idx in (0, 2, 4, 6):
                    arcs.append({"from": idx, "to": idx + 2, "label": "×2", "lane": "top"})
                for idx in (1, 3, 5, 7):
                    step = parse_float_or_none(filled[idx + 2]) - parse_float_or_none(filled[idx])
                    lbl = f"+{fmt_num(step)}" if step >= 0 else fmt_num(step)
                    arcs.append({"from": idx, "to": idx + 2, "label": lbl, "lane": "bottom"})
                new_exp = (
                    f"Pola Dua Larik Berselang-seling:\n"
                    f"1. Larik Ganjil (posisi 1, 3, 5, 7, 9) dikali 2: {fmt_num(n0)} → {fmt_num(t2)} → {fmt_num(n4)} → {fmt_num(n6)} → {fmt_num(n8)}.\n"
                    f"2. Larik Genap (posisi 2, 4, 6, 8, 10): {fmt_num(n1)} → {filled[3]} → {fmt_num(n5)} → {fmt_num(n7)} → {fmt_num(n9)}.\n\n"
                    f"Kesimpulan:\nDua angka pengisi titik-titik adalah {fmt_num(t2)} dan {filled[3]}."
                )
                spec = {
                    "type": "series_arcs",
                    "title": "Ilustrasi Pola 2 Larik Berselang-seling",
                    "nodes": filled,
                    "targets": [2, 3],
                    "arcs": arcs,
                }
                return corr, new_exp, spec

    # Standard complete prefix before '...' (either middle hole or trailing blanks)
    missing_idxs = [i for i, v in enumerate(nums) if v is None]
    known_prefix = []
    for v in nums:
        if v is None:
            break
        known_prefix.append(v)

    if len(known_prefix) >= 3:
        # Try inferring rule on known_prefix
        diffs = [known_prefix[i + 1] - known_prefix[i] for i in range(len(known_prefix) - 1)]
        ratios = [known_prefix[i + 1] / known_prefix[i] if known_prefix[i] != 0 else None for i in range(len(known_prefix) - 1)]

        def build_full_nodes(pred_targets: list[float]) -> tuple[list[str], list[int]]:
            out = []
            t_idxs = []
            ti = 0
            for i, v in enumerate(nums):
                if v is None:
                    val = pred_targets[ti] if ti < len(pred_targets) else 0
                    out.append(fmt_num(val))
                    t_idxs.append(i)
                    ti += 1
                else:
                    out.append(fmt_num(v))
            return out, t_idxs

        # Case 1: Constant arithmetic difference
        if all(abs(d - diffs[0]) < 1e-6 for d in diffs):
            d = diffs[0]
            lbl = f"+{fmt_num(d)}" if d >= 0 else fmt_num(d)
            preds = []
            cur_v = known_prefix[-1]
            for i in range(len(known_prefix), len(nums)):
                if nums[i] is None:
                    cur_v += d
                    preds.append(cur_v)
                else:
                    cur_v = nums[i]
            nodes, t_idxs = build_full_nodes(preds)
            new_key = update_key_if_unique(opts, preds[0], corr) if len(preds) == 1 else corr
            if len(preds) > 1:
                ans_joined = ", ".join(fmt_num(p) for p in preds)
                for k, v in opts.items():
                    vs = [parse_float_or_none(x) for x in split_answer_values(v)]
                    if len(vs) == len(preds) and all(a is not None and abs(a - b) < 1e-4 for a, b in zip(vs, preds)):
                        new_key = k
                        break
            arcs = [{"from": i, "to": i + 1, "label": lbl, "lane": "top"} for i in range(len(nodes) - 1)]
            new_exp = (
                f"Pola Aritmetika Tetap ({lbl} setiap langkah):\n"
                f"• Selisih antar suku berurutan konstan yaitu {lbl}.\n"
                f"• Lanjutan suku: {', '.join(fmt_num(p) for p in preds)}.\n\n"
                f"Kesimpulan:\nNilai yang dicari adalah {', '.join(fmt_num(p) for p in preds)} (opsi {new_key})."
            )
            return new_key, new_exp, {
                "type": "series_arcs",
                "title": f"Ilustrasi Lompatan Deret ({lbl})",
                "nodes": nodes,
                "targets": t_idxs,
                "arcs": arcs,
            }

        # Case 2: Constant geometric ratio (×r or ÷k)
        if all(r is not None and abs(r - ratios[0]) < 1e-4 for r in ratios):
            r = ratios[0]
            if r >= 1:
                lbl = f"×{fmt_num(r)}"
            else:
                inv = 1 / r
                lbl = f"÷{fmt_num(inv)}" if abs(inv - round(inv)) < 1e-3 else f"×{fmt_num(r)}"
            preds = []
            cur_v = known_prefix[-1]
            for i in range(len(known_prefix), len(nums)):
                if nums[i] is None:
                    cur_v = cur_v * r
                    preds.append(cur_v)
                else:
                    cur_v = nums[i]
            nodes, t_idxs = build_full_nodes(preds)
            new_key = corr
            if len(preds) == 1:
                new_key = update_key_if_unique(opts, preds[0], corr)
            else:
                for k, v in opts.items():
                    vs = [parse_float_or_none(x) for x in split_answer_values(v)]
                    if len(vs) == len(preds) and all(a is not None and abs(a - b) < 0.05 for a, b in zip(vs, preds)):
                        new_key = k
                        break
            arcs = [{"from": i, "to": i + 1, "label": lbl, "lane": "top"} for i in range(len(nodes) - 1)]
            new_exp = (
                f"Pola Geometri Tetap ({lbl} setiap langkah):\n"
                f"• Setiap suku diperoleh dengan mengoperasikan suku sebelumnya dengan {lbl}.\n"
                f"• Hasil perhitungan lanjutan: {', '.join(fmt_num(p) for p in preds)}.\n\n"
                f"Kesimpulan:\nJawaban yang tepat adalah {', '.join(fmt_num(p) for p in preds)} (opsi {new_key})."
            )
            return new_key, new_exp, {
                "type": "series_arcs",
                "title": f"Ilustrasi Deret Geometri ({lbl})",
                "nodes": nodes,
                "targets": t_idxs,
                "arcs": arcs,
            }

        # Case 3: Fibonacci (a[i] = a[i-1] + a[i-2])
        if len(known_prefix) >= 4 and all(abs(known_prefix[i] - (known_prefix[i - 1] + known_prefix[i - 2])) < 1e-4 for i in range(2, len(known_prefix))):
            seq = list(known_prefix)
            preds = []
            for i in range(len(known_prefix), len(nums)):
                nxt = seq[-1] + seq[-2]
                seq.append(nxt if nums[i] is None else nums[i])
                if nums[i] is None:
                    preds.append(nxt)
            nodes, t_idxs = build_full_nodes(preds)
            new_key = corr
            if len(preds) == 1:
                new_key = update_key_if_unique(opts, preds[0], corr)
            else:
                for k, v in opts.items():
                    vs = [parse_float_or_none(x) for x in split_answer_values(v)]
                    if len(vs) == len(preds) and all(a is not None and abs(a - b) < 1e-4 for a, b in zip(vs, preds)):
                        new_key = k
                        break
            arcs = [{"from": i - 1, "to": i + 1, "label": f"+{fmt_num(parse_float_or_none(nodes[i]))}", "lane": "top" if i % 2 == 1 else "bottom"} for i in range(1, len(nodes) - 1)]
            lines = [f"• {fmt_num(seq[i-2])} + {fmt_num(seq[i-1])} = {fmt_num(seq[i])}" for i in range(len(known_prefix), len(seq))]
            new_exp = (
                "Pola Fibonacci (tiap suku = jumlah 2 suku sebelumnya):\n"
                + "\n".join(lines)
                + f"\n\nKesimpulan:\nAngka lanjutan adalah {', '.join(fmt_num(p) for p in preds)} (opsi {new_key})."
            )
            return new_key, new_exp, {
                "type": "series_arcs",
                "title": "Ilustrasi Pola Fibonacci (Penjumlahan 2 Suku Sebelumnya)",
                "nodes": nodes,
                "targets": t_idxs,
                "arcs": arcs,
            }

        # Case 4: Second-order arithmetic (diffs change linearly by k, e.g. +2, +4, +6 or -2, -4, -6)
        if len(diffs) >= 3:
            d2 = [diffs[i + 1] - diffs[i] for i in range(len(diffs) - 1)]
            if all(abs(x - d2[0]) < 1e-4 for x in d2):
                step_inc = d2[0]
                cur_d = diffs[-1]
                cur_v = known_prefix[-1]
                all_diffs = list(diffs)
                preds = []
                for i in range(len(known_prefix), len(nums)):
                    cur_d += step_inc
                    all_diffs.append(cur_d)
                    cur_v += cur_d
                    if nums[i] is None:
                        preds.append(cur_v)
                    else:
                        cur_v = nums[i]
                nodes, t_idxs = build_full_nodes(preds)
                new_key = corr
                if len(preds) == 1:
                    new_key = update_key_if_unique(opts, preds[0], corr)
                else:
                    for k, v in opts.items():
                        vs = [parse_float_or_none(x) for x in split_answer_values(v)]
                        if len(vs) == len(preds) and all(a is not None and abs(a - b) < 1e-4 for a, b in zip(vs, preds)):
                            new_key = k
                            break
                arcs = [{"from": i, "to": i + 1, "label": (f"+{fmt_num(d)}" if d >= 0 else fmt_num(d)), "lane": "top"} for i, d in enumerate(all_diffs)]
                inc_txt = f"+{fmt_num(step_inc)}" if step_inc >= 0 else fmt_num(step_inc)
                new_exp = (
                    f"Pola Beda Bertingkat (selisih selalu berubah {inc_txt}):\n"
                    f"• Selisih awal: {', '.join(('+' + fmt_num(d) if d >= 0 else fmt_num(d)) for d in diffs)}\n"
                    f"• Selisih berikutnya berturut-turut: {', '.join(('+' + fmt_num(d) if d >= 0 else fmt_num(d)) for d in all_diffs[len(diffs):])}\n\n"
                    f"Kesimpulan:\nNilai lanjutan adalah {', '.join(fmt_num(p) for p in preds)} (opsi {new_key})."
                )
                return new_key, new_exp, {
                    "type": "series_arcs",
                    "title": f"Ilustrasi Deret Beda Bertingkat (perubahan {inc_txt})",
                    "nodes": nodes,
                    "targets": t_idxs,
                    "arcs": arcs,
                }

        # Case 5: Squares n^2
        roots = [math.sqrt(x) if x >= 0 else -1 for x in known_prefix]
        if all(abs(r - round(r)) < 1e-4 for r in roots):
            r_ints = [round(r) for r in roots]
            r_diffs = [r_ints[i + 1] - r_ints[i] for i in range(len(r_ints) - 1)]
            if all(d == r_diffs[0] for d in r_diffs):
                rd = r_diffs[0]
                cur_r = r_ints[-1]
                preds = []
                all_nodes = [f"{r}²={fmt_num(x)}" for r, x in zip(r_ints, known_prefix)]
                t_idxs = []
                for i in range(len(known_prefix), len(nums)):
                    cur_r += rd
                    val = cur_r * cur_r
                    if nums[i] is None:
                        preds.append(val)
                        t_idxs.append(len(all_nodes))
                        all_nodes.append(f"{cur_r}²={val}")
                    else:
                        all_nodes.append(f"{cur_r}²={fmt_num(nums[i])}")
                new_key = corr
                for k, v in opts.items():
                    vs = [parse_float_or_none(x) for x in split_answer_values(v)]
                    if len(vs) == len(preds) and all(a is not None and abs(a - b) < 1e-4 for a, b in zip(vs, preds)):
                        new_key = k
                        break
                arcs = [{"from": i, "to": i + 1, "label": f"n{'+' if rd>0 else ''}{rd}", "lane": "top"} for i in range(len(all_nodes) - 1)]
                new_exp = (
                    f"Pola Bilangan Kuadrat (n² dengan n berubah {'+' if rd>0 else ''}{rd}):\n"
                    f"• Barisan akar kuadrat: {', '.join(str(r) for r in r_ints)}\n"
                    f"• Suku berikutnya: {', '.join(f'{r}² = {int(v)}' for r, v in zip(range(r_ints[-1]+rd, r_ints[-1]+rd*(len(preds)+1), rd), preds))}.\n\n"
                    f"Kesimpulan:\nJawaban yang tepat adalah {', '.join(fmt_num(p) for p in preds)} (opsi {new_key})."
                )
                return new_key, new_exp, {
                    "type": "series_arcs",
                    "title": "Ilustrasi Pola Bilangan Kuadrat",
                    "nodes": all_nodes,
                    "targets": t_idxs,
                    "arcs": arcs,
                }

        # Case 6: Two-lane alternating arithmetic or geometric (even vs odd)
        if len(known_prefix) >= 6:
            odd_vals = known_prefix[0::2]
            even_vals = known_prefix[1::2]
            odd_diffs = [odd_vals[i + 1] - odd_vals[i] for i in range(len(odd_vals) - 1)]
            even_diffs = [even_vals[i + 1] - even_vals[i] for i in range(len(even_vals) - 1)]
            odd_rats = [odd_vals[i + 1] / odd_vals[i] if odd_vals[i] != 0 else None for i in range(len(odd_vals) - 1)]
            even_rats = [even_vals[i + 1] / even_vals[i] if even_vals[i] != 0 else None for i in range(len(even_vals) - 1)]

            odd_arith = all(abs(d - odd_diffs[0]) < 1e-4 for d in odd_diffs)
            even_arith = all(abs(d - even_diffs[0]) < 1e-4 for d in even_diffs)
            odd_geom = all(r is not None and abs(r - odd_rats[0]) < 1e-4 for r in odd_rats)
            even_geom = all(r is not None and abs(r - even_rats[0]) < 1e-4 for r in even_rats)

            if (odd_arith or odd_geom) and (even_arith or even_geom):
                preds = []
                o_seq = list(odd_vals)
                e_seq = list(even_vals)
                for i in range(len(known_prefix), len(nums)):
                    if i % 2 == 0:
                        nxt = (o_seq[-1] + odd_diffs[0]) if odd_arith else (o_seq[-1] * odd_rats[0])
                        o_seq.append(nxt)
                    else:
                        nxt = (e_seq[-1] + even_diffs[0]) if even_arith else (e_seq[-1] * even_rats[0])
                        e_seq.append(nxt)
                    if nums[i] is None:
                        preds.append(nxt)
                nodes, t_idxs = build_full_nodes(preds)
                new_key = corr
                if len(preds) == 1:
                    new_key = update_key_if_unique(opts, preds[0], corr)
                else:
                    for k, v in opts.items():
                        vs = [parse_float_or_none(x) for x in split_answer_values(v)]
                        if len(vs) == len(preds) and all(a is not None and abs(a - b) < 0.05 for a, b in zip(vs, preds)):
                            new_key = k
                            break
                o_lbl = (f"+{fmt_num(odd_diffs[0])}" if odd_diffs[0] >= 0 else fmt_num(odd_diffs[0])) if odd_arith else f"×{fmt_num(odd_rats[0])}"
                e_lbl = (f"+{fmt_num(even_diffs[0])}" if even_diffs[0] >= 0 else fmt_num(even_diffs[0])) if even_arith else (f"÷{fmt_num(1/even_rats[0])}" if even_rats[0] < 1 and abs(1/even_rats[0] - round(1/even_rats[0])) < 1e-3 else f"×{fmt_num(even_rats[0])}")
                arcs = []
                for i in range(0, len(nodes) - 2, 2):
                    arcs.append({"from": i, "to": i + 2, "label": o_lbl, "lane": "top"})
                for i in range(1, len(nodes) - 2, 2):
                    arcs.append({"from": i, "to": i + 2, "label": e_lbl, "lane": "bottom"})
                new_exp = (
                    f"Pola Dua Larik Berselang-seling:\n"
                    f"1. Larik Posisi Ganjil (merah/biru atas) berpola {o_lbl}: {', '.join(fmt_num(x) for x in o_seq)}.\n"
                    f"2. Larik Posisi Genap (hijau bawah) berpola {e_lbl}: {', '.join(fmt_num(x) for x in e_seq)}.\n\n"
                    f"Kesimpulan:\nNilai lanjutan adalah {', '.join(fmt_num(p) for p in preds)} (opsi {new_key})."
                )
                return new_key, new_exp, {
                    "type": "series_arcs",
                    "title": "Ilustrasi Pola Dua Larik (Ganjil Atas · Genap Bawah)",
                    "nodes": nodes,
                    "targets": t_idxs,
                    "arcs": arcs,
                }

        # Case 7: Sequential division (÷2, ÷3, ÷4, ÷5, ...)
        inv_rats = [known_prefix[i] / known_prefix[i + 1] if known_prefix[i + 1] != 0 else None for i in range(len(known_prefix) - 1)]
        if all(ir is not None and abs(ir - round(ir)) < 1e-4 for ir in inv_rats):
            ir_ints = [round(ir) for ir in inv_rats]
            ir_diffs = [ir_ints[i + 1] - ir_ints[i] for i in range(len(ir_ints) - 1)]
            if all(d == 1 for d in ir_diffs):
                next_div = ir_ints[-1] + 1
                pred = known_prefix[-1] / next_div
                found = match_numeric_option(opts, pred)
                if found:
                    nodes, t_idxs = build_full_nodes([pred])
                    arcs = [{"from": i, "to": i + 1, "label": f"÷{d}", "lane": "top"} for i, d in enumerate(ir_ints + [next_div])]
                    new_exp = (
                        f"Pola Pembagian Berturut-turut ({', '.join(f'÷{d}' for d in ir_ints + [next_div])}):\n"
                        + "\n".join(f"• {fmt_num(known_prefix[i])} ÷ {ir_ints[i]} = {fmt_num(known_prefix[i+1])}" for i in range(len(ir_ints)))
                        + f"\n• {fmt_num(known_prefix[-1])} ÷ {next_div} = {fmt_num(pred)}\n\n"
                        + f"Kesimpulan:\nAngka berikutnya adalah {fmt_num(pred)} (opsi {found})."
                    )
                    return found, new_exp, {
                        "type": "series_arcs",
                        "title": "Ilustrasi Pembagian Beruntun",
                        "nodes": nodes,
                        "targets": t_idxs,
                        "arcs": arcs,
                    }

    # Generic fallback for all remaining number series (including HOTS series)
    ans_vals = split_answer_values(opts.get(corr, ""))
    all_nodes = []
    t_idxs = []
    ai = 0
    for i, t in enumerate(tokens):
        if "..." in t or ".." in t:
            val = ans_vals[ai] if ai < len(ans_vals) else "?"
            t_idxs.append(i)
            all_nodes.append(val)
            ai += 1
        else:
            all_nodes.append(t.rstrip("."))

    arcs = []
    # Also try extracting consecutive step labels if known_prefix >= 2
    if len(all_nodes) <= 12:
        for i in range(len(all_nodes) - 1):
            v1 = parse_float_or_none(all_nodes[i])
            v2 = parse_float_or_none(all_nodes[i + 1])
            if v1 is not None and v2 is not None and i in t_idxs or (i + 1) in t_idxs or len(all_nodes) <= 8:
                if v1 is not None and v2 is not None:
                    diff = v2 - v1
                    arcs.append({"from": i, "to": i + 1, "label": (f"+{fmt_num(diff)}" if diff >= 0 else fmt_num(diff)), "lane": "top"})

    clean_exp = exp.strip()
    clean_exp = re.sub(r"dapat ditentukan sebagai berikut:\s*Jadi,", "memiliki pola langkah pada ilustrasi di bawah. Jadi,", clean_exp)
    if "Kesimpulan:" not in clean_exp:
        clean_exp = f"Analisis Pola Deret:\n{clean_exp}\n\nKesimpulan:\nOpsi yang sesuai adalah {corr} ({opts.get(corr, '')})."

    return corr, clean_exp, {
        "type": "series_arcs",
        "title": "Ilustrasi Pola Deret Bilangan",
        "nodes": all_nodes,
        "targets": t_idxs,
        "arcs": arcs,
    }


def build_letter_series_spec(
    qtext: str,
    opts: dict[str, str],
    corr: str,
    exp: str,
) -> tuple[str, str, dict]:
    cleaned = qtext.strip().replace("…", "...")
    if cleaned.endswith(".") and not cleaned.endswith("..."):
        cleaned = cleaned[:-1]
    tokens = [t.strip() for t in cleaned.split(",") if t.strip()]
    ans_parts = split_answer_values(opts.get(corr, ""))
    nodes = []
    t_idxs = []
    ai = 0
    for i, t in enumerate(tokens):
        if "..." in t or ".." in t:
            val = ans_parts[ai] if ai < len(ans_parts) else "?"
            nodes.append(val)
            t_idxs.append(i)
            ai += 1
        else:
            nodes.append(t.rstrip("."))

    # Also detect consecutive-group triplets like (K, L, L), (M, N, N), (O, P, P)
    if "berkelompok 3 huruf" in exp:
        groups = []
        for idx in range(0, len(nodes), 3):
            chunk = nodes[idx:idx + 3]
            is_target = any((idx + j) in t_idxs for j in range(len(chunk)))
            groups.append({
                "label": f"Kelompok {idx // 3 + 1}",
                "items": chunk,
                "isTarget": is_target,
            })
        return corr, exp.strip(), {
            "type": "series_groups",
            "title": "Ilustrasi Pola Kelompok 3 Huruf",
            "groups": groups,
            "note": f"Jawaban tepat adalah {opts.get(corr, corr)} (opsi {corr}).",
        }

    # Compute alphabet positions & step arcs when single letters
    arcs = []
    for i in range(len(nodes) - 1):
        a, b = nodes[i], nodes[i + 1]
        if len(a) == 1 and len(b) == 1 and "A" <= a <= "Z" and "A" <= b <= "Z":
            diff = ord(b) - ord(a)
            if diff < -12:
                diff += 26
            elif diff > 12:
                diff -= 26
            lbl = "tetap" if diff == 0 else (f"+{diff}" if diff > 0 else str(diff))
            arcs.append({"from": i, "to": i + 1, "label": lbl, "lane": "top"})

    clean_exp = re.sub(r"\s*Urutan deret huruf:", "\nUrutan deret huruf:", exp.strip())
    clean_exp = re.sub(r"\s*Polanya:", "\n\nPola Penjelasan:\n", clean_exp)
    return corr, clean_exp, {
        "type": "series_arcs",
        "title": "Ilustrasi Lompatan Abjad",
        "nodes": nodes,
        "targets": t_idxs,
        "arcs": arcs,
    }


def enhance_simulasi_word_math(
    qid: int,
    slug: str,
    qnum: int,
    qt: str,
    opts: dict[str, str],
    corr: str,
    exp: str,
) -> tuple[str, str, dict | None] | None:
    # 1. Bakso / pembagian langsung
    m_bakso = re.search(r"sebanyak\s+(\d+)\s+mangkuk bakso.*?membawa\s+(\d+)\s+mangkuk", qt)
    if m_bakso:
        total, cap = int(m_bakso.group(1)), int(m_bakso.group(2))
        ans = math.ceil(total / cap)
        new_key = update_key_if_unique(opts, ans, corr)
        new_exp = (
            f"Diketahui:\n"
            f"• Total pesanan = {total} mangkuk\n"
            f"• Kapasitas per pengantaran = {cap} mangkuk\n\n"
            f"Langkah Perhitungan:\n"
            f"Jumlah pengantaran = {total} ÷ {cap} = {ans} kali.\n\n"
            f"Kesimpulan:\nPenjual harus mengantar sebanyak {ans} kali (opsi {new_key})."
        )
        spec = {
            "type": "proportion_bars",
            "title": f"Ilustrasi Pembagian {total} Mangkuk ({cap} per Trip)",
            "items": [
                {"label": f"Trip {i+1}", "value": f"{cap} mangkuk", "pct": round(100 / ans)}
                for i in range(min(ans, 8))
            ],
            "summary": f"Total {ans} kali pengantaran × {cap} mangkuk = {total} mangkuk",
        }
        return new_key, new_exp, spec

    # 2. Skala Foto (kecil 1:S1, lalu diperbesar S2:1)
    m_skala = re.search(
        r"tinggi(?:nya)?\s+(\d+(?:[.,]\d+)?)\s*(meter|m|cm).*?skala\s+1\s*:\s*(\d+).*?skala\s+(\d+)\s*:\s*1",
        qt,
        re.I,
    )
    if m_skala:
        h_raw = parse_id_num(m_skala.group(1))
        unit = m_skala.group(2).lower()
        s1, s2 = int(m_skala.group(3)), int(m_skala.group(4))
        h_cm = h_raw * 100 if unit in ("meter", "m") else h_raw
        h_small_cm = h_cm / s1
        h_final_cm = h_small_cm * s2
        new_key = update_key_if_unique(opts, h_final_cm, corr)
        new_exp = (
            f"Diketahui:\n"
            f"• Tinggi sebenarnya = {fmt_num(h_raw)} {unit} = {fmt_num(h_cm)} cm\n"
            f"• Skala foto pertama = 1 : {s1}\n"
            f"• Skala perbesaran kedua = {s2} : 1\n\n"
            f"Langkah Perhitungan:\n"
            f"1. Tinggi di foto pertama = {fmt_num(h_cm)} cm ÷ {s1} = {fmt_num(h_small_cm)} cm\n"
            f"2. Tinggi setelah diperbesar = {fmt_num(h_small_cm)} cm × {s2} = {fmt_num(h_final_cm)} cm\n\n"
            f"Kesimpulan:\nTinggi objek pada foto terakhir adalah {fmt_num(h_final_cm)} cm (opsi {new_key})."
        )
        spec = {
            "type": "scale_stages",
            "title": "Ilustrasi Perubahan Skala Foto",
            "stages": [
                {"label": "Tinggi Asli", "value": f"{fmt_num(h_raw)} {unit} ({fmt_num(h_cm)} cm)", "ratio": 1.0},
                {"label": f"Foto 1 (1:{s1})", "value": f"{fmt_num(h_small_cm)} cm", "ratio": 0.25},
                {"label": f"Perbesaran ({s2}:1)", "value": f"{fmt_num(h_final_cm)} cm", "ratio": 0.65, "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 3. Persegi panjang (luas awal, panjang +a%, lebar -b%)
    m_rect = re.search(
        r"luas\s+(\d+)\s*cm.*?panjangnya\s+(bertambah|berkurang)\s+(\d+)%.*?lebarnya\s+(bertambah|berkurang)\s+(\d+)%",
        qt,
        re.I,
    )
    if m_rect:
        luas0 = int(m_rect.group(1))
        dp = int(m_rect.group(3)) * (1 if m_rect.group(2).lower() == "bertambah" else -1)
        dl = int(m_rect.group(5)) * (1 if m_rect.group(4).lower() == "bertambah" else -1)
        fp = 1 + dp / 100
        fl = 1 + dl / 100
        luas1 = luas0 * fp * fl
        new_key = update_key_if_unique(opts, luas1, corr)
        new_exp = (
            f"Diketahui:\n"
            f"• Luas awal (p × l) = {luas0} cm²\n"
            f"• Perubahan panjang = {'+' if dp>=0 else ''}{dp}% → faktor {fmt_num(fp)}\n"
            f"• Perubahan lebar = {'+' if dl>=0 else ''}{dl}% → faktor {fmt_num(fl)}\n\n"
            f"Langkah Perhitungan:\n"
            f"1. Luas baru = ({fmt_num(fp)} × p) × ({fmt_num(fl)} × l)\n"
            f"2. Luas baru = {fmt_num(fp * fl)} × {luas0} = {fmt_num(luas1)} cm²\n\n"
            f"Kesimpulan:\nLuas persegi panjang setelah perubahan adalah {fmt_num(luas1)} cm² (opsi {new_key})."
        )
        spec = {
            "type": "rect_transform",
            "title": "Ilustrasi Perubahan Luas Persegi Panjang",
            "before": {"w": "p (100%)", "h": "l (100%)", "area": f"{luas0} cm²"},
            "after": {
                "w": f"{fmt_num(fp)}p ({'+' if dp>=0 else ''}{dp}%)",
                "h": f"{fmt_num(fl)}l ({'+' if dl>=0 else ''}{dl}%)",
                "area": f"{fmt_num(luas1)} cm²",
            },
        }
        return new_key, new_exp, spec

    # 4. Urutan baris dari atas & bawah
    m_rank = re.search(r"urutan(?:\s+ke-|\s+)(\d+)\s+dari atas.*?(\d+)\s+dari bawah", qt, re.I)
    if m_rank:
        atas, bawah = int(m_rank.group(1)), int(m_rank.group(2))
        total = atas + bawah - 1
        new_key = update_key_if_unique(opts, total, corr)
        new_exp = (
            f"Diketahui:\n"
            f"• Posisi dari atas = ke-{atas}\n"
            f"• Posisi dari bawah = ke-{bawah}\n\n"
            f"Langkah Perhitungan:\n"
            f"Karena siswa tersebut dihitung 2 kali (dari atas dan dari bawah), maka:\n"
            f"Jumlah siswa = {atas} + {bawah} - 1 = {total} orang.\n\n"
            f"Kesimpulan:\nTotal siswa di kelas adalah {total} orang (opsi {new_key})."
        )
        spec = {
            "type": "order_line",
            "title": "Ilustrasi Posisi & Irisan Urutan",
            "fromTop": atas,
            "fromBottom": bawah,
            "total": total,
        }
        return new_key, new_exp, spec

    # 5. Pekerjaan bersama (A hari, B hari)
    m_work = re.search(r"selama\s+(\d+)\s+hari.*?selama\s+(\d+)\s+hari.*?bersama-sama", qt, re.I)
    if m_work:
        d1, d2 = int(m_work.group(1)), int(m_work.group(2))
        rate = Fraction(1, d1) + Fraction(1, d2)
        days = Fraction(1, 1) / rate
        new_key = update_key_if_unique(opts, float(days), corr)
        new_exp = (
            f"Diketahui:\n"
            f"• Kecepatan ke-1 = 1/{d1} bagian per hari\n"
            f"• Kecepatan ke-2 = 1/{d2} bagian per hari\n\n"
            f"Langkah Perhitungan:\n"
            f"1. Kecepatan gabungan = 1/{d1} + 1/{d2} = {rate.numerator}/{rate.denominator} bagian/hari\n"
            f"2. Waktu bersama = 1 ÷ ({rate.numerator}/{rate.denominator}) = {days.numerator}/{days.denominator} ≈ {float(days):.2f} hari\n\n"
            f"Kesimpulan:\nWaktu yang dibutuhkan secara bersama-sama adalah {float(days):.2f} hari (opsi {new_key})."
        )
        spec = {
            "type": "proportion_bars",
            "title": "Ilustrasi Laju Kerja Gabungan per Hari",
            "items": [
                {"label": f"Subjek 1 (1/{d1}/hari)", "value": f"{100/d1:.1f}%/hari", "pct": round(100 / d1)},
                {"label": f"Subjek 2 (1/{d2}/hari)", "value": f"{100/d2:.1f}%/hari", "pct": round(100 / d2)},
                {"label": f"Gabungan ({rate.numerator}/{rate.denominator}/hari)", "value": f"{float(days):.2f} hari selesai", "pct": min(100, round(float(rate) * 100)), "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 6. Proyek berhenti (P pekerja, H hari, dikerjakan K hari, terhenti T hari)
    m_pro = re.search(
        r"oleh\s+(\d+)\s+orang\s+selama\s+(\d+)\s+hari,\s+setelah\s+(\d+)\s+hari\s+proyek\s+terhenti\s+selama\s+(\d+)\s+hari",
        qt,
        re.I,
    )
    if m_pro:
        pekerja, total_h, jalan_h, henti_h = int(m_pro.group(1)), int(m_pro.group(2)), int(m_pro.group(3)), int(m_pro.group(4))
        total_oh = pekerja * total_h
        done_oh = pekerja * jalan_h
        rem_oh = total_oh - done_oh
        rem_days = total_h - jalan_h - henti_h
        if rem_days > 0:
            needed_workers = rem_oh / rem_days
            extra = needed_workers - pekerja
            new_key = update_key_if_unique(opts, extra, corr)
            new_exp = (
                f"Diketahui:\n"
                f"• Rencana awal: {pekerja} pekerja × {total_h} hari = {total_oh} orang-hari\n"
                f"• Sudah dikerjakan: {pekerja} × {jalan_h} hari = {done_oh} orang-hari\n"
                f"• Sisa beban kerja: {total_oh} - {done_oh} = {rem_oh} orang-hari\n"
                f"• Sisa hari efektif: {total_h} - {jalan_h} - {henti_h} = {rem_days} hari\n\n"
                f"Langkah Perhitungan:\n"
                f"1. Pekerja dibutuhkan untuk sisa waktu = {rem_oh} ÷ {rem_days} = {fmt_num(needed_workers)} orang\n"
                f"2. Tambahan pekerja = {fmt_num(needed_workers)} - {pekerja} = {fmt_num(extra)} orang\n\n"
                f"Kesimpulan:\nDibutuhkan tambahan {fmt_num(extra)} pekerja (opsi {new_key})."
            )
            spec = {
                "type": "pipeline_steps",
                "title": "Alur Perhitungan Sisa Beban Proyek",
                "blocks": [
                    {"label": "Total Target", "val": f"{total_oh} OH"},
                    {"label": f"Selesai ({jalan_h} hr)", "val": f"-{done_oh} OH"},
                    {"label": f"Sisa ({rem_days} hr)", "val": f"{rem_oh} OH"},
                    {"label": "Butuh Total", "val": f"{fmt_num(needed_workers)} org"},
                    {"label": "Tambahan", "val": f"+{fmt_num(extra)} org", "highlight": True},
                ],
            }
            return new_key, new_exp, spec

    # 7. Perbandingan senilai belajar mandiri (N1:J1 = N2:x)
    m_bel = re.search(r"nilai ujian\s+(\d+)\s+melakukan belajar mandiri\s+(\d+)\s+jam/hari.*?nilai\s+(\d+)", qt, re.I)
    if m_bel:
        n1, j1, n2 = int(m_bel.group(1)), int(m_bel.group(2)), int(m_bel.group(3))
        x = (n2 * j1) / n1
        new_key = update_key_if_unique(opts, x, corr)
        new_exp = (
            f"Diketahui (Perbandingan Senilai):\n"
            f"• Nilai {n1} ⇄ {j1} jam/hari\n"
            f"• Nilai {n2} ⇄ x jam/hari\n\n"
            f"Langkah Perhitungan:\n"
            f"x = ({n2} × {j1}) ÷ {n1} = {fmt_num(x)} jam/hari.\n\n"
            f"Kesimpulan:\nLama belajar mandiri adalah {fmt_num(x)} jam/hari (opsi {new_key})."
        )
        spec = {
            "type": "proportion_bars",
            "title": "Ilustrasi Perbandingan Senilai Nilai vs Jam Belajar",
            "items": [
                {"label": f"Nilai {n1}", "value": f"{j1} jam/hari", "pct": 100},
                {"label": f"Nilai {n2}", "value": f"{fmt_num(x)} jam/hari", "pct": round((x / j1) * 100), "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 8. Satuan waktu (dekade, dasawarsa, windu, lustrum, abad)
    m_time = re.search(r"(\d+)\s+(dekade|dasawarsa|windu|lustrum|abad)\s*\+\s*(\d+)\s+(dekade|dasawarsa|windu|lustrum|abad)", qt, re.I)
    if m_time:
        unit_val = {"lustrum": 5, "windu": 8, "dekade": 10, "dasawarsa": 10, "abad": 100}
        c1, u1 = int(m_time.group(1)), m_time.group(2).lower()
        c2, u2 = int(m_time.group(3)), m_time.group(4).lower()
        v1, v2 = c1 * unit_val[u1], c2 * unit_val[u2]
        tot = v1 + v2
        new_key = update_key_if_unique(opts, tot, corr)
        new_exp = (
            f"Konversi Satuan Waktu:\n"
            f"• 1 {u1} = {unit_val[u1]} tahun → {c1} {u1} = {v1} tahun\n"
            f"• 1 {u2} = {unit_val[u2]} tahun → {c2} {u2} = {v2} tahun\n\n"
            f"Langkah Perhitungan:\nTotal = {v1} + {v2} = {tot} tahun.\n\n"
            f"Kesimpulan:\nHasil penjumlahan adalah {tot} tahun (opsi {new_key})."
        )
        spec = {
            "type": "pipeline_steps",
            "title": "Konversi Satuan Waktu ke Tahun",
            "blocks": [
                {"label": f"{c1} {u1}", "val": f"{v1} th"},
                {"label": f"{c2} {u2}", "val": f"{v2} th"},
                {"label": "Dijumlahkan", "val": f"{tot} tahun", "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 9. Persentase sederhana ("Nilai P% dari X" / "Hitunglah P% dari X")
    m_pct = re.search(r"(\d+(?:[.,]\d+)?)%\s+dari\s+(\d+(?:[.,]\d+)?)", qt, re.I)
    if m_pct and "jika p menyatakan" not in qt.lower():
        p_val = parse_id_num(m_pct.group(1))
        x_val = parse_id_num(m_pct.group(2))
        res = (p_val / 100.0) * x_val
        new_key = update_key_if_unique(opts, res, corr)
        new_exp = (
            f"Diketahui:\n• Persentase = {fmt_num(p_val)}% = {fmt_num(p_val/100)}\n• Nilai pengali = {fmt_num(x_val)}\n\n"
            f"Langkah Perhitungan:\n{fmt_num(p_val)}% × {fmt_num(x_val)} = {fmt_num(p_val/100)} × {fmt_num(x_val)} = {fmt_num(res)}.\n\n"
            f"Kesimpulan:\nHasilnya adalah {fmt_num(res)} (opsi {new_key})."
        )
        spec = {
            "type": "proportion_bars",
            "title": f"Ilustrasi {fmt_num(p_val)}% dari {fmt_num(x_val)}",
            "items": [
                {"label": f"100% Utuh", "value": fmt_num(x_val), "pct": 100},
                {"label": f"Bagian {fmt_num(p_val)}%", "value": fmt_num(res), "pct": min(100, max(6, round(p_val))), "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 10. Kecepatan = Jarak / Waktu
    m_spd = re.search(r"menempuh jarak\s+(\d+(?:[.,]\d+)?)\s*(km|kilometer|meter|m)\s+dalam waktu\s+(\d+(?:[.,]\d+)?)\s*(detik|menit|jam)", qt, re.I)
    if m_spd:
        dist_raw = parse_id_num(m_spd.group(1))
        d_unit = m_spd.group(2).lower()
        t_raw = parse_id_num(m_spd.group(3))
        t_unit = m_spd.group(4).lower()
        dist_km = dist_raw / 1000.0 if d_unit in ("meter", "m") else dist_raw
        t_hour = t_raw / 3600.0 if t_unit == "detik" else (t_raw / 60.0 if t_unit == "menit" else t_raw)
        kmh = dist_km / t_hour
        new_key = update_key_if_unique(opts, kmh, corr)
        new_exp = (
            f"Diketahui:\n"
            f"• Jarak (s) = {fmt_num(dist_km)} km\n"
            f"• Waktu (t) = {fmt_num(t_raw)} {t_unit} = {fmt_num(t_raw)}/{3600 if t_unit=='detik' else (60 if t_unit=='menit' else 1)} jam\n\n"
            f"Langkah Perhitungan (v = s ÷ t):\n"
            f"Kecepatan = {fmt_num(dist_km)} ÷ ({fmt_num(t_raw)}/{3600 if t_unit=='detik' else (60 if t_unit=='menit' else 1)}) = {fmt_num(kmh)} km/jam.\n\n"
            f"Kesimpulan:\nKecepatannya adalah {fmt_num(kmh)} km/jam (opsi {new_key})."
        )
        spec = {
            "type": "pipeline_steps",
            "title": "Segitiga Rumus Kecepatan (v = s ÷ t)",
            "blocks": [
                {"label": "Jarak (s)", "val": f"{fmt_num(dist_km)} km"},
                {"label": "Waktu (t)", "val": f"{fmt_num(t_raw)} {t_unit}"},
                {"label": "Kecepatan (v)", "val": f"{fmt_num(kmh)} km/jam", "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 11. Median 7 nilai mata kuliah
    m_med = re.search(r"berapakah median dari nilai yang diperoleh", qt, re.I)
    if m_med:
        vals = [int(v) for v in re.findall(r"=\s*(\d+)", qt)]
        if vals:
            sorted_vals = sorted(vals)
            mid_idx = len(sorted_vals) // 2
            med = sorted_vals[mid_idx]
            new_key = update_key_if_unique(opts, med, corr)
            new_exp = (
                f"Diketahui ({len(sorted_vals)} data):\n"
                f"• Data diurutkan dari terkecil: {', '.join(str(x) for x in sorted_vals)}\n\n"
                f"Langkah Penentuan Median:\n"
                f"Karena jumlah data ganjil ({len(sorted_vals)}), median berada tepat di posisi ke-{mid_idx + 1}, yaitu {med}.\n\n"
                f"Kesimpulan:\nMedian nilainya adalah {med} (opsi {new_key})."
            )
            spec = {
                "type": "series_arcs",
                "title": "Ilustrasi Pengurutan Data & Nilai Tengah (Median)",
                "nodes": [str(x) for x in sorted_vals],
                "targets": [mid_idx],
                "arcs": [],
            }
            return new_key, new_exp, spec

    # 12. Pangkat 2^m = A dan 3^n = B
    m_pow = re.search(r"2[ᵐm]\s*=\s*(\d+)\s+dan\s+3[ⁿn]\s*=\s*(\d+)", qt)
    if m_pow:
        val_m, val_n = int(m_pow.group(1)), int(m_pow.group(2))
        m_exp = round(math.log2(val_m))
        n_exp = round(math.log(val_n, 3))
        rel = "m > n" if m_exp > n_exp else ("m < n" if m_exp < n_exp else "m = n")
        new_key = corr
        for k, v in opts.items():
            if v.strip().lower() == rel:
                new_key = k
                break
        new_exp = (
            f"Diketahui:\n• 2ᵐ = {val_m}\n• 3ⁿ = {val_n}\n\n"
            f"Langkah Perhitungan:\n"
            f"1. 2^{m_exp} = {val_m} → m = {m_exp}\n"
            f"2. 3^{n_exp} = {val_n} → n = {n_exp}\n"
            f"3. Bandingkan {m_exp} dan {n_exp} → {rel}\n\n"
            f"Kesimpulan:\nPernyataan yang benar adalah {rel} (opsi {new_key})."
        )
        spec = {
            "type": "proportion_bars",
            "title": "Perbandingan Nilai Eksponen m dan n",
            "items": [
                {"label": f"m (2ᵐ = {val_m})", "value": str(m_exp), "pct": 100 if m_exp >= n_exp else round((m_exp / n_exp) * 100), "highlight": m_exp >= n_exp},
                {"label": f"n (3ⁿ = {val_n})", "value": str(n_exp), "pct": 100 if n_exp > m_exp else round((n_exp / m_exp) * 100), "highlight": n_exp > m_exp},
            ],
        }
        return new_key, new_exp, spec

    # 13. Jual beli untung % ("membeli K ... dijual kembali dengan harga Rp ... mendapat keuntungan P%")
    m_dagang = re.search(
        r"membeli\s+(\d+)\s+(karung|kotak|dus|keranjang|lusin|buah|kg).*?harga\s+Rp\s*([\d.]+).*?keuntungan\s+(\d+)%",
        qt,
        re.I,
    )
    if m_dagang and ("sekarung" in qt.lower() or "sekotak" in qt.lower() or "satuan" in qt.lower() or "harga pembelian" in qt.lower()):
        qty = int(m_dagang.group(1))
        hj = float(m_dagang.group(3).replace(".", ""))
        u_pct = int(m_dagang.group(4))
        hb_total = hj / (1 + u_pct / 100.0)
        hb_unit = hb_total / qty
        new_key = update_key_if_unique(opts, hb_unit, corr)
        new_exp = (
            f"Diketahui:\n"
            f"• Jumlah barang = {qty}\n"
            f"• Harga jual total (100% + {u_pct}% = {100+u_pct}%) = {fmt_rp(hj)}\n\n"
            f"Langkah Perhitungan:\n"
            f"1. Harga beli total = {fmt_rp(hj)} ÷ {fmt_num(1 + u_pct/100)} = {fmt_rp(hb_total)}\n"
            f"2. Harga beli per unit = {fmt_rp(hb_total)} ÷ {qty} = {fmt_rp(hb_unit)}\n\n"
            f"Kesimpulan:\nHarga beli tiap unit adalah {fmt_rp(hb_unit)} (opsi {new_key})."
        )
        spec = {
            "type": "pipeline_steps",
            "title": "Alur Menghitung Harga Beli dari Harga Jual & Untung",
            "blocks": [
                {"label": f"Harga Jual ({100+u_pct}%)", "val": fmt_rp(hj)},
                {"label": "Total Beli (÷ faktor)", "val": fmt_rp(hb_total)},
                {"label": f"Harga ÷ {qty} unit", "val": fmt_rp(hb_unit), "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 14. Persamaan 2 variabel UV ("10u + 7 - 9v = 12  9v - 35 = 26")
    m_uv = re.search(
        r"(\d+)([a-z])\s*([+-])\s*(\d+)\s*([+-])\s*(\d+)([a-z])\s*=\s*(-?\d+)\s+\6\7\s*([+-])\s*(\d+)\s*=\s*(-?\d+)",
        qt,
    )
    if m_uv:
        cu, var_u, s1, c1, s2, cv, var_v, rhs1, sv, cv2, rhs2 = m_uv.groups()
        cu_i, c1_i = int(cu), int(c1) * (1 if s1 == "+" else -1)
        cv_i = int(cv) * (1 if s2 == "+" else -1)
        r1_i = int(rhs1)
        cv2_i = int(cv2) * (1 if sv == "+" else -1)
        r2_i = int(rhs2)
        # cv_abs * var_v + cv2_i = r2_i
        v_term = r2_i - cv2_i
        v_val = v_term / int(cv)
        u_rhs = r1_i - c1_i - (cv_i * v_val)
        u_val = u_rhs / cu_i
        new_exp = (
            f"Diketahui:\n"
            f"• Persamaan (1): {cu}{var_u} {s1} {c1} {s2} {cv}{var_v} = {rhs1}\n"
            f"• Persamaan (2): {cv}{var_v} {sv} {cv2} = {rhs2}\n\n"
            f"Langkah Perhitungan:\n"
            f"1. Dari (2): {cv}{var_v} = {r2_i} {'-' if cv2_i>=0 else '+'} {abs(cv2_i)} = {v_term} → {var_v} = {v_val:.2f}\n"
            f"2. Substitusi ke (1): {cu}{var_u} = {u_rhs:.2f} → {var_u} = {u_val:.2f}\n\n"
            f"Kesimpulan:\nNilai {var_u} ≈ {u_val:.2f} dan {var_v} ≈ {v_val:.2f} (opsi tercatat: {corr} · {opts.get(corr, '')})."
        )
        spec = {
            "type": "pipeline_steps",
            "title": f"Alur Substitusi Sistem Persamaan ({var_u}, {var_v})",
            "blocks": [
                {"label": f"Persamaan (2)", "val": f"{cv}{var_v} = {v_term}"},
                {"label": f"Nilai {var_v}", "val": f"{v_val:.2f}"},
                {"label": f"Substitusi ke (1)", "val": f"{var_u} = {u_val:.2f}", "highlight": True},
            ],
        }
        return corr, new_exp, spec

    # 15. Pertidaksamaan linear & Persamaan linear 1 variabel
    if "himpunan penyelesaian" in qt.lower() or "yang memenuhi persamaan" in qt.lower():
        clean_e = re.sub(r"^(?:Langkah Penyelesaian Aljabar:|Langkah penyelesaian:|Persamaan:)\s*", "", exp.replace("\n", " ").strip(), flags=re.I)
        clean_e = re.sub(r"(?:•\s*)+", "", clean_e)
        # Split consecutive algebraic expressions cleanly onto separate numbered lines
        expr_chunks = re.findall(r"[^<>=≤≥.]+(?:<=|>=|[<>=≤≥])\s*[^<>=≤≥.]+?(?=\s+(?:\d*[a-z]\b|-?\s*[a-z]\b|\d+\s*\()|\.\s*|$)", clean_e)
        if len(expr_chunks) >= 2:
            formatted = "Langkah Penyelesaian Aljabar:\n" + "\n".join(f"{i+1}. {c.strip()}" for i, c in enumerate(expr_chunks))
        else:
            clean_e = re.sub(r"\s*(Simplifikasi:|Gabungkan dan selesaikan:)\s*", r"\n• \1 ", clean_e)
            formatted = f"Langkah Penyelesaian Aljabar:\n• {clean_e}"

        ans_str = opts.get(corr, corr).strip()
        m_ineq = re.match(r"([a-z])\s*(<=|>=|[<>≤≥])\s*(-?\d+(?:[.,]\d+)?)", ans_str)
        if m_ineq and "himpunan penyelesaian" in qt.lower():
            var_name, op_sym, val_str = m_ineq.groups()
            formatted += f"\n\nKesimpulan:\nHimpunan penyelesaiannya adalah {var_name} {op_sym} {val_str} (opsi {corr})."
            spec = {
                "type": "number_line",
                "title": f"Ilustrasi Garis Bilangan ({var_name} {op_sym} {val_str})",
                "value": parse_id_num(val_str),
                "op": op_sym,
                "label": f"{var_name} {op_sym} {val_str}",
            }
            return corr, formatted, spec

        spec = {
            "type": "pipeline_steps",
            "title": "Alur Penyelesaian Persamaan Linear",
            "blocks": [
                {"label": "Persamaan Awal", "val": qt.replace("Tentukan himpunan penyelesaian dari ", "").replace("Nilai ", "")[:24]},
                {"label": "Pindah Ruas", "val": "Sederhanakan variabel"},
                {"label": "Hasil Akhir", "val": ans_str, "highlight": True},
            ],
        }
        return corr, formatted, spec

    # 16. Hewan & rumput / kambing (Perbandingan berbalik nilai)
    m_hew = re.search(r"(\d+|Seekor)\s+(?:ekor\s+)?(kuda|kambing|sapi).*?(\d+)\s+minggu.*?(\d+)\s+ekor", qt, re.I)
    if m_hew:
        n1 = 1 if m_hew.group(1).lower() == "seekor" else int(m_hew.group(1))
        w1 = int(m_hew.group(3))
        extra = int(m_hew.group(4))
        n2 = n1 + extra if "ditambah" in qt.lower() or "datang" in qt.lower() or "lagi" in qt.lower() else extra
        w_true = (n1 * w1) / n2
        new_exp = (
            f"Diketahui (Perbandingan Berbalik Nilai):\n"
            f"• {n1} ekor hewan menghabiskan rumput dalam {w1} minggu\n"
            f"• Jumlah hewan bertambah menjadi {n2} ekor (semakin banyak hewan, waktu makin singkat)\n\n"
            f"Langkah Perhitungan:\n"
            f"Waktu = ({n1} × {w1}) ÷ {n2} = {w_true:.2f} minggu.\n"
            f"(Catatan: Kunci bawaan PDF pada soal ini tercatat pada opsi {corr}: {opts.get(corr, '')})."
        )
        spec = {
            "type": "proportion_bars",
            "title": "Ilustrasi Perbandingan Berbalik Nilai",
            "items": [
                {"label": f"Awal ({n1} ekor)", "value": f"{w1} minggu", "pct": 100},
                {"label": f"Sekarang ({n2} ekor)", "value": f"{w_true:.2f} minggu", "pct": max(15, round((w_true / w1) * 100)), "highlight": True},
            ],
        }
        return corr, new_exp, spec

    # 17. Berat rata-rata L dan P (urutan perempuan/laki-laki fleksibel, toleransi spasi di 'laki - laki')
    m_avg = re.search(r"rata\s*-\s*rata.*?adalah\s+(\d+)\s*kg.*?perempuan.*?(\d+)\s*kg.*?laki\s*-\s*laki.*?(\d+)\s*kg", qt, re.I)
    if not m_avg:
        m_avg2 = re.search(r"rata\s*-\s*rata.*?adalah\s+(\d+)\s*kg.*?laki\s*-\s*laki.*?(\d+)\s*kg.*?perempuan.*?(\d+)\s*kg", qt, re.I)
        if m_avg2:
            avg_all, avg_l, avg_p = int(m_avg2.group(1)), int(m_avg2.group(2)), int(m_avg2.group(3))
            m_avg = True
    else:
        avg_all, avg_p, avg_l = int(m_avg.group(1)), int(m_avg.group(2)), int(m_avg.group(3))

    if m_avg:
        diff_l = abs(avg_l - avg_all)
        diff_p = abs(avg_all - avg_p)
        g = math.gcd(diff_p, diff_l) if (diff_p and diff_l) else 1
        ratio_l = diff_p // g
        ratio_p = diff_l // g
        ratio_str = f"{ratio_l} : {ratio_p}"
        new_key = corr
        for k, v in opts.items():
            if v.replace(" ", "") == ratio_str.replace(" ", ""):
                new_key = k
                break
        new_exp = (
            f"Diketahui:\n"
            f"• Rata-rata gabungan = {avg_all} kg\n"
            f"• Rata-rata laki-laki (L) = {avg_l} kg\n"
            f"• Rata-rata perempuan (P) = {avg_p} kg\n\n"
            f"Langkah Perhitungan:\n"
            f"• {avg_l}L + {avg_p}P = {avg_all}(L + P)\n"
            f"• ({avg_l} - {avg_all})L = ({avg_all} - {avg_p})P → {diff_l}L = {diff_p}P\n"
            f"• L : P = {diff_p} : {diff_l} = {ratio_str}\n\n"
            f"Kesimpulan:\nPerbandingan L : P adalah {ratio_str} (opsi tercatat: {new_key})."
        )
        spec = {
            "type": "proportion_bars",
            "title": f"Ilustrasi Selisih terhadap Rata-rata Gabungan ({avg_all} kg)",
            "items": [
                {"label": f"Laki-laki ({avg_l} kg)", "value": f"porsi {ratio_l}", "pct": round((ratio_l / max(1, ratio_l + ratio_p)) * 100)},
                {"label": f"Perempuan ({avg_p} kg)", "value": f"porsi {ratio_p}", "pct": round((ratio_p / max(1, ratio_l + ratio_p)) * 100)},
            ],
        }
        return new_key, new_exp, spec

    # 17b. Perbandingan dua kelas dengan selisih (mis. 6:7 selisih jumlah keduanya adalah 12)
    m_cls = re.search(r"perbandingan jumlah siswa\s+(\d+)\s*:\s*(\d+).*?selisih(?:\s+jumlah\s+(?:keduanya|siswa)|nya)?\s+(?:adalah\s+)?(\d+)", qt, re.I)
    if m_cls:
        r1, r2, diff = int(m_cls.group(1)), int(m_cls.group(2)), int(m_cls.group(3))
        x = diff / abs(r2 - r1)
        c1, c2 = round(r1 * x), round(r2 * x)
        tot = c1 + c2
        new_key = update_key_if_unique(opts, tot, corr)
        new_exp = (
            f"Diketahui:\n• Perbandingan jumlah siswa = {r1} : {r2}\n• Selisih perbandingan = |{r2} - {r1}| = {abs(r2-r1)} bagian = {diff} siswa\n\n"
            f"Langkah Perhitungan:\n1. Nilai 1 bagian (x) = {diff} ÷ {abs(r2-r1)} = {fmt_num(x)} siswa\n"
            f"2. Kelas 1 = {r1} × {fmt_num(x)} = {c1} siswa\n3. Kelas 2 = {r2} × {fmt_num(x)} = {c2} siswa\n"
            f"4. Total siswa = {c1} + {c2} = {tot} siswa\n\nKesimpulan:\nTotal seluruh siswa adalah {tot} orang (opsi {new_key})."
        )
        return new_key, new_exp, {
            "type": "proportion_bars",
            "title": f"Ilustrasi Perbandingan {r1} : {r2} (Selisih {diff} siswa)",
            "items": [
                {"label": f"Kelas A ({r1} bagian)", "value": f"{c1} siswa", "pct": round((c1 / max(1, tot)) * 100)},
                {"label": f"Kelas B ({r2} bagian)", "value": f"{c2} siswa", "pct": round((c2 / max(1, tot)) * 100)},
                {"label": f"Total ({r1+r2} bagian)", "value": f"{tot} siswa", "pct": 100, "highlight": True},
            ],
        }

    # 17c. Rata-rata gabungan x dan y ("Jika rata-rata dari a, b, x, dan y adalah R1, maka rata-rata dari c, d, e, x, dan y")
    m_avgxy = re.search(r"rata-rata dari\s+(\d+),\s*(\d+),\s*x,\s*dan\s*y\s*adalah\s+(\d+).*?rata-rata dari\s+(\d+),\s*(\d+),\s*(\d+),\s*x,\s*dan\s*y", qt, re.I)
    if m_avgxy:
        a1, b1, r1, c2, d2, e2 = map(int, m_avgxy.groups())
        tot1 = r1 * 4
        xy = tot1 - (a1 + b1)
        tot2 = c2 + d2 + e2 + xy
        r2 = tot2 / 5.0
        new_key = update_key_if_unique(opts, r2, corr)
        new_exp = (
            f"Diketahui:\n• Rata-rata 4 bilangan ({a1}, {b1}, x, y) = {r1}\n\n"
            f"Langkah Perhitungan:\n"
            f"1. Total 4 bilangan = 4 × {r1} = {tot1}\n"
            f"2. Nilai (x + y) = {tot1} - ({a1} + {b1}) = {xy}\n"
            f"3. Total 5 bilangan = {c2} + {d2} + {e2} + {xy} = {tot2}\n"
            f"4. Rata-rata baru = {tot2} ÷ 5 = {fmt_num(r2)}\n\n"
            f"Kesimpulan:\nRata-ratanya adalah {fmt_num(r2)} (opsi {new_key})."
        )
        return new_key, new_exp, {
            "type": "pipeline_steps",
            "title": "Alur Substitusi Jumlah Rata-rata",
            "blocks": [
                {"label": "Total Awal (×4)", "val": str(tot1)},
                {"label": "Nilai (x + y)", "val": str(xy)},
                {"label": "Total Baru (5 data)", "val": str(tot2)},
                {"label": "Rata-rata (÷5)", "val": fmt_num(r2), "highlight": True},
            ],
        }

    # 17d. Kereta / Bus KPK ("berangkat setiap A menit ... B menit ... bersama pukul HH.MM")
    m_kpk = re.search(r"setiap\s+(\d+)\s+menit.*?setiap\s+(\d+)\s+menit.*?pukul\s+(\d{1,2})[.:](\d{2})", qt, re.I)
    if m_kpk:
        m1, m2, hh, mm = map(int, m_kpk.groups())
        kpk = math.lcm(m1, m2)
        tot_min = hh * 60 + mm + kpk
        nh, nm = (tot_min // 60) % 24, tot_min % 60
        jam_str = f"{nh:02d}:{nm:02d}"
        new_exp = (
            f"Diketahui:\n• Jadwal 1 = tiap {m1} menit\n• Jadwal 2 = tiap {m2} menit\n• Berangkat bersama = {hh:02d}:{mm:02d}\n\n"
            f"Langkah Perhitungan:\n1. Hitung KPK({m1}, {m2}) = {kpk} menit\n"
            f"2. Waktu bersama lagi = {hh:02d}:{mm:02d} + {kpk} menit = {jam_str}\n\n"
            f"Kesimpulan:\nBerangkat bersama lagi pukul {jam_str} (opsi {corr})."
        )
        return corr, new_exp, {
            "type": "pipeline_steps",
            "title": "Alur Penentuan Jadwal Bersama (KPK)",
            "blocks": [
                {"label": "Interval A & B", "val": f"{m1} & {m2} mnt"},
                {"label": "KPK", "val": f"+{kpk} menit"},
                {"label": "Waktu Berikutnya", "val": jam_str, "highlight": True},
            ],
        }

    # 17e. Kejar / Susul ("berjalan kecepatan V1 km/jam, setelah T menit dikejar kecepatan V2 km/jam")
    m_susul = re.search(r"kecepatan\s+(\d+)\s*km/jam.*?setelah\s+(\d+)\s+menit.*?kecepatan\s+(\d+)\s*km/jam", qt, re.I)
    if m_susul:
        v1, t_min, v2 = map(int, m_susul.groups())
        d_gap = v1 * (t_min / 60.0)
        rel_v = v2 - v1
        t_catch = (d_gap / rel_v) if rel_v > 0 else 0
        dist_catch = v2 * t_catch
        new_exp = (
            f"Diketahui:\n• Kecepatan orang 1 = {v1} km/jam, berangkat duluan {t_min} menit ({fmt_num(t_min/60)} jam)\n"
            f"• Kecepatan pengejar = {v2} km/jam\n\n"
            f"Langkah Perhitungan:\n1. Selisih jarak awal = {v1} × {fmt_num(t_min/60)} = {fmt_num(d_gap)} km\n"
            f"2. Waktu menyusul = {fmt_num(d_gap)} ÷ ({v2} - {v1}) = {fmt_num(t_catch)} jam\n"
            f"3. Jarak menyusul = {v2} × {fmt_num(t_catch)} = {fmt_num(dist_catch)} km\n\n"
            f"Kesimpulan:\nKunci tercatat pada opsi {corr} ({opts.get(corr, '')})."
        )
        return corr, new_exp, {
            "type": "pipeline_steps",
            "title": "Alur Menghitung Waktu & Jarak Menyusul",
            "blocks": [
                {"label": "Jarak Awal", "val": f"{fmt_num(d_gap)} km"},
                {"label": "Selisih V", "val": f"{rel_v} km/jam"},
                {"label": "Waktu Susul", "val": f"{fmt_num(t_catch)} jam"},
                {"label": "Jarak Susul", "val": f"{fmt_num(dist_catch)} km", "highlight": True},
            ],
        }

    # 17f. Substitusi Ax + y = target ("bilangan ke-N dalam urutan bilangan asli")
    m_sub = re.search(r"(\d+)x\s*\+\s*y.*?bilangan\s+(\w+)\s+dalam urutan bilangan asli", qt, re.I)
    if m_sub:
        coef = int(m_sub.group(1))
        ord_map = {"pertama": 1, "kedua": 2, "ketiga": 3, "keempat": 4, "kelima": 5, "keenam": 6, "ketujuh": 7, "kedelapan": 8, "kesembilan": 9, "kesepuluh": 10}
        x_val = ord_map.get(m_sub.group(2).lower(), 1)
        ax = coef * x_val
        clean_e = re.sub(r"^(?:Langkah penyelesaian|Pembahasan|Penjelasan):\s*", "", exp.strip(), flags=re.I)
        return corr, f"Diketahui:\n• Bilangan {m_sub.group(2)} pada bilangan asli → x = {x_val}\n• Bentuk aljabar = {coef}x + y\n\nLangkah Perhitungan:\n• Substitusi x = {x_val} → {coef}({x_val}) + y = {ax} + y\n• {clean_e}", {
            "type": "pipeline_steps",
            "title": "Alur Substitusi Bilangan Asli",
            "blocks": [
                {"label": f"Urutan {m_sub.group(2)}", "val": f"x = {x_val}"},
                {"label": f"Hitung {coef}x", "val": f"{ax}"},
                {"label": "Tambahkan y", "val": opts.get(corr, corr), "highlight": True},
            ],
        }

    # 17g. Ujian Matematika 3 nilai -> target 4 nilai rata-rata
    m_exam = re.search(r"(\d+)\s+kali ujian.*?nilai\s+(\d+),\s*(\d+),\s*dan\s*(\d+).*?rata-rata\s+(\d+)", qt, re.I)
    if m_exam:
        n_done, s1, s2, s3, target_avg = map(int, m_exam.groups())
        total_now = s1 + s2 + s3
        target_tot = (n_done + 1) * target_avg
        needed = target_tot - total_now
        new_key = update_key_if_unique(opts, needed, corr)
        new_exp = (
            f"Diketahui:\n• Nilai {n_done} ujian awal: {s1}, {s2}, {s3}\n• Target rata-rata {n_done+1} ujian: {target_avg}\n\n"
            f"Langkah Perhitungan:\n1. Total nilai saat ini = {s1} + {s2} + {s3} = {total_now}\n"
            f"2. Total nilai target ({n_done+1} ujian) = {n_done+1} × {target_avg} = {target_tot}\n"
            f"3. Nilai ujian ke-{n_done+1} = {target_tot} - {total_now} = {needed}\n\n"
            f"Kesimpulan:\nNilai yang harus diraih adalah {needed} (opsi {new_key})."
        )
        return new_key, new_exp, {
            "type": "pipeline_steps",
            "title": f"Alur Target Nilai Ujian ke-{n_done+1}",
            "blocks": [
                {"label": f"Total {n_done} Ujian", "val": str(total_now)},
                {"label": f"Target ({n_done+1}×{target_avg})", "val": str(target_tot)},
                {"label": f"Nilai Dibutuhkan", "val": str(needed), "highlight": True},
            ],
        }

    # 17h. Median 3 kelompok skor ("diberikan skor A, B, atau C ... median skornya M")
    if "masing-masing siswa diberikan skor" in qt.lower() and "median" in qt.lower():
        groups = re.findall(r"Skor\s+(\d+)\s*=\s*(\d+|[A-Z])\s*siswa", qt, re.I)
        blocks = [{"label": f"Skor {s}", "val": f"{c} siswa", "highlight": idx == 1} for idx, (s, c) in enumerate(groups[:3])]
        if not blocks:
            blocks = [{"label": "Skor Bawah", "val": "Kiri"}, {"label": "Median", "val": "Tengah"}, {"label": "Skor Atas", "val": "Kanan"}]
        blocks.append({"label": "Batas Jawaban", "val": f"Opsi {corr}: {opts.get(corr, '')}", "highlight": True})
        clean_e = re.sub(r"^(?:Langkah penyelesaian|Pembahasan|Penjelasan):\s*", "", exp.strip(), flags=re.I)
        return corr, f"Langkah Analisis Median:\n• {clean_e}", {
            "type": "pipeline_steps",
            "title": "Distribusi Frekuensi Menuju Posisi Median",
            "blocks": blocks,
        }

    # 17i. Masa tandur & panen hari ("Masa panennya adalah ... hari setelah hari ...")
    if "masa tandur" in qt.lower() and "hari" in qt.lower():
        clean_e = re.sub(r"^(?:Langkah penyelesaian|Pembahasan|Penjelasan):\s*", "", exp.strip(), flags=re.I)
        m_mod = re.search(r"(\d+)\s*(?:mod|%|dibagi)\s*7\s*=\s*(\d+)", clean_e)
        rem_txt = f"Sisa {m_mod.group(2)} hari" if m_mod else "Hitung modulo 7"
        return corr, f"Langkah Perhitungan Siklus Hari (1 Minggu = 7 Hari):\n• {clean_e.replace('. ', '.\n• ')}", {
            "type": "pipeline_steps",
            "title": "Alur Siklus Mingguan (Modulo 7 Hari)",
            "blocks": [
                {"label": "Durasi Panen", "val": "÷ 7 hari/minggu"},
                {"label": "Sisa Hari", "val": rem_txt},
                {"label": "Hari Panen", "val": opts.get(corr, corr), "highlight": True},
            ],
        }

    # 17j. Diskon dua barang harga sama ("didiskon P1% dan ... didiskon P2%")
    m_disc2 = re.search(r"didiskon\s+(\d+)%.*?didiskon\s+(\d+)%", qt, re.I)
    if m_disc2:
        d1, d2 = int(m_disc2.group(1)), int(m_disc2.group(2))
        b1, b2 = 100 - d1, 100 - d2
        clean_e = re.sub(r"^(?:Langkah penyelesaian|Pembahasan|Penjelasan):\s*", "", exp.strip(), flags=re.I)
        return corr, f"Diketahui:\n• Barang 1 bayar = 100% - {d1}% = {b1}%\n• Barang 2 bayar = 100% - {d2}% = {b2}%\n\nLangkah Perhitungan:\n• {clean_e.replace('. ', '.\n• ')}", {
            "type": "proportion_bars",
            "title": "Ilustrasi Persentase Harga Dibayar Setelah Diskon",
            "items": [
                {"label": f"Barang 1 (Diskon {d1}%)", "value": f"Bayar {b1}%", "pct": b1},
                {"label": f"Barang 2 (Diskon {d2}%)", "value": f"Bayar {b2}%", "pct": b2},
                {"label": f"Total Gabungan", "value": f"{b1+b2}% · Jawab: {opts.get(corr, corr)}", "pct": 100, "highlight": True},
            ],
        }

    # 17k. Pedagang membeli & menjual dengan potongan/persen ("membeli ... seharga Rp ...")
    if "membeli" in qt.lower() and "rp" in qt.lower():
        clean_e = re.sub(r"^(?:Langkah penyelesaian|Pembahasan|Penjelasan):\s*", "", exp.strip(), flags=re.I)
        lines = [ln.strip() for ln in re.split(r"\.\s+(?=[A-Z0-9])|\n+", clean_e) if ln.strip()]
        blocks = [{"label": f"Tahap {i+1}", "val": ln.split("=")[-1].strip()[:22]} for i, ln in enumerate(lines[:3])]
        if not blocks:
            blocks = [{"label": "Modal & Jual", "val": "Hitung selisih"}]
        blocks.append({"label": "Hasil", "val": opts.get(corr, corr)[:24], "highlight": True})
        return corr, "Langkah Perhitungan Transaksi:\n• " + "\n• ".join(lines), {
            "type": "pipeline_steps",
            "title": "Alur Perhitungan Harga & Keuntungan",
            "blocks": blocks,
        }

    # 17l. Ekspresi aritmetika murni / distributif / desimal "(30 x 120 + 70 x 120) : 24" atau "4 √5 (...)"
    if any(sym in qt for sym in ("√", "×", " x ", ":", "=")) and len(qt) < 65:
        clean_e = re.sub(r"^(?:Langkah penyelesaian|Pembahasan|Penjelasan):\s*", "", exp.strip(), flags=re.I)
        parts = [p.strip() for p in re.split(r"\.\s+|\n+", clean_e) if p.strip()]
        blocks = [{"label": f"Langkah {i+1}", "val": p[:24]} for i, p in enumerate(parts[:2])]
        blocks.append({"label": "Hasil Akhir", "val": opts.get(corr, corr)[:24], "highlight": True})
        return corr, "Langkah Operasi Hitung:\n• " + "\n• ".join(parts), {
            "type": "pipeline_steps",
            "title": "Alur Operasi Hitung Bertahap",
            "blocks": blocks,
        }

    # 18. Akar (√A x √B)
    m_sqrt = re.search(r"√(\d+)\s*[x×]\s*√(\d+)", qt)
    if m_sqrt:
        a, b = int(m_sqrt.group(1)), int(m_sqrt.group(2))
        prod = a * b
        root = math.sqrt(prod)
        new_key = update_key_if_unique(opts, root, corr)
        new_exp = (
            f"Langkah Perhitungan Akar:\n"
            f"1. Gabungkan ke dalam satu akar: √({a} × {b}) = √{prod}\n"
            f"2. Hitung akar: √{prod} ≈ {root:.2f}\n\n"
            f"Kesimpulan:\nJawaban yang sesuai adalah opsi {new_key} ({opts.get(new_key, '')})."
        )
        spec = {
            "type": "pipeline_steps",
            "title": "Alur Penyederhanaan Akar",
            "blocks": [
                {"label": "Perkalian Akar", "val": f"√{a} × √{b}"},
                {"label": "Gabung", "val": f"√{prod}"},
                {"label": "Hasil", "val": f"{root:.2f}".rstrip("0").rstrip("."), "highlight": True},
            ],
        }
        return new_key, new_exp, spec

    # 19. Operasi pecahan campuran "0,4 x {(6 1/3 x 12) - (100 : 2 2/3)}"
    if "× {" in qt and "}" in qt:
        clean_e = exp.strip().replace(". ", ".\n• ")
        new_exp = f"Langkah Perhitungan Pecahan & Kurung:\n• {clean_e}\n\nKesimpulan:\nOpsi tercatat pada soal ini adalah {corr} ({opts.get(corr, '')})."
        blocks = []
        parts = re.findall(r"\([^)]+\)\s*=\s*[\d.,]+", exp)
        for idx, p in enumerate(parts[:2]):
            blocks.append({"label": f"Operasi {idx+1}", "val": p.split("=")[-1].strip()})
        blocks.append({"label": "Hasil Akhir", "val": opts.get(corr, corr), "highlight": True})
        spec = {
            "type": "pipeline_steps",
            "title": "Urutan Operasi Dalam Kurung (PEMDAS)",
            "blocks": blocks,
        }
        return corr, new_exp, spec

    # 20. Remaining numeric Simulasi questions -> extract real steps for pipeline_steps
    if re.search(r"\d", qt) and not qt.startswith(("Berdasarkan ", "Sebuah kelas ")):
        clean_e = re.sub(r"^(?:Penjelasan|Pembahasan|Langkah penyelesaian|Langkah Analisis Median|Langkah Perhitungan.*|Perhitungan):\s*", "", exp.strip(), flags=re.I)
        clean_e = re.sub(r"(?:•\s*)+", "", clean_e).strip()
        lines = [ln.strip() for ln in re.split(r"\.\s+|\n+", clean_e) if ln.strip()]
        blocks = [{"label": f"Langkah {i+1}", "val": ln.split("=")[-1].strip()[:24]} for i, ln in enumerate(lines[:3])]
        if not blocks:
            blocks = [{"label": "Analisis", "val": qt[:22]}]
        blocks.append({"label": "Hasil", "val": opts.get(corr, corr)[:24], "highlight": True})
        formatted = "Langkah Penyelesaian:\n• " + "\n• ".join(lines)
        spec = {
            "type": "pipeline_steps",
            "title": "Alur Pemecahan Masalah",
            "blocks": blocks,
        }
        return corr, formatted, spec

    return None


def enhance_hots_aritmetika(qnum: int, qt: str, opts: dict[str, str], corr: str, exp: str) -> tuple[str, str, str, dict | None]:
    # Fix degree OCR '250C' / '-90C' / '-80C' / '-6 0C'
    fixed_qt = re.sub(r"(-?\s*\d+)0C\b", lambda m: m.group(1).replace(" ", "") + "°C", qt)
    clean_e = exp.strip()
    clean_e = re.sub(r"(-?\s*\d+)\s*0\s*C\b", lambda m: m.group(1).replace(" ", "") + "°C", clean_e)
    clean_e = re.sub(r"\b250\s*C\b", "25°C", clean_e)
    clean_e = re.sub(r"\b-90\s*C\b", "-9°C", clean_e)
    clean_e = re.sub(r"\b270\s*C\b", "27°C", clean_e)
    clean_e = re.sub(r"\b-80\s*C\b", "-8°C", clean_e)

    # Fix scrambled thermometer equation dumps in HOTS Aritmetika Sosial
    clean_e = re.sub(r"0 1 0 T T T\s+([-\d() ]+)C\s*∆\s*=\s*−\s*=\s*−−\s*=", r"ΔT = T₁ - T₀ =", clean_e)
    clean_e = re.sub(r"=(\d+°C)", r"= \1", clean_e)
    clean_e = re.sub(r"adalah(\d+°C)", r"adalah \1", clean_e)

    # Deduplicate bullets if re-running
    clean_e = re.sub(r"(?:•\s*){2,}", "• ", clean_e)

    # Specific fix for suhu questions whose scrambled equation needs clear arithmetic lines
    if "suhu" in fixed_qt.lower():
        temps = [int(t) for t in re.findall(r"(-?\d+)°C", fixed_qt)]
        if len(temps) >= 2:
            t_hi, t_lo = max(temps), min(temps)
            diff = t_hi - t_lo
            clean_e = (
                f"Diketahui:\n"
                f"• Suhu tertinggi (T₁) = {t_hi}°C\n"
                f"• Suhu terendah (T₀) = {t_lo}°C\n\n"
                f"Langkah Perhitungan:\n"
                f"Selisih suhu (ΔT) = T₁ - T₀ = {t_hi}°C - ({t_lo}°C) = {t_hi} + {abs(t_lo)} = {diff}°C.\n\n"
                f"Kesimpulan:\nPerbedaan suhu adalah {diff}°C (opsi {corr})."
            )

    # Specific fix for #18 where PDF had scrambled Fajri/Fadil explanation
    if qnum == 18 and "terigu seharga Rp340.000" in fixed_qt:
        new_exp = (
            "Diketahui:\n"
            "• Harga beli 40 kg terigu = Rp 340.000\n"
            "• Harga jual per kg = Rp 10.200\n\n"
            "Langkah Perhitungan:\n"
            "1. Total harga jual = 40 × Rp 10.200 = Rp 408.000\n"
            "2. Besar keuntungan = Rp 408.000 - Rp 340.000 = Rp 68.000\n"
            "3. Persentase untung = (68.000 ÷ 340.000) × 100% = 20%\n\n"
            "Kesimpulan:\nPedagang memperoleh keuntungan sebesar 20% (opsi C)."
        )
        spec = {
            "type": "proportion_bars",
            "title": "Ilustrasi Harga Beli vs Harga Jual Terigu",
            "items": [
                {"label": "Modal (Harga Beli)", "value": "Rp 340.000", "pct": 83},
                {"label": "Hasil Jual (40 kg)", "value": "Rp 408.000 (+20%)", "pct": 100, "highlight": True},
            ],
        }
        return fixed_qt, corr, new_exp, spec

    # Format Diketahui / Ditanya / Jawab cleanly (only when not already formatted)
    if "Langkah Perhitungan:" not in clean_e:
        clean_e = re.sub(r"^(?:Pembahasa|Pembahasan)\s*:\s*", "Diketahui:\n• ", clean_e)
        clean_e = re.sub(r"\s*Diketahui\s*:\s*", "Diketahui:\n• ", clean_e)
        clean_e = re.sub(r"\s*Ditanya\s*:\s*", "\n\nDitanya:\n• ", clean_e)
        clean_e = re.sub(r"\s*Jawab\s*:\s*", "\n\nLangkah Perhitungan:\n• ", clean_e)
        clean_e = re.sub(r"\s*(Jadi,\s*)", r"\n\nKesimpulan:\n\1", clean_e)
    clean_e = re.sub(r"(?:•\s*){2,}", "• ", clean_e)

    # Visual diagram tailored to arithmetic question theme
    spec: dict
    q_low = fixed_qt.lower()
    if "suhu" in q_low:
        temps = [int(t) for t in re.findall(r"(-?\d+)°C", fixed_qt)]
        t_hi = max(temps) if temps else 25
        t_lo = min(temps) if temps else -9
        diff = t_hi - t_lo
        spec = {
            "type": "pipeline_steps",
            "title": "Ilustrasi Selisih Suhu pada Termometer",
            "blocks": [
                {"label": "Suhu Awal", "val": f"{t_hi}°C"},
                {"label": "Suhu Akhir", "val": f"{t_lo}°C"},
                {"label": "Selisih (T₁ - T₀)", "val": f"{diff}°C", "highlight": True},
            ],
        }
    elif ("persegi panjang" in q_low and "keliling" in q_low) or "sekeliling taman" in q_low:
        nums = [int(x) for x in re.findall(r"\d+", fixed_qt)]
        p, l = (nums[0], nums[1]) if len(nums) >= 2 else (32, 24)
        spec = {
            "type": "rect_transform",
            "title": "Ilustrasi Keliling Taman Persegi Panjang",
            "before": {"w": f"{p} m", "h": f"{l} m", "area": f"Keliling = {2*(p+l)} m"},
            "after": {"w": "Jarak / Banyak", "h": f"÷ interval", "area": opts.get(corr, corr)},
        }
    elif "bruto" in q_low and "tara" in q_low:
        m_bt = re.search(r"bruto\s+(\d+)\s*kg.*?tara\s+(\d+(?:[.,]\d+)?)%", fixed_qt, re.I)
        if m_bt:
            bruto, tara_pct = int(m_bt.group(1)), parse_id_num(m_bt.group(2))
            netto_pct = 100 - tara_pct
            spec = {
                "type": "proportion_bars",
                "title": "Ilustrasi Bruto, Tara & Netto per Karung",
                "items": [
                    {"label": f"Bruto (Berat Kotor)", "value": f"{bruto} kg (100%)", "pct": 100},
                    {"label": f"Tara (Kemasan {fmt_num(tara_pct)}%)", "value": f"{fmt_num(bruto * tara_pct / 100)} kg", "pct": max(8, round(tara_pct))},
                    {"label": f"Netto (Berat Bersih {fmt_num(netto_pct)}%)", "value": f"{fmt_num(bruto * netto_pct / 100)} kg", "pct": round(netto_pct), "highlight": True},
                ],
            }
        else:
            spec = {"type": "pipeline_steps", "title": "Alur Bruto → Tara → Netto", "blocks": [{"label": "Bruto", "val": "Berat Kotor"}, {"label": "Netto", "val": "Bruto - Tara"}, {"label": "Hasil", "val": opts.get(corr, corr)[:24], "highlight": True}]}
    elif "kompetisi" in q_low and "benar" in q_low and "salah" in q_low:
        spec = {
            "type": "pipeline_steps",
            "title": "Alur Skoring Jawaban (Benar +4 · Salah -2 · Kosong -1)",
            "blocks": [
                {"label": "Skor Benar", "val": "n_B × 4"},
                {"label": "Skor Salah", "val": "n_S × (-2)"},
                {"label": "Kosong", "val": "n_K × (-1)"},
                {"label": "Total Skor", "val": opts.get(corr, corr)[:22], "highlight": True},
            ],
        }
    elif "menabung" in q_low or "bunga" in q_low:
        rp_vals = re.findall(r"Rp\s*[\d.,]+", fixed_qt)
        blocks = [{"label": "Modal / Tabungan", "val": rp_vals[0] if rp_vals else "Modal"}]
        if len(rp_vals) >= 2:
            blocks.append({"label": "Saldo / Tambahan", "val": rp_vals[1]})
        blocks.append({"label": "Hasil Perhitungan", "val": opts.get(corr, corr)[:24], "highlight": True})
        spec = {
            "type": "pipeline_steps",
            "title": "Alur Perhitungan Tabungan & Bunga Bank",
            "blocks": blocks,
        }
    elif "untung" in q_low or "rugi" in q_low or "diskon" in q_low or "harga" in q_low:
        rp_vals = re.findall(r"Rp\s*[\d.,]+", fixed_qt)
        items = [{"label": f"Nominal {i+1}", "value": v, "pct": 70 if i == 0 else 85} for i, v in enumerate(rp_vals[:2])]
        items.append({"label": "Hasil Akhir", "value": opts.get(corr, corr), "pct": 100, "highlight": True})
        spec = {
            "type": "proportion_bars",
            "title": "Ilustrasi Perbandingan Harga Beli, Jual & Untung/Rugi",
            "items": items,
        }
    else:
        nums = re.findall(r"\d+(?:[.,]\d+)?(?:\s*(?:km|m|kg|liter|hari|orang|jam|detik|%|°C))?", fixed_qt)
        blocks = [{"label": f"Data {i+1}", "val": v[:20]} for i, v in enumerate(nums[:3])]
        blocks.append({"label": "Hasil Akhir", "val": opts.get(corr, corr)[:24], "highlight": True})
        spec = {
            "type": "pipeline_steps",
            "title": "Alur Langkah Pemecahan Masalah",
            "blocks": blocks,
        }

    return fixed_qt, corr, clean_e, spec


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    rows = cur.execute(
        """
        SELECT q.id, p.slug, q.question_number, q.category, q.subtest,
               q.question_text, q.option_a, q.option_b, q.option_c, q.option_d, q.option_e,
               q.correct_option, q.explanation
        FROM questions q
        JOIN packages p ON p.id = q.package_id
        WHERE q.category = 'TIU'
          AND p.slug NOT IN ('hots-tiu-sinonim','hots-tiu-antonim','hots-tiu-analogi','hots-tiu-pemahaman-wacana')
        ORDER BY q.id
        """
    ).fetchall()

    updated_count = 0
    key_fixes = 0

    for r in rows:
        qid, slug, qnum, cat, subtest, qt, a, b, c, d, e, corr, exp = r
        opts = {"A": a, "B": b, "C": c, "D": d, "E": e or ""}
        new_qt = qt
        new_key = corr
        new_exp = exp
        spec = None

        qt_stripped = qt.strip()
        is_num_series = bool(re.match(r"^[\d\s,.\-…]+$", qt_stripped.replace("dan", "").replace("?", "")))
        is_let_series = bool(re.match(r"^[A-Z,\s.\-…]+$", qt_stripped)) and "," in qt_stripped

        if slug == "hots-tiu-deret-bilangan" or (slug.startswith("simulasi-") and is_num_series):
            new_key, new_exp, spec = build_number_series_spec(qid, slug, qnum, qt, opts, corr, exp)
        elif slug == "hots-tiu-deret-huruf" or (slug.startswith("simulasi-") and is_let_series):
            new_key, new_exp, spec = build_letter_series_spec(qt, opts, corr, exp)
        elif slug == "hots-tiu-aritmetika-sosial":
            new_qt, new_key, new_exp, spec = enhance_hots_aritmetika(qnum, qt, opts, corr, exp)
        elif slug.startswith("simulasi-"):
            # Skip purely verbal questions
            if any(k in qt_stripped for k in ("Kesimpulannya", "><", "di sebelah", "duduk melingkar", "meja bundar")) and not re.search(r"\d", qt_stripped):
                continue
            if re.search(r"^\s*[A-Z]+\s*:\s*[A-Z]+", qt_stripped) or qt_stripped.startswith(("Semua ", "Sebagian ", "Beberapa ", "Tidak ada ", "Jika seseorang ")):
                continue
            res = enhance_simulasi_word_math(qid, slug, qnum, qt, opts, corr, exp)
            if not res:
                continue
            new_key, new_exp, spec = res

        spec_json = json.dumps(spec, ensure_ascii=False) if spec else None
        scores = [5 if l == new_key else 0 for l in ("A", "B", "C", "D", "E")]
        cur.execute(
            """
            UPDATE questions
            SET question_text = ?,
                correct_option = ?,
                score_a = ?, score_b = ?, score_c = ?, score_d = ?, score_e = ?,
                explanation = ?,
                visual_spec = ?
            WHERE id = ?
            """,
            (new_qt, new_key, *scores, new_exp, spec_json, qid),
        )
        updated_count += 1
        if new_key != corr:
            key_fixes += 1
            for aa_id, sel in cur.execute(
                "SELECT id, selected_option FROM attempt_answers WHERE question_id = ?", (qid,)
            ).fetchall():
                cur.execute(
                    "UPDATE attempt_answers SET is_correct = ?, score_earned = ? WHERE id = ?",
                    (1 if sel == new_key else 0, 5 if sel == new_key else 0, aa_id),
                )

    # Recalculate attempt aggregates cleanly
    for att_id, pkg_id in cur.execute("SELECT id, package_id FROM attempts").fetchall():
        pkg = cur.execute(
            "SELECT category, passing_grade_twk, passing_grade_tiu, passing_grade_tkp FROM packages WHERE id = ?",
            (pkg_id,),
        ).fetchone()
        ans_rows = cur.execute(
            "SELECT q.category, aa.is_correct, aa.score_earned FROM attempt_answers aa JOIN questions q ON q.id = aa.question_id WHERE aa.attempt_id = ?",
            (att_id,),
        ).fetchall()
        correct_count = sum(1 for _, ic, _ in ans_rows if ic)
        twk = sum(sc for c, _, sc in ans_rows if c == "TWK")
        tiu = sum(sc for c, _, sc in ans_rows if c == "TIU")
        tkp = sum(sc for c, _, sc in ans_rows if c == "TKP")
        tot = twk + tiu + tkp
        max_sc = len(ans_rows) * 5
        passed = (
            1
            if (pkg[0] == "SIMULASI" and twk >= pkg[1] and tiu >= pkg[2] and tkp >= pkg[3])
            or (pkg[0] != "SIMULASI" and max_sc > 0 and (tot / max_sc) >= 0.65)
            else 0
        )
        cur.execute(
            "UPDATE attempts SET correct_count=?, twk_score=?, tiu_score=?, tkp_score=?, total_score=?, passed_passing_grade=? WHERE id=?",
            (correct_count, twk, tiu, tkp, tot, passed, att_id),
        )

    conn.commit()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()
    print(f"Enhanced {updated_count} math/series questions; fixed {key_fixes} additional answer keys.")


if __name__ == "__main__":
    main()
