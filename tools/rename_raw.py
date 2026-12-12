#!/usr/bin/env python3
"""
rename_raw.py -- Stage 0, pass 2: give each Temp/Raw-NNN folder its roll
number and make it the new raw/.

Reads Temp/roll_map.csv (columns DirName,RollNo), filled in by the grading
manager after reading the roll number on the first page in each folder.

It first checks the map and changes nothing if any of these is found:
  - a Raw-NNN folder in Temp/ that is not in the map, or a map row whose
    folder does not exist;
  - a row with an empty roll number;
  - a roll number that appears more than once;
  - a roll number containing a character not allowed in a folder name;
  - <exam>/raw-backup already exists.

If the map is clean it
  1. renames <exam>/raw to <exam>/raw-backup (the original files are kept
     there unchanged),
  2. creates a new, empty <exam>/raw,
  3. moves each Temp/Raw-NNN to raw/<RollNo>.

After this raw/ is in the classical layout and stage 1 runs on it as usual.
Temp/ keeps the two CSV files as the record of which file became which roll.

The result is written to Temp/_rename.json; read that file, not the console.

Usage:
    python3 rename_raw.py --exam <exam-dir>
"""

import argparse, csv, json, os, re, sys, time

SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@-]*$")


def with_retry(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except OSError:
        time.sleep(1.0)
        return fn(*args, **kwargs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam", required=True, help="exam directory")
    args = ap.parse_args()

    raw = os.path.join(args.exam, "raw")
    backup = os.path.join(args.exam, "raw-backup")
    temp = os.path.join(args.exam, "Temp")
    map_path = os.path.join(temp, "roll_map.csv")
    report = {"renamed": [], "problems": []}

    def finish(code):
        with open(os.path.join(temp, "_rename.json"), "w") as fh:
            json.dump(report, fh, indent=2)
        print(json.dumps(report, indent=2))
        sys.exit(code)

    if not os.path.exists(map_path):
        print("no %s; run split_raw.py first" % map_path)
        sys.exit(1)

    def read_map():
        with open(map_path, newline="") as fh:
            return [{k.strip(): (v or "").strip() for k, v in r.items() if k}
                    for r in csv.DictReader(fh)]
    rows = with_retry(read_map)

    folders = sorted(d for d in os.listdir(temp)
                     if d.startswith("Raw-") and os.path.isdir(os.path.join(temp, d)))
    mapped = [r.get("DirName", "") for r in rows]
    for d in folders:
        if d not in mapped:
            report["problems"].append("%s is not in roll_map.csv" % d)
    seen = {}
    for r in rows:
        d, roll = r.get("DirName", ""), r.get("RollNo", "")
        if d not in folders:
            report["problems"].append("roll_map.csv names %s, which does not exist" % d)
        if not roll:
            report["problems"].append("%s has no roll number" % d)
            continue
        if not SAFE.match(roll):
            report["problems"].append("%s: roll number %r is not a valid folder name"
                                      % (d, roll))
        seen.setdefault(roll, []).append(d)
    for roll, ds in seen.items():
        if len(ds) > 1:
            report["problems"].append("roll number %s is given to %s"
                                      % (roll, ", ".join(ds)))
    if os.path.exists(backup):
        report["problems"].append("%s already exists" % backup)
    if report["problems"]:
        report["problems"].insert(0, "nothing was renamed")
        finish(1)

    with_retry(os.rename, raw, backup)
    os.makedirs(raw)
    for r in rows:
        src = os.path.join(temp, r["DirName"])
        dst = os.path.join(raw, r["RollNo"])
        with_retry(os.rename, src, dst)
        report["renamed"].append({"dir": r["DirName"], "roll": r["RollNo"]})
    finish(0)


if __name__ == "__main__":
    main()
