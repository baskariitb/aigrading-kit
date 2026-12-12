# EXAMPLE exam

This is the empty scaffold copied to create a new exam. It holds no student
data.

    raw/            put the students' answer sheets here, in either layout:
                    - one subdirectory per student, named by roll number,
                      for example 23B0021@iitb.ac.in, each holding that
                      student's scanned pages as images; or
                    - one file per student, either a PDF with one or more
                      pages or a single-page JPG or PNG, with the roll
                      number written on the first page. Stage 0 converts
                      this layout into the first one and keeps the
                      original files in raw-backup/.
    prepared/       left empty here; prepare_pages.py writes into it
    outputs/        left empty here; collect_results.py writes into it

Put the marking scheme beside this README. The exam's rubric goes at
`rubric.json`, beside this README, built from `rubric-template.json` at the
top of the kit. If the exam has several question-paper sets, there is one
rubric per set instead, `rubric-<set>.json`.
