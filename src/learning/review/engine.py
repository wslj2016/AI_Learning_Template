"""Domain-neutral Review Engine: derives review candidates from projected state."""

from __future__ import annotations

from datetime import datetime, timezone
from statistics import mean

from ..content.model import ContentIndex, ContentItem
from ..projection.projector import ProjectedState
from .models import ReviewCandidate


SEVERITY_EXTRA = {"high": 15, "medium": 10, "low": 5}
SKILL_ITEM_TYPES = frozenset({"practice", "exercise", "project_task"})


def review_policy_for(item: ContentItem) -> str:
    if bool(item.content.get("informational")):
        return "informational"
    if item.domain == "labview" and item.item_type in SKILL_ITEM_TYPES:
        return "skill"
    return "standard"


def _priority_label(score: int) -> str:
    if score >= 150:
        return "critical"
    if score >= 100:
        return "high"
    if score >= 50:
        return "medium"
    return "low"


class ReviewEngine:
    """Reads ProjectedState + ContentIndex and produces review decisions.

    Candidate selection is deterministic for the same (state, current_time).
    current_time is an input, never stored into state or history.
    """

    def __init__(self, projected: ProjectedState, content: ContentIndex, now: datetime):
        self.projected = projected
        self.content = content
        self.now = now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)

    def reviewable_items(self, *, domain: str | None = None) -> list[ContentItem]:
        items = [i for i in self.content.items.values() if review_policy_for(i) != "informational"]
        if domain:
            items = [i for i in items if i.domain == domain]
        return sorted(items, key=lambda i: (i.domain, i.item_id))

    def review_state_for(self, item: ContentItem) -> dict | None:
        return self.projected.files.get(f"state/{item.domain}/reviews/{item.item_id}.yaml")

    def weakness_for(self, item: ContentItem) -> dict | None:
        return self.projected.files.get(f"state/{item.domain}/weakness/{item.item_id}.yaml")

    def select_candidates(
        self,
        *,
        domain: str | None = None,
        limit: int | None = None,
        include_new: bool = False,
        mistakes_only: bool = False,
    ) -> list[ReviewCandidate]:
        candidates: list[ReviewCandidate] = []
        for item in self.reviewable_items(domain=domain):
            candidate = self._candidate_for(item, include_new=include_new)
            if candidate is None:
                continue
            if mistakes_only and "weak" not in candidate.reason:
                continue
            candidates.append(candidate)

        candidates.sort(
            key=lambda c: (
                -c.priority,
                c.due_at or "",
                -SEVERITY_EXTRA.get(c.weakness_level, 0),
                c.item_id,
            )
        )
        if limit is not None:
            candidates = candidates[:limit]
        return candidates

    def _candidate_for(self, item: ContentItem, *, include_new: bool) -> ReviewCandidate | None:
        review = self.review_state_for(item)
        weakness = self.weakness_for(item)
        policy = review_policy_for(item)
        weakness_level = (weakness or {}).get("weakness_level", "low")
        error_count = int((weakness or {}).get("error_count", 0))

        reasons: list[str] = []
        if review is None:
            review_state = "new"
            due_at = None
            overdue_by = 0
            if weakness_level in ("medium", "high"):
                # Weakness (from errors) can surface even without a review schedule.
                reasons.append("weak")
            elif include_new:
                reasons.append("new")
            else:
                return None
        else:
            review_state = review["state"]
            due_at_str = review.get("due_at")
            due_at = due_at_str
            overdue_by = 0
            if review_state == "lapsed":
                reasons.append("lapsed")
            if due_at_str:
                due_dt = datetime.fromisoformat(due_at_str)
                if due_dt.tzinfo is None:
                    due_dt = due_dt.replace(tzinfo=timezone.utc)
                due_dt = due_dt.astimezone(timezone.utc)
                if due_dt < self.now:
                    reasons.append("overdue")
                    overdue_by = (self.now - due_dt).days
                elif due_dt <= self.now:
                    reasons.append("due")

        if weakness_level in ("medium", "high"):
            if "weak" not in reasons:
                reasons.append("weak")

        score = self._priority_score(reasons, overdue_by, weakness_level)
        return ReviewCandidate(
            item_id=item.item_id,
            domain=item.domain,
            item_type=item.item_type,
            slug=item.slug,
            title=item.title,
            review_state=review_state,
            due_at=due_at,
            overdue_by=overdue_by,
            priority=score,
            priority_label=_priority_label(score),
            reason=self._order_reasons(reasons),
            weakness_level=weakness_level,
            error_count=error_count,
            last_grade=review.get("last_grade") if review else None,
            lapses=int(review.get("lapses", 0)) if review else 0,
            last_review_at=review.get("last_review_at") if review else None,
            last_review_event_id=review.get("last_review_event_id") if review else None,
            review_policy=policy,
        )

    @staticmethod
    def _priority_score(reasons: list[str], overdue_by: int, weakness_level: str) -> int:
        """Deterministic priority formula (docs/review-system.md §8)."""
        score = 0
        if "overdue" in reasons:
            score += 100 + min(max(overdue_by, 0), 30)
        if "lapsed" in reasons:
            score += 90
        if "due" in reasons:
            score += 60
        if "weak" in reasons:
            score += 40 + SEVERITY_EXTRA.get(weakness_level, 0)
        if "new" in reasons:
            score += 10
        return score

    @staticmethod
    def _order_reasons(reasons: list[str]) -> list[str]:
        order = ["overdue", "lapsed", "due", "weak", "new"]
        return [r for r in order if r in reasons]

    def stats(self, *, domain: str | None = None) -> dict:
        items = self.reviewable_items(domain=domain)
        new_count = learning_count = review_count = lapsed_count = 0
        due_count = overdue_count = weak_count = 0
        total_reviews = total_lapses = 0
        intervals: list[int] = []

        for item in items:
            review = self.review_state_for(item)
            weakness = self.weakness_for(item)
            if review is None:
                new_count += 1
            else:
                state = review["state"]
                if state == "learning":
                    learning_count += 1
                elif state == "review":
                    review_count += 1
                elif state == "lapsed":
                    lapsed_count += 1
                total_reviews += int(review.get("total_reviews", 0))
                total_lapses += int(review.get("lapses", 0))
                interval = int(review.get("interval_days", 0))
                if interval > 0:
                    intervals.append(interval)
                due_at = review.get("due_at")
                if due_at:
                    due_dt = datetime.fromisoformat(due_at)
                    if due_dt.tzinfo is None:
                        due_dt = due_dt.replace(tzinfo=timezone.utc)
                    due_dt = due_dt.astimezone(timezone.utc)
                    if due_dt < self.now:
                        overdue_count += 1
                    elif due_dt <= self.now:
                        due_count += 1
            if weakness and weakness.get("weakness_level") in ("medium", "high"):
                weak_count += 1

        domain_breakdown: dict[str, dict[str, int]] = {}
        for item in self.reviewable_items():
            entry = domain_breakdown.setdefault(item.domain, {"items": 0, "new": 0, "due": 0, "overdue": 0, "weak": 0, "lapsed": 0})
            entry["items"] += 1
            review = self.review_state_for(item)
            if review is None:
                entry["new"] += 1
            else:
                if review["state"] == "lapsed":
                    entry["lapsed"] += 1
                due_at = review.get("due_at")
                if due_at:
                    due_dt = datetime.fromisoformat(due_at)
                    if due_dt.tzinfo is None:
                        due_dt = due_dt.replace(tzinfo=timezone.utc)
                    due_dt = due_dt.astimezone(timezone.utc)
                    if due_dt < self.now:
                        entry["overdue"] += 1
                    elif due_dt <= self.now:
                        entry["due"] += 1
            if self.weakness_for(item) and self.weakness_for(item).get("weakness_level") in ("medium", "high"):
                entry["weak"] += 1

        return {
            "total_reviewable_items": len(items),
            "new_count": new_count,
            "learning_count": learning_count,
            "review_count": review_count,
            "lapsed_count": lapsed_count,
            "due_count": due_count,
            "overdue_count": overdue_count,
            "weak_count": weak_count,
            "total_reviews": total_reviews,
            "total_lapses": total_lapses,
            "average_interval": round(mean(intervals), 2) if intervals else 0.0,
            "domain_breakdown": {k: domain_breakdown[k] for k in sorted(domain_breakdown)},
        }
