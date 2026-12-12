Make a copy of the AIGrading-Kit folder and rename it for the present
semester. Connect the renamed folder to a new Claude chat. Then paste the
prompt below. The same prompt works for the first run and for every later
run.

---

Read README.md and SKILL.md in this connected folder.

1. Check whether a skill named grade-answer-sheets is available to you.
   - If it is not, send me a skill proposal built from SKILL.md. Tell me to
     click Save on the card, and wait until I say it is saved.
   - If it is, compare its text with SKILL.md in this folder. If they
     differ, tell me where, send me a proposal built from SKILL.md, and wait
     until I say it is saved. If they are the same, go to step 2.
2. Check that python3 and Pillow are available in a shell you can use for
   this folder. If any answer sheet is a PDF, also check for PyMuPDF or
   pdftoppm. If anything is missing, say exactly how to install it, and stop.
3. List the exam folders in exams/ and ask me which one to grade. If I name
   a new exam, create it as a copy of exams/EXAMPLE/. Then tell me to put
   the answer sheets in its raw/ folder and the marking scheme beside it,
   and wait.
4. For the chosen exam, follow the grade-answer-sheets skill from stage 0.
   Before building the rubric, ask me whether the exam has more than one
   question-paper set and how each set is recognised. Also ask about any
   marking rule the marking scheme does not settle.
5. Run the grader subagents in the foreground, not in the background. Start
   all graders of a batch together, so that they run in parallel.
