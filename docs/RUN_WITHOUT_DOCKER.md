# Running on one computer, without Docker

The full platform needs PostgreSQL, Redis and a virus scanner, which a school desktop
usually cannot run. The formatting engine itself needs none of them — only Python and two
packages — so the exam cell can format papers today.

## What you need

- Windows with Python 3.12 or newer. Get it from <https://www.python.org/downloads/> and
  tick **Add python.exe to PATH** during setup.
- Nothing else. No Docker, no database, no internet connection after the first run.

## Steps

1. Put your Word papers in a folder called `papers` next to `run_local.ps1`.
2. Double-click **Format papers.bat**.
3. The first run takes about a minute while it sets itself up. After that it is quick.

Results appear in `formatted`:

| Folder | What it means |
|---|---|
| `ready\` | Formatted, and every automated check passed |
| `needs_review\` | Formatted, but a person must compare it with the original in Word |
| `reports\` | One JSON report per paper, saying exactly which checks ran |
| `summary.csv` | One row per paper — open it in Excel |

A paper that **fails** verification produces no file at all. That is deliberate: the engine
never hands over a paper it could not prove it had preserved.

## Choosing the house style

```powershell
.\run_local.ps1 -Template dps_senior_v1 -Title "Mid-Year 2026-27 Class IX"
```

| Template | For |
|---|---|
| `dps_senior_v1` | Classes IX–XI science and Chemistry |
| `dps_junior_v1` | Junior and general papers |
| `dps_large_print_v1` | Large-print papers (sizes are left as the teacher set them) |
| `dps_shared_layout_v1` | Only the rules both rule books agree on |

`-Title` is the text for the page header. Without it the header is left alone and the paper
is listed as needing review, which is safe but means more papers to check.

Or point at an approved profile file:

```powershell
.\run_local.ps1 -Profile profiles\dawood_public_school\shared_layout_v1.json
```

## What comes out

Papers are set on **Legal paper, 12240 × 20160 twips**, portrait, with side margins of
1134. A section the teacher set to landscape keeps its own size and the paper is listed for
review, so nothing is silently printed at the wrong size.

## Important limits

**This is a local tool, not the school deployment.** It has no sign-in, no audit log, no
encryption and no virus scanning. Use it on one person's own computer, for papers that
person is already allowed to handle. Do not put it on a shared server or a shared drive.

**Always open a formatted paper in Word and compare it with the original before printing.**
The automated checks are a safety net, not a guarantee, and Microsoft Word compatibility
has never been formally tested — only LibreOffice.

The original file is never modified. Everything is written into the output folder.

## If something goes wrong

| Message | What to do |
|---|---|
| `Python was not found` | Install Python and tick "Add python.exe to PATH", then open a new window |
| `running scripts is disabled` | Use **Format papers.bat** instead of the `.ps1` directly |
| `ERROR (PackageError)` on a paper | That file is not a readable .docx — open it in Word and save it again |
| A paper is in `needs_review` | Open `summary.csv` to see the reason, then check it in Word |

## Running the tests

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest tests -q -m "not pg and not slow"
```

Tests needing PostgreSQL or LibreOffice are skipped automatically; the rest run anywhere.
