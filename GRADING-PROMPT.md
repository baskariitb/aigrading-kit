Use this prompt once the grade-answer-sheets skill is already installed in
your Claude account. It goes straight to grading and does not check or
change the installed skill. For the first run, use SETUP-PROMPT.md instead.

Connect the present semester's grading folder to a new Claude chat. Then
paste the prompt below.

---

Use the grade-answer-sheets skill installed in my Claude account. Do not
read, compare or propose changes to any SKILL.md file in this folder. Do not
send me a skill proposal.

1. If the grade-answer-sheets skill is not available to you, tell me so and
   stop.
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
