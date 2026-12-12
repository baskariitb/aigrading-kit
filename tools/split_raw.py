#!/usr/bin/env python3
"""
split_raw.py -- Stage 0, pass 1: check the layout of raw/ and, for the flat
layout, put each student's pages into a folder of its own under Temp/.

Two layouts of <exam>/raw/ are recognised.

  classical  raw/ holds only subdirectories, one per student, named by roll
             number, each holding that student's pages as images.
             Nothing needs to be done; stage 1 runs on raw/ directly.

  flat       raw/ holds only files, one file per student: either a PDF with
             one or more pages, or a single-page image (JPG, JPEG or PNG).
             The roll number is written on the first page.

Anything else (a mixture of files and directories, or a file of another
type) is reported and nothing is done.

For the flat layout this script, for every file in raw/ in name order,
creates Temp/Raw-001, Temp/Raw-002, ... and writes that file's pages into
it as p01.jpg, p02.jpg, ... A PDF is split into one JPG per page; files may
have different numbers of pages. A JPG is copied unchanged as p01.jpg; a
PNG is converted to JPG. The files in raw/ are only read, never changed.

It also writes
  Temp/source_map.csv  DirName,SourceFile   which file each folder came from
  Temp/roll_map.csv    DirName,RollNo       RollNo left empty, to be filled
                                            in by the grading manager after
                                            reading each folder's first page
  Temp/_layout.json    the layout found and any problems

Read Temp/_layout.json, not the console, to decide what to do next.

Usage:
    python3 split_raw.py --exam <exam-dir>
    python3 split_raw.py --raw <dir> --temp <dir>

PDF pages are rendered with PyMuPDF (pip install pymupdf) if it is
installed, otherwise with the pdftoppm program (poppler).
"""

import argparse, csv, json, os, shutil, subprocess, sys, tempfile, time

IMAGE_EXT = {".jpg", ".jpeg", ".png"}
PDF_EXT = {".pdf"}
DPI = 200


def with_retry(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except OSError:
        time.sleep(1.0)
        return fn(*args, **kwargs)


def visible(name):
    return not name.startswith(".")


def render_pdf(pdf_path, out_dir):
    """Write out_dir/p01.jpg, p02.jpg, ... Return the number of pages."""
    try:
        import fitz  # PyMuPDF
        doc = with_retry(fitz.open, pdf_path)
        n = 0
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=DPI)
            pix.save(os.path.join(out_dir, "p%02d.jpg" % i))
            n = i
        doc.close()
        return n
    except ImportError:
        pass
    if not shutil.which("pdftoppm"):
        raise RuntimeError("neither PyMuPDF nor pdftoppm is available; "
                           "install one with: pip install pymupdf")
    with tempfile.TemporaryDirectory() as td:
        with_retry(subprocess.run,
                   ["pdftoppm", "-jpeg", "-r", str(DPI), pdf_path,
                    os.path.join(td, "pg")], check=True)
        pages = sorted(f for f in os.listdir(td) if f.endswith(".jpg"))
        for i, f in enumerate(pages, start=1):
            shutil.move(os.path.join(td, f), os.path.join(out_dir, "p%02d.jpg" % i))
        return len(pages)


def copy_image(src, out_dir):
    ext = os.path.splitext(src)[1].lower()
    dst = os.path.join(out_dir, "p01.jpg")
    if ext in (".jpg", ".jpeg"):
        with_retry(shutil.copy2, src, dst)
    else:
        from PIL import Image
        im = with_retry(Image.open, src)
        im.convert("RGB").save(dst, quality=95)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam", help="exam directory; sets --raw to <exam>/raw "
                    "and --temp to <exam>/Temp unless given explicitly")
    ap.add_argument("--raw")
    ap.add_argument("--temp")
    args = ap.parse_args()
    if args.exam:
        args.raw = args.raw or os.path.join(args.exam, "raw")
        args.temp = args.temp or os.path.join(args.exam, "Temp")
    if not args.raw or not args.temp:
        ap.error("give --raw and --temp, or --exam")

    entries = sorted(e for e in with_retry(os.listdir, args.raw) if visible(e))
    dirs = [e for e in entries if os.path.isdir(os.path.join(args.raw, e))]
    files = [e for e in entries if os.path.isfile(os.path.join(args.raw, e))]
    report = {"raw": args.raw, "temp": args.temp, "layout": None,
              "folders": [], "problems": []}

    def finish(code):
        if os.path.isdir(args.temp):
            with open(os.path.join(args.temp, "_layout.json"), "w") as fh:
                json.dump(report, fh, indent=2)
        print(json.dumps({k: report[k] for k in ("layout", "problems")}, indent=2))
        sys.exit(code)

    if dirs and not files:
        report["layout"] = "classical"
        print("raw/ is in the classical layout; nothing to do.")
        print(json.dumps(report, indent=2))
        return
    if not files:
        report["layout"] = "empty"
        report["problems"].append("raw/ holds no student files")
        print(json.dumps(report, indent=2))
        sys.exit(1)
    if dirs:
        report["layout"] = "mixed"
        report["problems"].append("raw/ holds both files and directories: %s"
                                  % ", ".join(dirs))
        print(json.dumps(report, indent=2))
        sys.exit(1)
    bad = [f for f in files
           if os.path.splitext(f)[1].lower() not in IMAGE_EXT | PDF_EXT]
    if bad:
        report["layout"] = "unknown"
        report["problems"].append("files of an unsupported type: %s" % ", ".join(bad))
        print(json.dumps(report, indent=2))
        sys.exit(1)

    report["layout"] = "flat"
    if os.path.isdir(args.temp) and [e for e in os.listdir(args.temp) if visible(e)]:
        report["problems"].append("%s already exists and is not empty; "
                                  "move it aside and run again" % args.temp)
        print(json.dumps(report, indent=2))
        sys.exit(1)
    os.makedirs(args.temp, exist_ok=True)

    rows = []
    for i, f in enumerate(files, start=1):
        name = "Raw-%03d" % i
        out_dir = os.path.join(args.temp, name)
        os.makedirs(out_dir)
        src = os.path.join(args.raw, f)
        try:
            if os.path.splitext(f)[1].lower() in PDF_EXT:
                n = render_pdf(src, out_dir)
            else:
                n = copy_image(src, out_dir)
            if n == 0:
                report["problems"].append("%s (%s): no pages found" % (name, f))
        except Exception as e:
            n = 0
            report["problems"].append("%s (%s): could not be read: %s" % (name, f, e))
        rows.append((name, f))
        report["folders"].append({"dir": name, "source": f, "pages": n})

    with open(os.path.join(args.temp, "source_map.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["DirName", "SourceFile"])
        w.writerows(rows)
    with open(os.path.join(args.temp, "roll_map.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["DirName", "RollNo"])
        for name, _ in rows:
            w.writerow([name, ""])

    finish(1 if report["problems"] else 0)


if __name__ == "__main__":
    main()
