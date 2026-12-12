---
name: grade-answer-sheets
description: "Grade scanned handwritten answer sheets against a marking rubric. Use when pointed at an exam folder holding a raw/ directory of student answer sheets (one folder per student, or one PDF or JPG per student) and a rubric or marking scheme, and asked to grade them, compute marks, or produce a marks sheet."
---

# Grading scanned answer sheets

Developed by S. Baskar, Department of Mathematics, Indian Institute of
Technology Bombay, September 2026, using Claude.ai.

This skill grades examination answers written by hand and submitted as scanned
images. Questions may be objective (fill in the blank, numerical, MCQ, MSQ),
graded on the final answer only, or subjective, graded by steps. The marking
scheme states which is which. It produces a marks CSV, per-student grading
comments, and a list of cases the instructor must decide.

The skill contains the procedure only. What earns marks is defined entirely by a
separate rubric file for that examination. Never change grading behaviour by
editing this file; change the rubric.

Do not run any stage the instructor has not asked for. Report what a stage would
do, then wait, unless the run is in unattended mode (section 4b).

## 1. What a run needs

1. An exam directory, `exams/<name>/`, containing:
   - `raw/`, a directory of student subdirectories, one per student, each
     holding the scanned pages of that student's answer sheet. Student
     directory names carry the roll number, possibly with a suffix such as
     an email domain. The roll number is the part before "@". This is the
     classical layout. If `raw/` instead holds one file per student, stage 0
     (section 1a) converts it to the classical layout first.
   - `rubric.json` in the exam directory, in the shape of section 8. If the
     exam has several question-paper sets, there is one rubric per set,
     `rubric-<set>.json`, instead (section 3a). If the rubric is missing and
     only a marking-scheme PDF exists, build it from `rubric-template.json`
     at the top of the kit and have the instructor approve it before grading
     anything. Before asking for approval, check that every question entry
     carries the full question text in its `question` field (section 8).
   - `prepared/` and `outputs/`, created empty alongside `raw/` if not
     already present.
2. The kit's `tools/` directory, holding `split_raw.py`, `rename_raw.py`,
   `prepare_pages.py`, `apply_rotations.py`, `select_students.py` and
   `collect_results.py`. Each script accepts `--exam <exam-dir>` to fill in
   its usual paths; see section 9.

Work on the instructor's machine wherever possible. Copy a page image into
the cloud workspace only when it has to be looked at, and copy the rubric and
one student's pages into the cloud workspace only immediately before that
student is graded (section 5).

## 1a. Stage 0, check the layout of raw/

Run `split_raw.py --exam <exam-dir>` and read `Temp/_layout.json`. The
script recognises two layouts.

1. **Classical.** `raw/` holds only subdirectories, one per student. Nothing
   is done. Go to stage 1.
2. **Flat.** `raw/` holds only files, one per student. Each file is either a
   PDF with one or more pages or a single-page image (JPG or PNG). The roll
   number is written on the first page.

Anything else, such as a mixture of files and directories or a file of
another type, is reported and nothing is done. Report it to the instructor
and wait.

For the flat layout, stage 0 has three steps.

1. **Pass 1.** `split_raw.py` puts each file's pages into a folder of its
   own: `Temp/Raw-001`, `Temp/Raw-002`, and so on, as `p01.jpg`, `p02.jpg`,
   and so on. A PDF is split into one JPG per page. Files may have
   different numbers of pages. It writes `Temp/source_map.csv`, recording
   which file became which folder, and `Temp/roll_map.csv` with the columns
   `DirName,RollNo` and the roll numbers left empty. The files in `raw/` are
   never changed.
2. **Read the roll numbers.** Give this task to subagents, about ten
   `Raw-NNN` folders per subagent. The manager does not open these pages
   itself. Each subagent looks at the first page, `p01.jpg`, of each of its
   folders and reads the roll number written on it. The page may be
   sideways or upside down; turn the view, not the file. Do not guess. The
   subagent returns only `{"Raw-NNN": "<roll>"}`, with `"unreadable"` for a
   roll number it cannot read with confidence or a folder that is empty or
   unreadable, and nothing else. The manager writes the returned roll
   numbers into the `RollNo` column of `Temp/roll_map.csv`. If any folder
   is `"unreadable"`, or if two folders carry the same roll number, report
   it to the instructor and wait for the instructor's answer before pass 2.
3. **Pass 2.** Run `rename_raw.py --exam <exam-dir>` and read
   `Temp/_rename.json`. It checks the map first and changes nothing if the
   map is incomplete or inconsistent. Otherwise it renames `raw/` to
   `raw-backup/`, where the original files stay unchanged, creates a new
   `raw/`, and moves each `Temp/Raw-NNN` into it as `raw/<roll>`.

After pass 2, `raw/` is in the classical layout and stage 1 runs on it
without any change.

## 2. Stage 1, prepare the pages

Run `prepare_pages.py --exam <exam-dir>`. It normalises every image and
writes `prepared/<roll>/pNN.jpg`, a `manifest.json` per student, and a
contact sheet `_contact.jpg` showing that student's pages as labelled
thumbnails.

Report to the instructor, by roll number, every file the script could not
read. An empty or corrupt file may mean a lost answer, and only the
instructor can decide what to do about it.

A file can open as a valid JPEG and still contain only noise. If a page
decodes but carries no legible content, report it as unreadable rather than
grading around it.

Preparation is idempotent: a student whose `manifest.json` already has
`"complete": true` is skipped. That flag is written by stage 2, not by this
script, because preparation is not complete until orientation is fixed
(section 3). An interrupted run is finished by simply running the script
again. Use `--force <roll> [<roll> ...]` to re-prepare a specific student
deliberately.

## 3. Stage 2, fix the page orientation

Scanned pages are often sideways, and the direction is not consistent within
one student. Automatic detection is unreliable on handwriting; do not
attempt it.

For each newly prepared student, look at `_contact.jpg` and decide, for
every thumbnail, the counter-clockwise rotation that makes the writing
upright. Allowed values are 0, 90, 180 and 270. The tops of the letters
pointing to the right edge means 90; pointing to the left edge means 270.

Dispatch this in batches of about ten students per subagent, each returning
JSON of the form `{"<roll>": {"p01": 0, "p02": 90}}`. Include every student
in the JSON even when no page needs rotating (an empty object for that
roll), because a roll only counts as prepared once this stage has touched
it. Collect the batches into one file and apply them with
`apply_rotations.py --exam <exam-dir> --json-file <file>`. Then re-read two
or three changed contact sheets to confirm the pages are now upright.

When the exam has several question-paper sets (section 3a), the same
subagent also identifies each student's set, from the same contact sheet,
by the rule the instructor gave. It then returns, for each student, the
rotations and the set label, and nothing else:

    {"<roll>": {"rotations": {"p01": 0, "p02": 90}, "set": "set1"}}

The set is `"undecided"` when the rule cannot be applied with confidence.
Pass only the rotations to `apply_rotations.py`, in its own form
`{"<roll>": {"p01": 0, "p02": 90}}`, and write the sets into `sets.json`
(section 3a).

`apply_rotations.py` writes `"complete": true` to each included student's
manifest last, after rotation. This is what makes that student prepared: a
student appears as ready for grading only after both normalisation and
rotation are done.

The scripts rotate by quarter turns only. A page photographed at a slant
stays slanted. Say so rather than claiming orientation is fixed.

## 3a. Several question-paper sets

An exam may use more than one question-paper set. The skill does not detect
this by itself. The instructor says so, names the sets, and states how a
student's set is recognised on the answer sheet, for example by the order of
the question types.

1. Write one rubric per set from the instructor's marking scheme:
   `rubric-<set>.json`, for example `rubric-set1.json` and
   `rubric-set2.json`. Have the instructor approve each one.
2. Each student's set is identified in stage 2 by the rotation subagent
   (section 3), not by the manager. Record the sets it returns in
   `<exam-dir>/sets.json` as `{"<roll>": "<set>"}`. A student whose set is
   `"undecided"` is not graded. Report it to the instructor.
3. In stage 4, give each grader only the rubric of its student's set.
4. In stage 5, collect each set separately. The marks go to
   `outputs/marks-<set>.csv`, one file per set.

When there is only one set, none of this applies. The names stay
`rubric.json` and `marks.csv`, and there is no `sets.json`.

## 4. Stage 3, calibrate

Calibration is the first grading step of every exam. A few students are
graded first, the instructor checks the results, and the corrections are
added to the rubric. Only then is the rest graded. Skip this stage only if
the instructor says the rubric is already calibrated.

1. Before grading anything, tell the instructor: "The first step is
   calibration of the rubric. A few students are graded first. You check
   the results, and your corrections are added to the rubric. The rest of
   the students are graded after that."
2. Ask the instructor two questions, as an options prompt if the interface
   offers one, otherwise as plain text:

       Number of students for calibration: [default 5; 3 to 5]
       Choice of students: [chosen at random | roll numbers given by the instructor]

   If the instructor chooses to give roll numbers, wait for them. If the
   choice is random, pick them at random from the prepared students. With
   several question-paper sets, include at least one student of each set.
3. Grade those students by graders, exactly as in section 5. The manager
   does not grade them itself.
4. Collect the results (section 7). Tell the instructor that calibration
   grading is done and which roll numbers were graded. Show the awarded
   steps and the evidence for each. Ask for corrections, and wait.
5. Add each correction to the rubric as a worked example, in the step's
   `examples` list, phrased as what does and does not earn that step. When
   a correction shows a criterion was too loose, rewrite the criterion to
   say what forfeits the step, not only what earns it. A criterion that
   only describes the correct answer will be satisfied by an answer that
   is nearly correct.
6. Tell the instructor that calibration is complete and the rubric is
   updated. Only then ask for the batch numbers of section 4a.

## 4a. Grading happens in batches

The instructor grades in sittings, not all at once. The marks CSV is the
record of who has already been graded: a roll number present in it counts as
graded, and a roll number absent from it does not.

An instruction to grade takes up to three numbers:

- batch size;
- number of batches;
- time gap between batches, in hours.

For a new exam, ask this only after calibration (section 4) is complete.
Before starting, ask for these three numbers as an options prompt, not a
chat question, if the interface offers one; otherwise ask as plain text in
the same three-field shape. State the default for each field, and give the
instructor a field to enter a number for each:

    Batch Size: [default 5]
    Number of Batches: [default 4]
    Time Gap between Batches (hours): [default 0, no gap]

Do not start grading until the instructor has answered, whether by entering
numbers or accepting the defaults. This asking step runs once, before the
first firing of a run; once a run is in progress under a time gap (section
4b), later firings never ask, and simply use the numbers already settled
on.

The batch is the checkpoint. The marks CSV is updated only after all
students in a batch are graded, so a batch interrupted partway must be
graded again. Keep the batch small for that reason. Ten is a sensible
upper limit.

Two numbers mean students-per-batch and number-of-batches, and the total
graded is their product, students-per-batch times number-of-batches, never
students-per-batch split across that many batches. State the interpretation
back in one line before starting, for example: "grading 5 students per
batch, 4 batches, 20 students total, run once."

For each batch:

1. Run `select_students.py --exam <exam-dir> --count N --out selected.txt`.
   Read the roll numbers from `selected.txt`, not from the console (section
   9 explains why). It lists the next N roll numbers that are prepared and
   not yet in the CSV, in roll-number order.
2. Grade exactly those students (section 5). Before the first grader of
   the batch starts, list the contents of the temporary directory (`/tmp`)
   and keep that listing.
3. After every grader of the batch has finished, and before collecting,
   list `/tmp` again and compare it with the listing from step 2. The only
   new entries allowed are the private folders `/tmp/<roll>/` of the
   students in this batch (section 5, rule 7). Any other new file or folder
   means a grader wrote into a shared place and may have read another
   student's page. In that case, do not report the batch as graded: tell
   the instructor which graders broke the rule, and have each affected
   student's decisions checked against that student's own pages before
   the marks are reported.
4. Run `collect_results.py --exam <exam-dir> --results <dir> --summary-out
   <file>`. Read the batch outcome from that JSON file, not the console. It
   adds the batch's rows to the CSV and leaves every existing row untouched.
   With several sets, put each student's result JSON in a results directory
   for that student's set, and run the script once per set with
   `--set <set>` (section 3a).

Never rewrite the CSV from scratch, and never grade a student who is already
in it unless the instructor asks for a regrade. `select_students.py --exam
<exam-dir> --status` reports how many students are prepared, graded, and
remaining.

If the instructor gives roll numbers instead of a number, grade those and
skip the `select_students.py` step.

## 4b. Unattended mode and repetition

A time gap greater than zero turns a grading instruction into a chain of firings, each
one batch of batches as defined above. Unattended mode applies to every
firing in the chain:

1. Never ask the instructor a question. Where the interactive procedure
   would ask, choose the safer default, raise a flag instead (section 6,
   rule 8 and rule 6), and continue.
2. At the end of each firing, report what section 7 asks for.
3. Book the next firing, H hours later, at the **start** of the current
   firing, not at its end. This way, if a firing is cut short, the chain is
   not broken: the next firing was already booked and will simply find less
   work waiting.
4. A firing that finds nothing left to grade (`select_students.py --status`
   reports zero remaining) reports that and does not book another firing.
   The chain stops there.
5. A firing that cannot reach the instructor's machine does nothing and is
   not an error. The next firing in the chain finds the same work waiting.

## 5. Stage 4, grade

The reviewers that judge a student's pages run in a workspace with no access
to the instructor's filesystem. Before grading a student, copy that
student's prepared pages and the rubric into the workspace. With several
question-paper sets, this is the rubric of that student's set, as recorded
in `sets.json` (section 3a). Do this one
student at a time, immediately before that student is graded, never for a
whole batch at once.

One subagent per student. Give each subagent the rubric, the copied pages of
that student, and the judging rules in section 6. A subagent must see one
student only, so that no student's marks are influenced by another's.

Give a grader only the rubric, the student's pages, the judging rules and
operational instructions (where the files are, the private temporary
folder, and the format of the result). Never add your own views, examples
or interpretations. Marking guidance reaches a grader only through the
rubric, after the instructor has approved it.

Each subagent returns one JSON file, `<roll>.json`:

    {"roll": "<roll>",
     "questions": {
       "Q1": {"variant": "standard",
              "attempted": true,
              "answer": "final answer as written",
              "steps": {"A": {"award": true, "evidence": "one sentence"}},
              "flags": []}},
     "pages_used": {"Q1": ["p01"]},
     "notes": ""}

Rules for the subagent's own work:

1. Read every page of the student before judging anything. An answer may run
   across pages, may appear out of order, and one image may hold only a fragment.
2. Some pages are photographs of the printed question paper. Ignore them. They
   are not answers and earn nothing.
3. Identify which question each piece of work belongs to. Record the page ids in
   `pages_used`. If a question has no work at all, set `attempted` to false and
   award nothing. This is not a flag; nothing is uncertain.
4. Where the rubric offers several variants for a question, choose the variant
   the student's route matches, name it in `variant`, and judge that variant's
   steps. If no variant matches, judge nothing and raise a flag.
5. Write one sentence of evidence for every step, awarded or not, saying what in
   the student's work decided it. Quote or describe the actual line relied on.
6. Never compute a total. The collector computes marks from the award flags.
7. Write every temporary file (crops, enlargements, contrast-adjusted copies,
   scripts) only into a private folder named by the student's roll number in
   the temporary directory, for example /tmp/<roll>/. Never write into a
   shared folder such as /tmp itself. Graders run in parallel, and a shared
   file name can make one grader read another student's page. State the
   folder used in `notes`.
8. Record in `answer` the student's final answer to each question, exactly
   as written, copied briefly. Leave it empty if there is no final answer.
   It is used to check that the same answer receives the same mark for
   every student (section 7).

## 6. Judging rules

These rules govern how a page is read and how every award decision is
recorded. They are repeated in the rubric's `policy.judgement_rule` and the
two must agree.

What earns marks in a particular exam is not set here. It is set by the
rubric: each question's `type`, its step criteria and its `award_policy`.
Examples are the accepted range of a numerical answer, the rule for an MCQ
with more than one option ticked, the MSQ rule for partial credit, and how
a final answer written without justification is marked. These may differ
from question to question, exam to exam and instructor to instructor. The
grader applies them as the rubric states them.

1. Judge mathematical content, not wording. Never match text word by word.
2. Notation, symbols, variable names, order of the argument and level of detail
   may all differ from the marking scheme.
3. Award a step when the student's work contains the mathematical idea the
   criterion describes, reached by any correct route.
4. Do not award a step for wording that resembles the scheme but is
   mathematically wrong or empty.
5. Do not deny a step for correct content expressed differently.
6. When the route is correct but no honest correspondence with a step can be
   made, award nothing for that step and raise a flag describing the route in
   one sentence.
7. When a question prescribes a particular method, award only those steps the
   student establishes by that method, award nothing for steps established by
   another route, and raise a flag. The rubric names such questions in
   `policy.prescribed_method_questions`.
8. When the handwriting cannot be read with confidence, do not guess. Raise a
   flag.
9. Every step is all or nothing at its stated value. No fraction of a step is
   ever awarded.
10. Steps are judged independently. A later step may be awarded even when an
    earlier step in the same question was not.
11. Work the student has struck out, scored through or cancelled is withdrawn
    and earns nothing. Grade only what stands on the page. Never quote
    struck-out work as the reason for awarding a step. If a required statement
    appears only inside struck-out work, the step is not awarded.
12. Naming a theorem, a definition or a rule is not using it. When a criterion
    requires a statement or a derivation, the step is awarded only when that
    statement or derivation is present and correct. The name alone earns
    nothing, and a theorem applied without its hypotheses verified earns
    nothing.
13. A flag records genuine uncertainty only. When the content is wrong, deny the
    step. Never award a step and flag it as wrong. A flag never replaces a
    decision that the grader can make from the page.

## 7. Stage 5, collect and report

Write each student's result JSON in the working workspace first. Run
`collect_results.py` there, against that workspace's copy of the rubric and
results. Only after it has written `marks.csv`, `GradingComments/`,
`review.md`, `answers.csv` and `consistency.md` in the workspace, copy them
back into the instructor's `outputs/` directory. If the connection to the instructor's machine drops,
the grading already done is not affected; only the copy-back is delayed
until the connection returns, so a dropped connection never loses a result.

`collect_results.py` recomputes every mark from the award flags and the
rubric. It never trusts a total written by a grader.

It writes six things.

1. `marks.csv`, one row per roll number, one column per labelled step, one
   column per question total, and a grand total. CSV, not a spreadsheet file.
   The file is never rewritten from scratch. Rows already in it are kept as
   they are, rows for newly graded students are appended, and a student
   graded again replaces that student's own row rather than adding a second
   one. If the existing file has different columns, the script refuses to
   write and says so; that means the rubric changed shape and the instructor
   must decide what to do.

   Grading the same exam from two machines against one `marks.csv` is fine
   provided the two runs do not overlap in time. The merge is a read, then a
   modify, then a write; it is not atomic, so two runs writing at the same
   moment can lose one of the two sets of rows.
2. `GradingComments/<roll>.md`, one file per student, placed in `outputs/`.
   Every student who was graded gets a file. Each file gives the reason for
   every step, awarded and not awarded alike, the variant used, the flags
   for each question, the pages used, any note about the scans, and the
   total.
3. `review.md`, every flag grouped by roll number.
4. `answers.csv`, every student's final answer to every question, as the
   grader recorded it, with the mark given. Merged across batches like the
   marks file.
5. `consistency.md`, every question where students wrote the same answer
   but received different marks. Answers are compared after removing
   spaces and ignoring capital letters. It is rebuilt from all answers
   recorded so far. The instructor decides each listed case once; the
   decision goes into the rubric's `examples`, and the affected students
   are graded again, so that the same answer gets the same mark.
6. `summary.json`, machine-readable: which students were graded this batch,
   how many rows the CSV now has in total, how many flags this batch
   raised, and how many groups `consistency.md` lists. Read this, not the
   console, to decide what to report.

With several question-paper sets (section 3a), run the script once per set
with `--set <set>`. The files become `marks-<set>.csv`, `review-<set>.md`,
`answers-<set>.csv`, `consistency-<set>.md` and `summary-<set>.json`.
`GradingComments/` is shared by all sets. Copy every set's files back to
`outputs/`.

Then tell the instructor, briefly:

1. how many students were graded and the mark range,
2. how many cases are in `review.md` and what kinds,
3. how many groups are in `consistency.md`,
4. any student whose pages were unreadable or missing.

Do not summarise individual students unless asked. Present the result as a first
pass with reasons attached, not as final marks.

## 8. The rubric file

    {"exam": "...", "total_marks": 10,
     "policy": {"step_award": "...", "steps_independent": true,
                "judgement_rule": ["..."],
                "prescribed_method_questions": {"Q4": "..."}},
     "questions": [
       {"id": "Q1", "marks": 2,
        "question": "full text of the question",
        "type": "subjective",
        "award_policy": "...",
        "variants": [
          {"name": "standard",
           "steps": [{"id": "A", "marks": 0.5,
                      "criterion": "what earns this half mark",
                      "credit_if_implied": false,
                      "examples": []}]}]}]}

Notes.

1. Every variant of a question must carry the same step identifiers and values,
   so that all students are graded against the same slots.
2. `credit_if_implied` true means the step is awarded when the idea is used
   correctly anywhere, without being stated separately.
3. A criterion that names specific numbers or objects is one instance of a
   general requirement. Accept any valid instance unless the criterion says
   otherwise.
4. `examples` holds instructor corrections gathered during calibration. Read
   every example of a step before deciding that step.
5. Build a new exam's rubric from `rubric-template.json` at the top of the
   kit, not from an old exam's rubric.
6. `type` is `objective` or `subjective`, as stated in the marking scheme.
   An objective question is graded on its final answer only. A subjective
   question is graded by its steps.
7. `award_policy` holds this exam's rules for awarding marks on the
   question (section 6). If the marking scheme does not settle a rule the
   question needs, ask the instructor before grading and record the answer
   here.
8. `question` holds the full statement of the question, copied from the
   question paper. It includes every given equation, set, matrix and
   option. The grader needs it to judge an answer written in a form
   different from the key, for example an answer that refers to an
   equation or a set given in the question. For a subjective question, the
   grader also needs it to check a valid method or step that differs from
   the marking scheme against the data given in the question. A rubric with
   an empty `question` field is not ready for grading.

## 9. Script specifications

All six scripts accept `--exam <exam-dir>` as a shorthand that fills in
their usual path arguments from the layout in section 1; any path argument
given explicitly overrides the shorthand. All six retry a failed file read
once before reporting a problem, because a folder synced by a cloud drive
can hold a file as a placeholder that fails its first read with an OS error
and succeeds on retry.

`split_raw.py --exam <exam-dir>`
Stage 0, pass 1. Reports the layout of `raw/` in `Temp/_layout.json`:
classical, flat, or something it cannot handle. For the flat layout,
creates `Temp/Raw-NNN/` for each file in `raw/` in name order, splits a PDF
into `p01.jpg`, `p02.jpg`, ..., copies a JPG unchanged as `p01.jpg`,
converts a PNG to JPG, and writes `Temp/source_map.csv` and an empty
`Temp/roll_map.csv`. Never modifies the files in `raw/`. Refuses to run if
`Temp/` already holds files. Renders PDF pages with PyMuPDF if installed,
otherwise with `pdftoppm`.

`rename_raw.py --exam <exam-dir>`
Stage 0, pass 2. Checks `Temp/roll_map.csv` and changes nothing if a folder
is missing from it, a roll number is empty, repeated or not a valid folder
name, or `raw-backup/` already exists. Otherwise renames `raw/` to
`raw-backup/`, creates a new `raw/`, and moves each `Temp/Raw-NNN` to
`raw/<roll>`. Writes the outcome to `Temp/_rename.json`.

`prepare_pages.py --exam <exam-dir> [--students ...] [--force <roll> ...]`
Applies the EXIF orientation tag, resizes so the longer side is 1600 pixels,
enlarges anything below 1400, saves JPEG quality 88 as
`prepared/<roll>/pNN.jpg`, writes `manifest.json` per student with the
original name, sizes and applied rotation of every page, writes a labelled
thumbnail contact sheet `_contact.jpg`, and writes `prepared/_report.json`
listing every unreadable file. Never modifies the source images. Skips a
student whose manifest already has `"complete": true`, unless that student's
roll is passed to `--force`.

`apply_rotations.py --exam <exam-dir> --json-file <file>`
Reads `{"<roll>": {"pNN": degrees}}`, rotates the prepared pages
counter-clockwise by those amounts, records the cumulative rotation in the
manifest, rebuilds the contact sheet, and writes `"complete": true` to the
manifest of every roll named in the input, last.

`select_students.py --exam <exam-dir> --count N --out <file>`
Writes the next N roll numbers that are prepared (`"complete": true`) and
absent from the marks CSV, one per line, to `--out`, in addition to printing
them; read the file, not the console. With `--exam`, a roll number in
`outputs/marks.csv` or in any `outputs/marks-<set>.csv` counts as graded.
With `--status` instead of `--count`,
it reports the number prepared, graded and remaining. It changes nothing.

`collect_results.py --exam <exam-dir> --results <dir> --summary-out <file>`
Reads `<results>/*.json` and recomputes every mark from the award flags and
the rubric. Merges into `outputs/marks.csv`, keeping existing rows,
appending new ones and replacing the row of any student graded again.
Writes one Markdown file per student into `outputs/GradingComments`, and
`outputs/review.md` as the list of flags grouped by roll number. Merges each
student's recorded final answers into `outputs/answers.csv` and rebuilds
`outputs/consistency.md`, the list of identical answers with different
marks. Also writes
`--summary-out` as a short JSON summary of the run; read that file, not the
console, to report the batch outcome. It produces no spreadsheet file.
With `--set <set>`, it uses `rubric-<set>.json` and writes
`marks-<set>.csv`, `review-<set>.md`, `answers-<set>.csv`,
`consistency-<set>.md` and `summary-<set>.json` instead.