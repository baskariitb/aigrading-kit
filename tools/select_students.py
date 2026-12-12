#!/usr/bin/env python3
"""
select_students.py -- choose the next batch of students to grade.

A student counts as prepared only when <prepared>/<roll>/manifest.json exists
and has "complete": true (set by apply_rotations.py, after orientation is
fixed). A student counts as graded when their roll number appears in the
marks CSV. This script lists roll numbers that are prepared and not yet
graded, in roll-number order, so batches are reproducible.

When the exam has several question-paper sets there is one marks file per
set, outputs/marks-<set>.csv. With --exam (and no explicit --csv) a roll
number found in outputs/marks.csv or in any outputs/marks-*.csv counts as
graded.

Do not rely on this script's console output: on at least one machine it has
been observed to print nothing and exit 0 for reasons that were never
found, even though the same script works when run locally. Always pass
--out and read the file it writes instead of the console.

Usage:
    python3 select_students.py --prepared <dir> --csv <file> --count 5 --out selected.txt
    python3 select_students.py --exam <exam-dir> --count 5 --out selected.txt
    python3 select_students.py --exam <exam-dir> --status
"""

import argparse, csv, os, time


def with_retry(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except OSError:
        time.sleep(1.0)
        return fn(*args, **kwargs)


def graded_rolls(csv_path):
    if not os.path.exists(csv_path):
        return set()
    def read():
        with open(csv_path, newline="") as fh:
            return {r["roll"].strip() for r in csv.DictReader(fh) if r.get("roll")}
    return with_retry(read)


def graded_rolls_all(csv_paths):
    done = set()
    for p in csv_paths:
        done |= graded_rolls(p)
    return done


def is_prepared(prepared_dir, roll):
    import json
    mpath = os.path.join(prepared_dir, roll, "manifest.json")
    if not os.path.exists(mpath):
        return False
    try:
        man = with_retry(lambda: json.load(open(mpath)))
    except Exception:
        return False
    return bool(man.get("complete", False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam", help="exam directory; sets --prepared to "
                    "<exam>/prepared and reads <exam>/outputs/marks.csv and "
                    "every <exam>/outputs/marks-*.csv, unless --prepared or "
                    "--csv is given explicitly")
    ap.add_argument("--prepared", help="prepared-pages directory")
    ap.add_argument("--csv", help="marks CSV file")
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--out", help="also write the selected roll numbers, "
                    "one per line, to this file")
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()

    csv_paths = [args.csv] if args.csv else []
    if args.exam:
        args.prepared = args.prepared or os.path.join(args.exam, "prepared")
        if not csv_paths:
            import glob
            out = os.path.join(args.exam, "outputs")
            csv_paths = [os.path.join(out, "marks.csv")] + \
                sorted(glob.glob(os.path.join(out, "marks-*.csv")))
    if not args.prepared or not csv_paths:
        ap.error("give --prepared and --csv, or --exam")

    all_dirs = sorted(d for d in os.listdir(args.prepared)
                      if os.path.isdir(os.path.join(args.prepared, d)))
    all_rolls = [d for d in all_dirs if is_prepared(args.prepared, d)]
    not_yet_prepared = [d for d in all_dirs if d not in all_rolls]
    done = graded_rolls_all(csv_paths)
    pending = [r for r in all_rolls if r not in done]

    if args.status:
        print("total students (directory present): %d" % len(all_dirs))
        print("prepared (complete)     : %d" % len(all_rolls))
        print("not yet prepared         : %d" % len(not_yet_prepared))
        print("already graded           : %d" % len(done))
        print("still to grade           : %d" % len(pending))
        unknown = sorted(done - set(all_rolls))
        if unknown:
            print("in csv but not prepared: %s" % ", ".join(unknown))
        return

    batch = pending[:args.count]
    if args.out:
        with open(args.out, "w") as fh:
            for r in batch:
                fh.write(r + "\n")
    if not batch:
        print("NOTHING PENDING")
        return
    for r in batch:
        print(r)


if __name__ == "__main__":
    main()
