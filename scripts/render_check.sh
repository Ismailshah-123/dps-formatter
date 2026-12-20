#!/usr/bin/env sh
# Render check (QA tool, not part of the product): builds infra/render/Dockerfile once, then
#   render <dir> <file.docx>  -> <dir>/<file>.pdf plus one PNG per page (60 dpi); prints the
#                                page count and page size. The container has NO network, so a
#                                real paper rendered on the school computer never leaves it.
#   test                      -> runs the tests Windows has to skip: the LibreOffice render test,
#                                POSIX file modes and the worker's time limit (whole files, so
#                                nothing in them is left out). Python packages come from the
#                                built worker image; only pytest is downloaded, once (kept in the
#                                docker volume exam-render-deps). Synthetic papers only.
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
    worker=${WORKER_IMAGE:-exam-formatter-ai-worker-docx:latest}
    MSYS_NO_PATHCONV=1 docker run --rm --user 0 --entrypoint sh -v exam-render-deps:/deps "$worker" -c \
      "cp -a /usr/local/lib/python3.12/site-packages/. /deps/"
    MSYS_NO_PATHCONV=1 docker run --rm -v "$root:/src:ro" -v exam-render-deps:/deps -w /src \
      -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/deps "$IMAGE" sh -c \
      "{ python -c 'import pytest' 2>/dev/null || pip install -q --root-user-action=ignore --target /deps pytest; } &&
       python -m pytest -p no:cacheprovider -q -rs tests/unit/test_engine_layout.py \
         tests/unit/test_encrypted_storage.py tests/unit/test_worker_heartbeat.py"
    ;;
  *) echo "usage: $0 render <dir> <file.docx> | test" >&2; exit 2 ;;
esac
