#!/usr/bin/env sh
# Render check (QA tool, not part of the product): builds infra/render/Dockerfile once, then
#   render <dir> <file.docx>  -> <dir>/<file>.pdf plus one PNG per page (60 dpi); prints the
#                                page count and page size. The container has NO network, so a
#                                real paper rendered on the school computer never leaves it.
#   test                      -> runs the renderer-dependent pytest
#                                (test_engine_layout.py::test_rendered_pdf_numbering) inside the
#                                image. It downloads the Python dependencies from PyPI and uses
#                                the repository's synthetic papers only.
# Never commit rendered real papers.
#
# Usage (Git Bash / Linux / macOS, from the repository root):
#   sh scripts/render_check.sh render ./out ./out/synthetic.docx
#   sh scripts/render_check.sh test
set -eu
IMAGE=exam-render:local
host_path() { (cd "$1" && { pwd -W 2>/dev/null || pwd; }); }  # Windows path under Git Bash
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker build -t "$IMAGE" infra/render
case "${1:-}" in
  render)
    dir=$(host_path "$2")
    name=$(basename "$3" .docx)
    MSYS_NO_PATHCONV=1 docker run --rm --network none -v "$dir:/w" -w /w "$IMAGE" sh -c \
      "soffice --headless --convert-to pdf --outdir /w '/w/$name.docx' >/dev/null 2>&1 &&
       pdfinfo '$name.pdf' | grep -E 'Pages|Page size' && pdftoppm -r 60 -png '$name.pdf' '$name'"
    ;;
  test)
    root=$(host_path .)
    MSYS_NO_PATHCONV=1 docker run --rm -v "$root:/src:ro" -w /src -e PYTHONDONTWRITEBYTECODE=1 \
      "$IMAGE" sh -c \
      "deps=\$(python -c \"import tomllib; print(chr(10).join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))\") &&
       echo \"\$deps\" > /tmp/req.txt && echo pytest >> /tmp/req.txt && echo httpx >> /tmp/req.txt &&
       pip install -q --root-user-action=ignore -r /tmp/req.txt &&
       python -m pytest -p no:cacheprovider -q tests/unit/test_engine_layout.py -k rendered -rs"
    ;;
  *) echo "usage: $0 render <dir> <file.docx> | test" >&2; exit 2 ;;
esac
