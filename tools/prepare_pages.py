#!/usr/bin/env python3
"""
prepare_pages.py -- normalise scanned answer-sheet images before grading.

Reads a source tree of the form
    <src>/<roll>@domain/<any-name>.jpg
and writes a parallel tree
    <out>/<roll>/p01.jpg, p02.jpg, ...
    <out>/<roll>/_contact.jpg      labelled thumbnail sheet of that student
    <out>/<roll>/manifest.json     page list, original names, sizes, rotation
    <out>/_report.json             run summary, including every problem file

Originals are never modified.

What it does to each image:
  1. applies the EXIF orientation tag, if present
  2. resizes so that the longer side is MAX_SIDE, upscaling small crops to MIN_LONG
  3. saves as JPEG quality 88

What it does NOT do:
  page rotation.  Rotation is decided later by looking at _contact.jpg, and is
  applied by apply_rotations.py.  Automatic orientation detection was tried and
  is not reliable on handwriting.

Idempotence:
  A student is considered fully prepared only once manifest.json carries
  "complete": true.  That flag is written by apply_rotations.py, after
  rotation, not by this script -- preparation is not complete until the
  pages are both normalised and rotated upright.  Running this script again
  skips any student whose manifest already has "complete": true.  Use
  --force <roll> [<roll> ...] to re-prepare specific students deliberately;
  a forced student's manifest is rewritten with "complete": false, and its
  pages must be re-rotated with apply_rotations.py afterwards.

  An interrupted run (killed partway through a student) leaves that
  student's manifest absent or without "complete": true, so the next run
  simply prepares that student again.

Retry:
  A folder synced by a cloud drive can hold a file as a placeholder until
  it is first opened, and that first read can fail once with an OS error.
  Every image read here is retried once before being reported as a
  problem file.

Usage:
    python3 prepare_pages.py --src <dir> --out <dir> [--students ...]
    python3 prepare_pages.py --exam <exam-dir> [--students ...]
    python3 prepare_pages.py --exam <exam-dir> --force 23B0021 23B0099
"""

import argparse, json, os, sys, time
from PIL import Image, ImageOps, ImageDraw

MAX_SIDE = 1600      # longer side of a prepared page
MIN_LONG = 1400      # small crops are enlarged to at least this longer side
THUMB    = 300       # thumbnail longer side on the contact sheet
COLS     = 4         # thumbnails per row on the contact sheet
JPEG_Q   = 88


def roll_of(dirname):
    """23B0021@iitb.ac.in -> 23B0021"""
    return dirname.split("@")[0]


def with_retry(fn, *args, **kwargs):
    """Run fn once; on OSError, wait briefly and try exactly once more."""
    try:
        return fn(*args, **kwargs)
    except OSError:
        time.sleep(1.0)
        return fn(*args, **kwargs)


def already_complete(sdir_out):
    mpath = os.path.join(sdir_out, "manifest.json")
    if not os.path.exists(mpath):
        return False
    try:
        man = with_retry(lambda: json.load(open(mpath)))
    except Exception:
        return False
    return bool(man.get("complete", False))


def prepare_one(src_path, dst_path):
    """Returns a dict describing the page, or raises."""
    orig_bytes = os.path.getsize(src_path)
    if orig_bytes == 0:
        raise ValueError("file is empty (0 bytes)")
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGB")
        w0, h0 = im.size
        long0 = max(w0, h0)
        if long0 > MAX_SIDE:
            scale = MAX_SIDE / long0
        elif long0 < MIN_LONG:
            scale = MIN_LONG / long0
        else:
            scale = 1.0
        if scale != 1.0:
            im = im.resize((max(1, round(w0 * scale)), max(1, round(h0 * scale))),
                           Image.LANCZOS)
        im.save(dst_path, "JPEG", quality=JPEG_Q, optimize=True)
        w1, h1 = im.size
    return {"original_name": os.path.basename(src_path),
            "original_size": [w0, h0],
            "original_bytes": orig_bytes,
            "prepared_size": [w1, h1],
            "scale": round(scale, 3),
            "rotation_applied": 0}


def contact_sheet(page_paths, labels, dst_path):
    thumbs = []
    for p in page_paths:
        with Image.open(p) as im:
            im = im.convert("RGB")
            im.thumbnail((THUMB, THUMB), Image.LANCZOS)
            thumbs.append(im.copy())
    if not thumbs:
        return False
    cell_w = max(t.width for t in thumbs) + 12
    cell_h = max(t.height for t in thumbs) + 34
    rows = (len(thumbs) + COLS - 1) // COLS
    sheet = Image.new("RGB", (cell_w * min(COLS, len(thumbs)), cell_h * rows),
                      (245, 245, 245))
    draw = ImageDraw.Draw(sheet)
    for i, (t, lab) in enumerate(zip(thumbs, labels)):
        r, c = divmod(i, COLS)
        x, y = c * cell_w + 6, r * cell_h + 28
        sheet.paste(t, (x, y))
        draw.rectangle([x - 1, y - 1, x + t.width, y + t.height], outline=(120, 120, 120))
        draw.text((x, r * cell_h + 8), lab, fill=(200, 0, 0))
    sheet.save(dst_path, "JPEG", quality=90, optimize=True)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam", help="exam directory; sets --src to <exam>/raw and "
                    "--out to <exam>/prepared unless those are given explicitly")
    ap.add_argument("--src", help="source directory of student subdirectories")
    ap.add_argument("--out", help="destination directory for prepared pages")
    ap.add_argument("--students", nargs="*", default=None,
                    help="roll numbers to process; default is all")
    ap.add_argument("--force", nargs="*", default=None,
                    help="roll numbers to re-prepare even if already complete")
    args = ap.parse_args()

    if args.exam:
        args.src = args.src or os.path.join(args.exam, "raw")
        args.out = args.out or os.path.join(args.exam, "prepared")
    if not args.src or not args.out:
        ap.error("give --src and --out, or --exam")

    src_root, out_root = args.src, args.out
    os.makedirs(out_root, exist_ok=True)
    forced = set(args.force or [])

    student_dirs = sorted(d for d in os.listdir(src_root)
                          if os.path.isdir(os.path.join(src_root, d)))
    if args.students:
        wanted = set(args.students)
        student_dirs = [d for d in student_dirs if roll_of(d) in wanted]

    report = {"src": src_root, "out": out_root,
              "students": [], "problems": [], "skipped_already_complete": [],
              "n_students": 0, "n_pages": 0}

    for d in student_dirs:
        roll = roll_of(d)
        sdir_in = os.path.join(src_root, d)
        sdir_out = os.path.join(out_root, roll)

        if roll not in forced and already_complete(sdir_out):
            report["skipped_already_complete"].append(roll)
            continue

        os.makedirs(sdir_out, exist_ok=True)

        jpgs = sorted(f for f in os.listdir(sdir_in)
                      if f.lower().endswith((".jpg", ".jpeg", ".png")))
        pages, paths, labels = [], [], []
        for f in jpgs:
            pid = "p%02d" % (len(pages) + 1)
            dst = os.path.join(sdir_out, pid + ".jpg")
            try:
                info = with_retry(prepare_one, os.path.join(sdir_in, f), dst)
            except Exception as e:
                report["problems"].append({"roll": roll, "file": f,
                                           "error": "%s: %s" % (type(e).__name__, e)})
                continue
            info["page_id"] = pid
            pages.append(info)
            paths.append(dst)
            labels.append(pid)

        sheet_ok = contact_sheet(paths, labels, os.path.join(sdir_out, "_contact.jpg"))
        manifest = {"roll": roll, "source_dir": d,
                    "n_pages": len(pages), "pages": pages,
                    "contact_sheet": "_contact.jpg" if sheet_ok else None,
                    "rotations_resolved": False,
                    "complete": False}
        with open(os.path.join(sdir_out, "manifest.json"), "w") as fh:
            json.dump(manifest, fh, indent=2)

        report["students"].append({"roll": roll, "n_pages": len(pages)})
        report["n_pages"] += len(pages)

    report["n_students"] = len(report["students"])
    with open(os.path.join(out_root, "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)

    print("students prepared: %d" % report["n_students"])
    print("students skipped (already complete): %d" % len(report["skipped_already_complete"]))
    print("pages prepared: %d" % report["n_pages"])
    print("problem files: %d" % len(report["problems"]))
    for p in report["problems"]:
        print("   %s  %s  %s" % (p["roll"], p["file"], p["error"]))


if __name__ == "__main__":
    main()
