# AIGrading Kit

**[Read the user manual](https://baskariitb.github.io/aigrading-kit/)** · [Download the kit (.zip)](https://github.com/baskariitb/aigrading-kit/archive/refs/heads/main.zip)

Developed by S. Baskar, Department of Mathematics, Indian Institute of
Technology Bombay, September 2026, using Claude.ai.

This kit grades scanned handwritten exam answers against a rubric you write
from your marking scheme. Questions may be objective (fill in the blank,
numerical, MCQ, MSQ), graded on the final answer only, or subjective, graded
by steps. It produces a marks CSV with reasons attached, not final marks. It
runs on your own machine, one exam at a time, in batches you control.

## Quickest start

Make a copy of this folder and rename it for the present semester. Connect
the renamed folder to a new Claude chat. Paste the prompt in
`SETUP-PROMPT.md`. On the first run the prompt installs the skill. On later
runs it goes straight to grading.

## Folder layout

    AIGrading-Kit/
      README.md
      requirements.txt     Python libraries (pip3 install -r requirements.txt)
      SETUP-PROMPT.md
      SKILL.md
      rubric-template.json
      tools/
          split_raw.py
          rename_raw.py
          prepare_pages.py
          apply_rotations.py
          select_students.py
          collect_results.py
      exams/
          EXAMPLE/
              raw/            put the answer sheets here (see below)
              prepared/       written by prepare_pages.py
              outputs/        marks.csv, review.md, GradingComments/
          <your-exam-name>/  created from EXAMPLE when you set up an exam

## Answer sheets in raw/

Either layout is accepted.

1. One subdirectory per student, named by roll number, holding that
   student's scanned pages as images.
2. One file per student, either a PDF with one or more pages or a
   single-page JPG or PNG. The roll number must be written on the first
   page.

For the second layout, stage 0 splits each file into pages, reads the roll
numbers, and converts `raw/` into the first layout. The original files are
kept unchanged in `raw-backup/`.

## Several question-paper sets

If an exam uses more than one question-paper set, tell Claude so, name the
sets, and say how a set is recognised on the answer sheet, for example by
the order of the question types. Claude then writes one rubric per set,
`rubric-<set>.json`, grades each student against the rubric of that
student's set, and writes one marks file per set, `marks-<set>.csv`.

## The skill lives in your Claude account, not in this folder

`SKILL.md` is the procedure. Claude does not read it from disk on its own;
the setup prompt sends you a proposal built from it, and only your click on
Save installs it as a skill in your account. If you ever change `SKILL.md`
in this folder, you must send yourself a new proposal and save it again for
the change to take effect.

## Building a rubric from a marking scheme

Start from `rubric-template.json`. For every question in the marking scheme,
add one entry with a `standard` variant and one step per mark-earning
criterion. Set the question's `type` to objective or subjective. Write this
exam's marking rules for the question in its `award_policy`, for example the
accepted numerical range, the MSQ partial-credit rule, the rule for an MCQ
with more than one option ticked, or how a final answer without
justification is marked. These rules belong to the exam and the instructor,
not to the skill. Write each criterion so it states what forfeits the step, not
only what a correct answer looks like, since a criterion that only describes
the correct answer is satisfied by an answer that is nearly correct. Leave
`examples` empty; it fills in during calibration, from your own corrections.
Where a question can be solved by more than one valid method, add one
variant per method with the same step identifiers and values. Where a
question requires one specific method, name it in
`policy.prescribed_method_questions`.

## How to run

A grading instruction is one sentence, for example: "grade 5 students",
"grade 5 students per batch, 4 batches", or "grade 5 students per batch, 4
batches, repeat every 6 hours". Two numbers mean students-per-batch and
number-of-batches, and the total graded is their product. Defaults: 5
students per batch, 4 batches, no repeat.

The first grading run for a new exam calibrates first, on 3 to 5 students,
before grading anything else. Skip calibration only by saying the rubric is
already calibrated.

## Outputs

Inside `exams/<name>/outputs/`: `marks.csv` (one row per student, one column
per step, a total), `GradingComments/<roll>.md` (the reason for every step),
`review.md` (cases flagged for your decision), `answers.csv` (every
student's final answer to each objective question, as written, with the
mark given), `consistency.md` (every objective question where the same
written answer received different marks), and `summary.json` (what the
last batch did, for the skill's own use). With several question-paper sets,
each file except `GradingComments/` has one copy per set, for example
`marks-<set>.csv`. `GradingComments/` is shared by all sets.

## Known limits

Marks are a first pass with reasons attached, not final marks; read
`review.md` and spot-check before entering marks anywhere official.

Orientation is fixed by quarter turns only. A page photographed at a slant
stays slanted.

The machine this folder is connected to must stay awake and connected for a
run to finish; a dropped connection delays the copy-back of results but does
not lose any grading already done.

Mark this kit's folder "Available offline" in Google Drive before running
it. Google Drive holds a synced folder's files as placeholders until first
opened, and the first read of such a file can fail once with an error
mentioning a resource deadlock; the scripts retry once automatically, but
marking the folder available offline avoids the delay entirely.

Grading the same exam from two machines against one `marks.csv` is fine
provided the two runs do not overlap in time. The merge is not atomic, so
two runs writing at the same moment can lose one of the two sets of rows.

## License

MIT License; see `LICENSE`. Answer sheets, roll numbers and marks are
student data: keep your own exam folders private and never add them to a
public copy of this kit.
