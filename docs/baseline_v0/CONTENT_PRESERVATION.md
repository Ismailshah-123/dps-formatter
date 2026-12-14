# Content Preservation Contract

## 1. Absolute requirement
The system changes formatting only. It must not change the meaning or content of the exam paper.

Forbidden:
- Rewrite, paraphrase, summarize, translate, spell-correct, grammar-correct, or regenerate text.
- Add/remove questions, options, marks, instructions, answers, captions, or footnotes.
- Reorder any content.
- Recalculate or modify marks in the document.
- Change punctuation, capitalization, numbering, symbols, formulas, language, or whitespace that is meaningful to layout/content.
- Use an LLM to create a new document from extracted text.

## 2. Implementation approach
- Operate on a copy of the original DOCX package.
- Use deterministic formatting operations on existing WordprocessingML runs/paragraphs/styles.
- Prefer changing styles or run properties rather than reconstructing the document from plain text.
- Keep original package parts not explicitly changed.
- Preserve images, tables, equations, hyperlinks, fields, headers, footers, section breaks, page breaks, and relationships.
- Do not strip unknown XML parts. If the document contains a construct the implementation cannot guarantee to preserve, stop and explain the limitation.
- Keep the original file immutable until retention cleanup.

## 3. Validation
Use layered checks:
1. Extracted text sequence comparison (paragraphs and tables in reading order).
2. Structural inventory comparison (paragraph/table counts, section count, drawings, relationships, hyperlinks, equations/OMML, fields, headers/footers, page/section breaks where inspectable).
3. Package-part comparison; only approved formatting-related XML parts may differ.
4. Test fixtures with known difficult features.
5. Manual visual verification of representative output in Microsoft Word and LibreOffice.

Important: `python-docx` may not expose every OOXML feature and a simple text comparison is not enough to prove preservation. Treat validation as a safety net, not a mathematical guarantee. Any mismatch or unsupported structure must block the “ready” status.

## 4. UI status vocabulary
- **Formatted — checks passed:** supported validation checks passed; still visually inspect before printing.
- **Needs manual review:** a construct is unsupported or a warning needs attention.
- **Failed — no ready output:** content/structure validation failed or processing errored.

Never display “100% unchanged” unless the validation method actually supports that claim. Prefer “Automated content checks passed.”
