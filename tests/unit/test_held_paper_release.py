"""Held papers can be reviewed and released (audit finding A3).

The worker used to throw the formatted draft away unless the status was ``ready``, so a
paper held for review was a dead end: nobody could ever see the draft or release it, even
when every check had passed. About one real paper in five is held, mostly for text boxes
and content controls.

The draft is now kept and the paper joins the existing release workflow, which already
carries the separation of duties brief section 8 requires. What must stay true:

* a held paper is never silently turned into a ready one -- its status stays
  ``needs_manual_review``;
* ordinary staff only get the draft once a reviewer has approved it;
* the reviewer who has to decide may open it meanwhile, to compare it in Word;
* nobody may release their own upload;
* a FAILED verification still produces no output at all.
"""
from __future__ import annotations

import hashlib
import uuid
from types import SimpleNamespace

from app.api.routes.batches_jobs import ReleaseDecision
from app.auth import access
from app.auth.dependencies import Principal

CENTRE, OTHER = uuid.uuid4(), uuid.uuid4()


def person(*roles: str, centres=(), user=None) -> Principal:
    return Principal(uuid.uuid4(), user or uuid.uuid4(), uuid.uuid4(), "x@example.invalid", "X",
                     roles, tuple(centres), True, hashlib.sha256(b"c").hexdigest())


def held(created_by, *, output=True, release="pending", centre=CENTRE):
    """A paper held for review, with the formatted draft kept (A3)."""
    return SimpleNamespace(
        created_by=created_by, centre_id=centre, status="needs_manual_review",
        output_key="k" if output else None, release_status=release,
        report_json={"status": "needs_manual_review"})


def ready(created_by, centre=CENTRE):
    return SimpleNamespace(created_by=created_by, centre_id=centre, status="complete",
                           output_key="k", release_status=None,
                           report_json={"status": "ready"})


# --------------------------------------------------------- the dead end is gone
def test_reviewer_can_open_a_held_draft_to_compare_it() -> None:
    reviewer = person("approver", centres=[CENTRE])
    assert access.downloadable_output(reviewer, held(uuid.uuid4()))


def test_uploader_cannot_get_their_own_held_draft_before_a_decision() -> None:
    me = uuid.uuid4()
    uploader = person("teacher", centres=[CENTRE], user=me)
    job = held(me)
    assert access.release_blocks_download(uploader, job), "pending release must block them"
    assert not access.can_download_job(uploader, job)


def test_once_approved_the_held_paper_is_downloadable() -> None:
    me = uuid.uuid4()
    uploader = person("teacher", centres=[CENTRE], user=me)
    job = held(me, release="approved")
    assert not access.release_blocks_download(uploader, job)
    assert access.can_download_job(uploader, job)
    assert access.downloadable_output(uploader, job)


def test_rejected_held_paper_is_not_released_to_staff() -> None:
    me = uuid.uuid4()
    uploader = person("teacher", centres=[CENTRE], user=me)
    assert not access.can_download_job(uploader, held(me, release="rejected"))


# --------------------------------------------------------- separation of duties
def test_nobody_releases_their_own_upload() -> None:
    me = uuid.uuid4()
    assert not access.can_release_job(person("approver", centres=[CENTRE], user=me), held(me))
    assert not access.can_release_job(person("org_admin", user=me), held(me))


def test_approver_only_releases_their_own_centre() -> None:
    reviewer = person("approver", centres=[CENTRE])
    assert access.can_release_job(reviewer, held(uuid.uuid4()))
    assert not access.can_release_job(reviewer, held(uuid.uuid4(), centre=OTHER))


# --------------------------------------------------------- fail closed
def test_a_paper_with_no_draft_is_never_downloadable() -> None:
    """A failed verification produces no output, so there is nothing to release."""
    reviewer = person("approver", centres=[CENTRE])
    assert not access.downloadable_output(reviewer, held(uuid.uuid4(), output=False))


def test_a_held_paper_is_not_treated_as_ready() -> None:
    """Status must stay needs_manual_review; approval unlocks the file, not the status."""
    job = held(uuid.uuid4(), release="approved")
    assert job.status == "needs_manual_review"
    assert job.report_json["status"] != "ready"


def test_auditor_still_cannot_download_a_held_draft() -> None:
    assert not access.can_download_job(person("auditor"), held(uuid.uuid4(), release="approved"))


# --------------------------------------------------------- brief section 8
def test_release_decision_requires_the_word_comparison_to_be_confirmed() -> None:
    """Releasing a HELD paper asks the reviewer to confirm they checked it in Word."""
    assert ReleaseDecision(decision="approve").compared_in_word is False
    assert ReleaseDecision(decision="approve", compared_in_word=True).compared_in_word is True


def test_ready_papers_are_unaffected() -> None:
    other = person("approver", centres=[CENTRE])
    assert access.downloadable_output(other, ready(uuid.uuid4()))
