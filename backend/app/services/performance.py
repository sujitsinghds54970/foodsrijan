from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.performance import DailyPerformanceSnapshot, PerformanceCycle, RoleKPI


_ZERO = Decimal("0")
_CENT = Decimal("0.01")
_KPI_SOURCES = {
    "sales": "sales_handled",
    "sales_handled": "sales_handled",
    "saleshandled": "sales_handled",
    "revenue": "sales_handled",
    "totalrevenue": "sales_handled",
    "covers": "covers_handled",
    "covers_handled": "covers_handled",
    "covershandled": "covers_handled",
    "hours": "hours_worked",
    "hours_worked": "hours_worked",
    "hoursworked": "hours_worked",
    "tickettime": "ticket_time_mins",
    "tickettimemin": "ticket_time_mins",
    "tickettimemins": "ticket_time_mins",
    "ticket_time_mins": "ticket_time_mins",
    "orderaccuracy": "order_accuracy_pct",
    "orderaccuracypct": "order_accuracy_pct",
    "order_accuracy_pct": "order_accuracy_pct",
    "splh": "splh",
    "salesperhour": "splh",
    "salesperlaborhour": "splh",
    "cplh": "cplh",
    "coversperhour": "cplh",
    "coversperlaborhour": "cplh",
}


def _decimal(value: object, field_name: str) -> Decimal:
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid decimal number") from exc
    if not result.is_finite():
        raise ValueError(f"{field_name} must be finite")
    return result


def _rounded(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _normalize_kpi_name(value: str) -> str:
    return re.sub(r"[^a-z0-9_]", "", value.casefold())


@dataclass(frozen=True)
class ProductivityMetrics:
    total_sales_handled: Decimal
    total_covers_handled: Decimal
    total_hours_worked: Decimal
    splh: Decimal | None
    cplh: Decimal | None


@dataclass(frozen=True)
class ScorecardCalculation:
    overall_score: Decimal | None
    kpi_breakdown: tuple[dict[str, object], ...]


class UnsupportedPerformanceKPI(ValueError):
    pass


class PerformanceCalculator:
    """Calculates productivity and role-weighted scores from daily snapshots."""

    def __init__(self, db: Session):
        self.db = db

    def calculate_productivity(
        self,
        *,
        user_id: int,
        company_id: int,
        outlet_id: int,
        role_name: str,
        start_date: date,
        end_date: date,
    ) -> ProductivityMetrics:
        self._validate_date_range(start_date, end_date)
        row = (
            self.db.query(
                func.coalesce(func.sum(DailyPerformanceSnapshot.sales_handled), 0),
                func.coalesce(func.sum(DailyPerformanceSnapshot.covers_handled), 0),
                func.coalesce(func.sum(DailyPerformanceSnapshot.hours_worked), 0),
            )
            .filter(
                DailyPerformanceSnapshot.company_id == company_id,
                DailyPerformanceSnapshot.outlet_id == outlet_id,
                DailyPerformanceSnapshot.user_id == user_id,
                func.lower(DailyPerformanceSnapshot.role_name) == role_name.casefold(),
                DailyPerformanceSnapshot.date >= start_date,
                DailyPerformanceSnapshot.date <= end_date,
            )
            .one()
        )
        return self._productivity_metrics(row)

    def calculate_outlet_productivity(
        self,
        *,
        company_id: int,
        outlet_id: int,
        role_name: str,
        start_date: date,
        end_date: date,
    ) -> ProductivityMetrics:
        self._validate_date_range(start_date, end_date)
        row = (
            self.db.query(
                func.coalesce(func.sum(DailyPerformanceSnapshot.sales_handled), 0),
                func.coalesce(func.sum(DailyPerformanceSnapshot.covers_handled), 0),
                func.coalesce(func.sum(DailyPerformanceSnapshot.hours_worked), 0),
            )
            .filter(
                DailyPerformanceSnapshot.company_id == company_id,
                DailyPerformanceSnapshot.outlet_id == outlet_id,
                func.lower(DailyPerformanceSnapshot.role_name) == role_name.casefold(),
                DailyPerformanceSnapshot.date >= start_date,
                DailyPerformanceSnapshot.date <= end_date,
            )
            .one()
        )
        return self._productivity_metrics(row)

    @staticmethod
    def _productivity_metrics(row) -> ProductivityMetrics:
        sales = _decimal(row[0], "sales_handled")
        covers = _decimal(row[1], "covers_handled")
        hours = _decimal(row[2], "hours_worked")
        return ProductivityMetrics(
            total_sales_handled=sales,
            total_covers_handled=covers,
            total_hours_worked=hours,
            splh=_rounded(sales / hours) if hours > _ZERO else None,
            cplh=_rounded(covers / hours) if hours > _ZERO else None,
        )

    def calculate_scorecard(
        self,
        *,
        user_id: int,
        company_id: int,
        outlet_id: int,
        role_name: str,
        cycle: PerformanceCycle,
    ) -> ScorecardCalculation:
        if (
            cycle.company_id != company_id
            or cycle.outlet_id not in (None, outlet_id)
            or cycle.role_name not in (None, role_name)
        ):
            raise ValueError("Performance cycle is outside the employee scope")

        candidates = (
            self.db.query(RoleKPI)
            .filter(
                RoleKPI.company_id == company_id,
                func.lower(RoleKPI.role_name) == role_name.casefold(),
                or_(RoleKPI.outlet_id.is_(None), RoleKPI.outlet_id == outlet_id),
            )
            .order_by(RoleKPI.id)
            .all()
        )
        applicable_by_name: dict[str, RoleKPI] = {}
        for kpi in sorted(candidates, key=lambda item: item.outlet_id is not None):
            applicable_by_name[kpi.kpi_name.casefold()] = kpi
        applicable_kpis = list(applicable_by_name.values())
        if not applicable_kpis:
            return ScorecardCalculation(overall_score=None, kpi_breakdown=())

        snapshot_values = (
            self.db.query(
                func.coalesce(func.sum(DailyPerformanceSnapshot.sales_handled), 0),
                func.coalesce(func.sum(DailyPerformanceSnapshot.covers_handled), 0),
                func.coalesce(func.sum(DailyPerformanceSnapshot.hours_worked), 0),
                func.avg(DailyPerformanceSnapshot.ticket_time_mins),
                func.avg(DailyPerformanceSnapshot.order_accuracy_pct),
            )
            .filter(
                DailyPerformanceSnapshot.company_id == company_id,
                DailyPerformanceSnapshot.outlet_id == outlet_id,
                DailyPerformanceSnapshot.user_id == user_id,
                func.lower(DailyPerformanceSnapshot.role_name) == role_name.casefold(),
                DailyPerformanceSnapshot.date >= cycle.start_date,
                DailyPerformanceSnapshot.date <= cycle.end_date,
            )
            .one()
        )
        totals = {
            "sales_handled": _decimal(snapshot_values[0], "sales_handled"),
            "covers_handled": _decimal(snapshot_values[1], "covers_handled"),
            "hours_worked": _decimal(snapshot_values[2], "hours_worked"),
            "ticket_time_mins": (
                _decimal(snapshot_values[3], "ticket_time_mins")
                if snapshot_values[3] is not None
                else None
            ),
            "order_accuracy_pct": (
                _decimal(snapshot_values[4], "order_accuracy_pct")
                if snapshot_values[4] is not None
                else None
            ),
        }
        hours = totals["hours_worked"]
        totals["splh"] = (
            totals["sales_handled"] / hours if hours > _ZERO else None
        )
        totals["cplh"] = (
            totals["covers_handled"] / hours if hours > _ZERO else None
        )

        breakdown: list[dict[str, object]] = []
        contributions: list[Decimal] = []
        complete = True
        for kpi in applicable_kpis:
            source = _KPI_SOURCES.get(_normalize_kpi_name(kpi.kpi_name))
            if source is None:
                raise UnsupportedPerformanceKPI(
                    f"KPI {kpi.kpi_name!r} has no supported snapshot metric"
                )
            target = _decimal(kpi.target_value, f"{kpi.kpi_name} target")
            weight = _decimal(kpi.weight_percentage, f"{kpi.kpi_name} weight")
            if target <= _ZERO:
                raise ValueError(f"KPI {kpi.kpi_name!r} target must be greater than zero")

            actual = totals[source]
            contribution = (
                _rounded(actual / target * weight)
                if actual is not None
                else None
            )
            if contribution is None:
                complete = False
            else:
                contributions.append(contribution)
            breakdown.append(
                {
                    "kpi_name": kpi.kpi_name,
                    "weight_percentage": weight,
                    "target_value": target,
                    "actual_value": actual,
                    "unit": kpi.unit,
                    "contribution": contribution,
                    "data_available": actual is not None,
                }
            )

        overall_score = (
            _rounded(sum(contributions, _ZERO)) if complete else None
        )
        return ScorecardCalculation(
            overall_score=overall_score,
            kpi_breakdown=tuple(breakdown),
        )

    @staticmethod
    def _validate_date_range(start_date: date, end_date: date) -> None:
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")
