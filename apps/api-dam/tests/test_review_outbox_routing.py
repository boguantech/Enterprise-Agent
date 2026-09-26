"""Which outbox event a review decision produces is a contract, not a detail.

Regression guarded here: ``execute_review`` used to branch on
``task.source_domain == "content"`` *before* checking
``task.target_type == "finished_video"``. Because migration
``009_scope_review_identity_uniqueness`` copies the source script's domain onto
the finished video's review task, a **Content-sourced finished video** satisfied
the first branch and emitted a script-shaped ``review.callback`` whose
``review_task_id`` was the *video's* task. Content rejects that with
``REVIEW_TASK_MISMATCH``, the outbox row dead-letters, and the operator sees a
failure for an approval that was already committed.

The routing decision itself is now a pure function so the truth table can be
asserted without a database session.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from routers.review_tasks import emits_content_review_callback


def _task(source_domain: str | None, target_type: str | None) -> SimpleNamespace:
    return SimpleNamespace(source_domain=source_domain, target_type=target_type)


@pytest.mark.parametrize("target_type", ["script", "proposal"])
def test_content_script_and_proposal_emit_the_c01_callback(target_type: str) -> None:
    assert emits_content_review_callback(_task("content", target_type)) is True


def test_content_finished_video_does_not_emit_the_c01_callback() -> None:
    """The regression: a Content-sourced video must use ``video.review_changed``.

    Emitting the script callback here is what produced ``REVIEW_TASK_MISMATCH``
    and a dead-lettered outbox event.
    """
    assert emits_content_review_callback(_task("content", "finished_video")) is False


@pytest.mark.parametrize("target_type", ["script", "proposal", "finished_video"])
def test_dam_local_tasks_never_emit_the_c01_callback(target_type: str) -> None:
    assert emits_content_review_callback(_task("dam", target_type)) is False


def test_missing_attributes_fail_closed() -> None:
    """A task-like object without the fields must not be assumed to be Content."""
    assert emits_content_review_callback(SimpleNamespace()) is False
    assert emits_content_review_callback(_task(None, None)) is False
