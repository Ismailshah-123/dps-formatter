# Sample Intake: what to send for each paper format

## Brief Summary
For each of your 5–6 paper formats, send the **teacher's original .docx**, the **expected result** (formatted .docx and/or the printed copy as scan or photo), and the **written rules** if any exist. I will survey each one with real tooling and propose one profile per format for you to approve.

## Detailed Summary
Nothing is guessed: each rule in a profile will cite the sample evidence behind it. Printed copies matter because screen and print can differ (fonts, margins, paper size). Use dummy or anonymised content unless you explicitly authorise real papers.

## Per format, please send
1. **Before:** a typical teacher-submitted `.docx` (messy is good).
2. **After:** the correctly formatted version, if one exists, plus the **printed** paper (scan/photo, both sides if duplex).
3. **Name and trigger:** what this format is called and when it applies (subject? grade? exam type? board?).
4. **Rules in your own words**, even rough ("questions bold, marks on the right").

## Questions the samples should answer
- Page: size (A4/Legal/Letter), orientation, margins, columns.
- Font and size for: paper title, school header, instructions, section headings, questions, sub-questions, MCQ options, marks, passages.
- Do headings stay larger/bold, or is everything 12 pt Calibri?
- Bold/italic/underline rules; alignment (justified? marks right-aligned?).
- Line spacing and spacing between questions; indents.
- Question numbering style (`Q1.`, `1.`, `(a)`, `(i)`) and marks style (`[2]`, `(2 marks)`).
- Headers/footers: what must they contain; do teachers write them or should the system add them? **(Adding text is not formatting. Tell me if you need it.)**
- Urdu/Arabic text: font, size, direction, whether it follows the same rules.
- Equations, tables, images and answer lines: any special handling?
- Print issues you saw (what looked wrong after printing).

## What I'll do with them
Run `python -m docx_engine inspect sample.docx` per file → compare with the printed copy → draft one profile per format with each rule marked `confirmed` only after you approve → test on your samples and report what passed.

## Please avoid
Real student data, or confidential live papers, unless you decide to authorise them.
