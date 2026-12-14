# Render check image (QA tool only, not part of the product or of docker-compose).
#
# What it is for: Word is not installed on the build computer, so formatted papers are rendered
# here with LibreOffice (.docx -> PDF -> PNG) to look at page size, header, answer lines, option
# layout and fitted tables/pictures, and to run the one test that needs a renderer
# (tests/unit/test_engine_layout.py::test_rendered_pdf_numbering).
# Carlito is metric-compatible with Calibri and Caladea with Cambria, so line breaks match Word
# closely; Noto covers Urdu. Word remains the final check before printing.
#
# Build and use: see scripts/render_check.sh. Run containers with --network none.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      libreoffice-writer-nogui poppler-utils fonts-crosextra-carlito fonts-crosextra-caladea \
      fonts-dejavu-core fonts-noto-core && rm -rf /var/lib/apt/lists/*
