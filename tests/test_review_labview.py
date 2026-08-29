from __future__ import annotations

from datetime import datetime, timezone

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.projection import Projector
from learning.review.engine import ReviewEngine, review_policy_for


NOW = datetime(2026, 9, 1, 12, 0, 0, tzinfo=timezone.utc)


def test_knowledge_vs_skill_policy(repo_root):
    index = ContentLoader(repo_root).load()
    concept = index.items_by_slug["concept-vi"]
    pattern = index.items_by_slug["pattern-state-machine"]
    practice = index.items_by_slug["practice-simple-vi"]
    exercise = index.items_by_slug["exercise-loop-sum"]
    project = index.items_by_slug["project-full-flow"]
    assert review_policy_for(concept) == "standard"
    assert review_policy_for(pattern) == "standard"
    assert review_policy_for(practice) == "skill"
    assert review_policy_for(exercise) == "skill"
    assert review_policy_for(project) == "skill"


def test_skill_practice_does_not_create_srs_schedule(repo_root, factory):
    index = ContentLoader(repo_root).load()
    practice = index.items_by_slug["practice-simple-vi"]
    event = factory.create(
        EventType.SKILL_PRACTICE_COMPLETED,
        Subject.LABVIEW,
        {
            "practice_item_id": practice.item_id,
            "skill_id": ["vi-basics"],
            "stage": "independent",
            "outcome": "pass",
        },
        item_id=practice.item_id,
        result=Result.SUCCESS,
    )
    projected = Projector().project([event])
    assert f"state/labview/reviews/{practice.item_id}.yaml" not in projected.files
    engine = ReviewEngine(projected, index, NOW)
    candidate = next(
        c for c in engine.select_candidates(include_new=True) if c.item_id == practice.item_id
    )
    assert candidate.review_state == "new"
    assert candidate.review_policy == "skill"


def test_knowledge_review_creates_review_state(repo_root, factory):
    index = ContentLoader(repo_root).load()
    concept = index.items_by_slug["concept-vi"]
    event = factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.LABVIEW,
        {"mode": "recall", "correct": True, "grade": 4},
        item_id=concept.item_id,
        result=Result.SUCCESS,
    )
    projected = Projector().project([event])
    assert f"state/labview/reviews/{concept.item_id}.yaml" in projected.files
    engine = ReviewEngine(projected, index, NOW)
    candidate = next(
        c for c in engine.select_candidates(include_new=True) if c.item_id == concept.item_id
    )
    assert candidate.review_policy == "standard"
    assert candidate.review_state == "learning"
