#!/usr/bin/env python3
"""
apply_rotations.py -- rotate prepared pages upright, and mark preparation complete.

Rotation is decided by looking at <out>/<roll>/_contact.jpg and is supplied here
as JSON, either on the command line or from a file:

    {"23B0021": {"p01": 90, "p02": 90}, "23B2273": {}}

Values are degrees counter-clockwise: 0, 90, 180 or 270. Pages not listed for a
roll are left alone. A roll included with an empty object means "already
upright, no page needs rotating" -- include it anyway so that roll is marked
complete. Rotation is applied to the prepared copy only; the original scan is
never touched.

Idempotence:
  Preparation (prepare_pages.py) does not mark a student complete, because
  orientation has not yet been fixed. This script writes "complete": true to
  a student's manifest.json last, after rotation succeeds, which is what
  prepare_pages.py and select_students.py treat as "this student is
  prepared". Re-running this script for a roll already marked complete
  applies the rotations again on top of the current pages, which is usually
  not what you want; re-prepare that roll with prepare_pages.py --force
  first if it needs correcting.

Retry:
  A folder synced by a cloud drive can hold a file as a placeholder until it
  is first opened, and that first read can fail once with an OS error. Every
  file read here is retried once before giving up.

Usage:
    python3 apply_rotations.py --out <dir> --json '<json>'
    python3 apply_rotations.py --out <dir> --json-file rotations.json
    python3 apply_rotations.py --exam <exam-dir> --json-file rotations.json
"""

import argparse, json, os, time
from PIL import Image

import importlib.util, sys
_here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("prep", os.path.join(_here, "prepare_pages.py"))
prep = importlib.util.module_from_spec(spec); spec.loader.exec_module(prep)


def with_retry(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except OSError:
        time.sleep(1.0)
        return fn(*args, **kwargs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam", help="exam directory; sets --out to <exam>/prepared "
                    "unless --out is given explicitly")
    ap.add_argument("--out", help="prepared-pages directory")
    ap.add_argument("--json")
    ap.add_argument("--json-file")
    args = ap.parse_args()

    if args.exam:
        args.out = args.out or os.path.join(args.exam, "prepared")
    if not args.out:
        ap.error("give --out, or --exam")

    if args.json_file:
        rot = with_retry(lambda: json.load(open(args.json_file)))
    elif args.json:
        rot = json.loads(args.json)
    else:
        ap.error("give --json or --json-file")

    changed = 0
    completed = []
    for roll, pages in rot.items():
        sdir = os.path.join(args.out, roll)
        mpath = os.path.join(sdir, "manifest.json")
        if not os.path.exists(mpath):
            print("no manifest for %s, skipped" % roll)
            continue
        man = with_retry(lambda: json.load(open(mpath)))
        by_id = {p["page_id"]: p for p in man["pages"]}
        for pid, deg in pages.items():
            deg = int(deg) % 360
            if deg == 0 or pid not in by_id:
                continue
            fp = os.path.join(sdir, pid + ".jpg")

            def rotate_and_save():
                with Image.open(fp) as im:
                    im.rotate(deg, expand=True).save(fp, "JPEG", quality=prep.JPEG_Q,
                                                     optimize=True)

            with_retry(rotate_and_save)
            with Image.open(fp) as im:
                by_id[pid]["prepared_size"] = list(im.size)
            by_id[pid]["rotation_applied"] = (by_id[pid].get("rotation_applied", 0) + deg) % 360
            changed += 1
        man["rotations_resolved"] = True
        man["complete"] = True
        json.dump(man, open(mpath, "w"), indent=2)
        completed.append(roll)

        paths = [os.path.join(sdir, p["page_id"] + ".jpg") for p in man["pages"]]
        labels = [p["page_id"] for p in man["pages"]]
        prep.contact_sheet(paths, labels, os.path.join(sdir, "_contact.jpg"))

    print("pages rotated: %d" % changed)
    print("students marked complete: %d" % len(completed))
    for r in completed:
        print("   %s" % r)


if __name__ == "__main__":
    main()
