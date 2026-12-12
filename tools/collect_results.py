#!/usr/bin/env python3
"""
collect_results.py -- turn per-student grading JSON into the deliverables.

Input:  --results <dir> containing <roll>.json, one per graded student.

Output:
  --csv <file>          marks table, one row per roll, one column per step
  --comments <dir>      <roll>.md, the reason for every step, awarded or not
  --review <file>       every flag, grouped by roll number
  --answers <file>      every student's final answer per question, as the
                        grader recorded it, with the mark given
  --consistency <file>  every question where the same answer received
                        different marks (see below)
  --summary-out <file>  short JSON summary of this run (see below)

Consistency check. Answers are compared after lower-casing and removing all
spaces; empty answers are skipped. Answers that are mathematically equal but
written differently (for example -7/10 and -0.7) are not grouped together.
Every group of identical answers to one question that received more than one
different mark is listed in --consistency for the instructor to decide.
The answers and consistency files are merged across batches, like the CSV.

Marks are recomputed here from the award flags and the rubric. A total written
by the grader is never trusted.

Do not rely on this script's console output for anything a later step
depends on. It always writes --summary-out, a JSON object:

    {"students_this_batch": ["23B0021", ...],
     "students_in_csv_total": 87,
     "flags_this_batch": 3,
     "inconsistent_groups": 1,
     "csv": "...", "comments_dir": "...", "review": "...",
     "answers": "...", "consistency": "..."}

Usage:
    python3 collect_results.py --rubric rubric.json --results <dir> \\
        --csv marks.csv --comments GradingComments --review review.md \\
        --summary-out summary.json
    python3 collect_results.py --exam <exam-dir> --results <dir>
    python3 collect_results.py --exam <exam-dir> --set set1 --results <dir>

Several question-paper sets: run once per set, with --results holding only
that set's students. With --exam and --set S the defaults become
<exam>/rubric-S.json, outputs/marks-S.csv, outputs/review-S.md,
outputs/answers-S.csv, outputs/consistency-S.md and outputs/summary-S.json.
GradingComments/ is shared by all sets. Without --set the names are
rubric.json, marks.csv, review.md, answers.csv, consistency.md and
summary.json.
"""

import argparse, csv, json, os, glob, time


def with_retry(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except OSError:
        time.sleep(1.0)
        return fn(*args, **kwargs)


def load_rubric(path):
    r = with_retry(lambda: json.load(open(path)))
    steps = {}
    for q in r["questions"]:
        steps[q["id"]] = [(s["id"], s["marks"]) for s in q["variants"][0]["steps"]]
    return r, steps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam", help="exam directory; sets --rubric to "
                    "<exam>/rubric.json, --csv to <exam>/outputs/marks.csv, "
                    "--comments to <exam>/outputs/GradingComments, --review to "
                    "<exam>/outputs/review.md and --summary-out to "
                    "<exam>/outputs/summary.json, unless given explicitly")
    ap.add_argument("--set", help="question-paper set name; with --exam, "
                    "selects rubric-<set>.json and writes marks-<set>.csv, "
                    "review-<set>.md and summary-<set>.json")
    ap.add_argument("--rubric")
    ap.add_argument("--results", required=True)
    ap.add_argument("--csv")
    ap.add_argument("--comments")
    ap.add_argument("--review")
    ap.add_argument("--answers")
    ap.add_argument("--consistency")
    ap.add_argument("--summary-out")
    args = ap.parse_args()

    if args.exam:
        sfx = "-%s" % args.set if args.set else ""
        args.rubric = args.rubric or os.path.join(args.exam, "rubric%s.json" % sfx)
        args.csv = args.csv or os.path.join(args.exam, "outputs", "marks%s.csv" % sfx)
        args.comments = args.comments or os.path.join(args.exam, "outputs", "GradingComments")
        args.review = args.review or os.path.join(args.exam, "outputs", "review%s.md" % sfx)
        args.summary_out = args.summary_out or os.path.join(args.exam, "outputs", "summary%s.json" % sfx)
        args.answers = args.answers or os.path.join(args.exam, "outputs", "answers%s.csv" % sfx)
        args.consistency = args.consistency or os.path.join(args.exam, "outputs", "consistency%s.md" % sfx)
    missing = [n for n in ("rubric", "csv", "comments", "review", "summary_out")
               if not getattr(args, n)]
    if missing:
        ap.error("give --rubric --csv --comments --review --summary-out, or --exam")
    if not args.answers:
        args.answers = os.path.join(os.path.dirname(args.csv) or ".", "answers.csv")
    if not args.consistency:
        args.consistency = os.path.join(os.path.dirname(args.csv) or ".", "consistency.md")

    rubric, steps = load_rubric(args.rubric)
    qids = [q["id"] for q in rubric["questions"]]

    files = sorted(glob.glob(os.path.join(args.results, "*.json")))
    if not files:
        raise SystemExit("no result files in %s" % args.results)

    os.makedirs(args.comments, exist_ok=True)
    for d in (os.path.dirname(args.csv), os.path.dirname(args.review),
              os.path.dirname(args.summary_out)):
        if d:
            os.makedirs(d, exist_ok=True)

    header = ["roll"]
    for qid in qids:
        header += ["%s%s" % (qid, sid) for sid, _ in steps[qid]] + [qid]
    header += ["total"]

    rows, review, answers = [], [], []

    for fp in files:
        res = with_retry(lambda: json.load(open(fp)))
        roll = res["roll"]
        row = {"roll": roll}
        total = 0.0
        out = ["# Grading comments -- %s" % roll,
               "", "Exam: %s" % rubric.get("exam", "")]
        if args.set:
            out.append("Question-paper set: %s" % args.set)
        out += ["Every step below is awarded in full or not at all.", ""]

        for qid in qids:
            q = res.get("questions", {}).get(qid, {})
            qsteps = q.get("steps", {})
            qmax = sum(v for _, v in steps[qid])
            qmark = 0.0
            body = []
            for sid, val in steps[qid]:
                awarded = bool(qsteps.get(sid, {}).get("award", False))
                row["%s%s" % (qid, sid)] = val if awarded else 0
                if awarded:
                    qmark += val
                ev = qsteps.get(sid, {}).get("evidence", "no reason recorded")
                body.append("**Step %s -- %s (%s of %s).** %s"
                            % (sid, "awarded" if awarded else "not awarded",
                               val if awarded else 0, val, ev))
            row[qid] = qmark
            total += qmark

            variant = q.get("variant", "")
            head = "## %s -- %s of %s" % (qid, qmark, qmax)
            if variant and variant != "standard":
                head += "   (graded against variant: %s)" % variant
            out.append(head)
            out.append("")
            ans = str(q.get("answer", "") or "").strip()
            answers.append({"roll": roll, "question": qid, "answer": ans,
                            "marks": qmark})
            if ans:
                out.append("Final answer as written: %s" % ans)
                out.append("")
            if not q.get("attempted", True):
                out.append("Not attempted. No work for this question was found on any page.")
                out.append("")
            for b in body:
                out.append(b)
                out.append("")
            fl = q.get("flags", [])
            if fl:
                out.append("_Needs instructor review:_")
                for f in fl:
                    out.append("- %s" % f)
                    review.append((roll, qid, f))
                out.append("")

        row["total"] = total
        rows.append(row)

        pu = res.get("pages_used", {})
        if pu:
            out.append("## Pages used")
            out.append("")
            for qid in qids:
                out.append("- %s: %s" % (qid, ", ".join(pu.get(qid, [])) or "none"))
            out.append("")
        if res.get("notes"):
            out.append("## Notes on the scans")
            out.append("")
            out.append(res["notes"])
            out.append("")
        out.append("---")
        out.append("Total: %s of %s" % (total, rubric.get("total_marks", "")))

        open(os.path.join(args.comments, roll + ".md"), "w").write("\n".join(out))

    # merge with any existing CSV: keep every roll already recorded, replace the
    # row of a roll graded again, append rolls graded for the first time.
    existing = []
    if os.path.exists(args.csv):
        def read_existing():
            with open(args.csv, newline="") as fh:
                rd = csv.DictReader(fh)
                if rd.fieldnames and rd.fieldnames != header:
                    raise SystemExit(
                        "existing %s has different columns; move it aside before grading"
                        % args.csv)
                return [dict(r) for r in rd]
        existing = with_retry(read_existing)

    fresh = {r["roll"]: r for r in rows}
    merged, seen = [], set()
    for r in existing:
        roll = r.get("roll", "").strip()
        merged.append(fresh.pop(roll) if roll in fresh else r)
        seen.add(roll)
    for r in rows:
        if r["roll"] not in seen:
            merged.append(r)

    with open(args.csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header)
        w.writeheader()
        for r in merged:
            w.writerow({h: r.get(h, 0) for h in header})

    # merge with any existing review file, as for the CSV: keep the section of
    # every roll graded in an earlier batch, replace the section of a roll
    # graded again (or drop it if it now has no flags), append new rolls.
    sections = {}
    if os.path.exists(args.review):
        def read_review():
            with open(args.review) as fh:
                return fh.read().splitlines()
        cur = None
        for line in with_retry(read_review):
            if line.startswith("## "):
                cur = line[3:].strip()
                sections[cur] = []
            elif cur is not None:
                sections[cur].append(line)
    for r in rows:
        sections.pop(r["roll"], None)
    for roll, qid, f in review:
        sections.setdefault(roll, []).extend(["- %s: %s" % (qid, f), ""])

    rv = ["# Cases needing instructor review", ""]
    if not sections:
        rv.append("None.")
    else:
        for roll, body in sections.items():
            rv.append("## %s" % roll)
            rv.extend(body)
            if not body or body[-1] != "":
                rv.append("")
    open(args.review, "w").write("\n".join(rv))

    # merge the answers file the same way, then rebuild the consistency report
    # from all answers recorded so far.
    acols = ["roll", "question", "answer", "marks"]
    old_ans = []
    if os.path.exists(args.answers):
        def read_answers():
            with open(args.answers, newline="") as fh:
                return [dict(r) for r in csv.DictReader(fh)]
        old_ans = with_retry(read_answers)
    graded_now = {r["roll"] for r in rows}
    all_ans = [a for a in old_ans if a.get("roll", "").strip() not in graded_now] + answers
    with open(args.answers, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=acols)
        w.writeheader()
        for a in all_ans:
            w.writerow({c: a.get(c, "") for c in acols})

    def norm(s):
        return "".join(str(s).split()).lower()

    groups = {}
    for a in all_ans:
        key = norm(a.get("answer", ""))
        if not key:
            continue
        groups.setdefault((a["question"], key), []).append(a)
    inconsistent = []
    for qid in qids:
        for (gq, key), members in sorted(groups.items()):
            if gq != qid:
                continue
            marks = {float(m["marks"]) for m in members}
            if len(marks) > 1:
                inconsistent.append((qid, members))

    cs = ["# Same answer, different marks", "",
          "Each group below is one question where students wrote the same",
          "answer but received different marks. Decide each group once.", ""]
    if not inconsistent:
        cs.append("None.")
    else:
        for qid, members in inconsistent:
            cs.append("## %s: %s" % (qid, members[0]["answer"]))
            cs.append("")
            for m in sorted(members, key=lambda m: m["roll"]):
                cs.append("- %s: %s" % (m["roll"], m["marks"]))
            cs.append("")
    open(args.consistency, "w").write("\n".join(cs))

    summary = {"set": args.set or "",
               "students_this_batch": sorted(r["roll"] for r in rows),
               "students_in_csv_total": len(merged),
               "flags_this_batch": len(review),
               "inconsistent_groups": len(inconsistent),
               "csv": args.csv, "comments_dir": args.comments, "review": args.review,
               "answers": args.answers, "consistency": args.consistency}
    with open(args.summary_out, "w") as fh:
        json.dump(summary, fh, indent=2)

    print("students in this batch: %d" % len(rows))
    print("students in %s: %d" % (args.csv, len(merged)))
    print("flags: %d" % len(review))
    print("same answer, different marks: %d" % len(inconsistent))
    print("wrote %s, %s/, %s, %s, %s, %s" % (args.csv, args.comments, args.review,
                                         args.answers, args.consistency, args.summary_out))


if __name__ == "__main__":
    main()
