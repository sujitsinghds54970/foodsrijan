from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.performance import DailyPerformanceSnapshot


_THRESHOLD_PERCENT = Decimal("15")
_CENT = Decimal("0.01")
_MIN_BASELINE_DAYS = 7


@dataclass(frozen=True)
class MetricComparison:
    metric_name: str
    baseline_value: Decimal | None
    recent_value: Decimal | None
    drop_percentage: Decimal | None
    baseline_days: int
    recent_days: int
    baseline_start_date: date
    baseline_end_date: date
    recent_start_date: date
    recent_end_date: date


class PerformanceAnomalyDetector:
    """Compares recent staff productivity against their preceding 30-day rate."""

    def __init__(self, db: Session):
        self.db = db

    def compare(
        self,
        *,
        user_id: int,
        company_id: int,
        outlet_id: int,
        as_of: date | None = None,
    ) -> tuple[MetricComparison, ...]:
        as_of = as_of or date.today()
        recent_start = as_of - timedelta(days=2)
        baseline_end = recent_start - timedelta(days=1)
        baseline_start = baseline_end - timedelta(days=29)
        rows = (
            self.db.query(
                DailyPerformanceSnapshot.date,
                func.sum(DailyPerformanceSnapshot.sales_handled),
                func.sum(DailyPerformanceSnapshot.covers_handled),
                func.sum(DailyPerformanceSnapshot.hours_worked),
            )
            .filter(
                DailyPerformanceSnapshot.company_id == company_id,
                DailyPerformanceSnapshot.outlet_id == outlet_id,
                DailyPerformanceSnapshot.user_id == user_id,
                DailyPerformanceSnapshot.date >= baseline_start,
                DailyPerformanceSnapshot.date <= as_of,
            )
            .group_by(DailyPerformanceSnapshot.date)
            .all()
        )
        baseline_rows = [row for row in rows if row[0] <= baseline_end]
        recent_rows = [row for row in rows if row[0] >= recent_start]

        def metric_rate(entries, numerator_index: int) -> Decimal | None:
            total = sum(
                (Decimal(str(row[numerator_index] or 0)) for row in entries),
                Decimal("0"),
            )
            hours = sum(
                (Decimal(str(row[3] or 0)) for row in entries),
                Decimal("0"),
            )
            return (total / hours).quantize(_CENT, rounding=ROUND_HALF_UP) if hours else None

        comparisons = []
        for metric_name, numerator_index in (("splh", 1), ("cplh", 2)):
            baseline_value = metric_rate(baseline_rows, numerator_index)
            recent_value = metric_rate(recent_rows, numerator_index)
            drop_percentage = None
            if (
                baseline_value is not None
                and baseline_value > 0
                and recent_value is not None
            ):
                drop_percentage = (
                    (baseline_value - recent_value) * Decimal("100") / baseline_value
                ).quantize(_CENT, rounding=ROUND_HALF_UP)
            comparisons.append(
                MetricComparison(
                    metric_name=metric_name,
                    baseline_value=baseline_value,
                    recent_value=recent_value,
                    drop_percentage=drop_percentage,
                    baseline_days=len(baseline_rows),
                    recent_days=len(recent_rows),
                    baseline_start_date=baseline_start,
                    baseline_end_date=baseline_end,
                    recent_start_date=recent_start,
                    recent_end_date=as_of,
                )
            )
        return tuple(comparisons)

    def detect(
        self,
        *,
        user_id: int,
        company_id: int,
        outlet_id: int,
        as_of: date | None = None,
    ) -> tuple[MetricComparison, ...]:
        return tuple(
            comparison
            for comparison in self.compare(
                user_id=user_id,
                company_id=company_id,
                outlet_id=outlet_id,
                as_of=as_of,
            )
            if comparison.baseline_days >= _MIN_BASELINE_DAYS
            and comparison.drop_percentage is not None
            and comparison.drop_percentage > _THRESHOLD_PERCENT
        )


def simulated_comparison(
    *,
    metric_name: str,
    drop_percentage: Decimal,
    observed: MetricComparison | None,
    as_of: date | None = None,
) -> MetricComparison:
    as_of = as_of or date.today()
    baseline_end = as_of - timedelta(days=3)
    baseline_start = baseline_end - timedelta(days=29)
    recent_start = as_of - timedelta(days=2)
    observed_baseline = (
        observed.baseline_value
        if observed is not None and observed.baseline_value and observed.baseline_value > 0
        else Decimal("100.00")
    )
    recent_value = (
        observed_baseline * (Decimal("100") - drop_percentage) / Decimal("100")
    ).quantize(_CENT, rounding=ROUND_HALF_UP)
    return MetricComparison(
        metric_name=metric_name,
        baseline_value=observed_baseline,
        recent_value=recent_value,
        drop_percentage=drop_percentage.quantize(_CENT, rounding=ROUND_HALF_UP),
        baseline_days=observed.baseline_days if observed is not None else 0,
        recent_days=observed.recent_days if observed is not None else 0,
        baseline_start_date=baseline_start,
        baseline_end_date=baseline_end,
        recent_start_date=recent_start,
        recent_end_date=as_of,
    )
