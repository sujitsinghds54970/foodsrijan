from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Branch, User
from app.models.workforce import Goal, GoalProgressUpdate, Task
from app.services import file_storage
from app.services.file_storage import save_upload
from app.services.outlet_service import emit, write_audit
from app.utils.guards import (
    CompanyCeoContext,
    OutletManagerContext,
    company_ceo_context,
    outlet_manager_context,
)


router = APIRouter(tags=["Workforce Accountability"])


class TaskCreatePayload(BaseModel):
    assigned_to: int = Field(gt=0)
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    due_date: datetime | None = None
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    proof_required: bool = False

    @field_validator("due_date")
    @classmethod
    def normalize_due_date(cls, value: datetime | None):
        if value is not None and value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class GoalCreatePayload(BaseModel):
    assigned_to: int = Field(gt=0)
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    metric_type: Literal["sales", "waste", "customer_score", "other"]
    target_value: float = Field(gt=0)
    deadline: date


def _task_dict(task: Task, assignee: User | None = None) -> dict:
    return {
        "id": task.id,
        "company_id": task.company_id,
        "outlet_id": task.outlet_id,
        "title": task.title,
        "description": task.description,
        "assigned_to": task.assigned_to,
        "assigned_by": task.assigned_by,
        "assignee_name": (
            " ".join(part for part in (assignee.first_name, assignee.last_name) if part)
            or assignee.display_name or assignee.username
            if assignee else None
        ),
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "priority": task.priority,
        "status": task.status,
        "proof_required": task.proof_required,
        "proof_photo_url": task.proof_photo_url,
        "blocked_reason": task.blocked_reason,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


def _goal_dict(goal: Goal, manager: User | None, outlet: Branch | None, updates: list[GoalProgressUpdate]) -> dict:
    manager_name = None
    if manager:
        manager_name = (
            " ".join(part for part in (manager.first_name, manager.last_name) if part)
            or manager.display_name or manager.username
        )
    return {
        "id": goal.id,
        "company_id": goal.company_id,
        "assigned_to": goal.assigned_to,
        "assigned_by": goal.assigned_by,
        "manager_name": manager_name,
        "outlet_name": outlet.name if outlet else None,
        "title": goal.title,
        "description": goal.description,
        "metric_type": goal.metric_type,
        "target_value": goal.target_value,
        "current_value": goal.current_value,
        "deadline": goal.deadline.isoformat(),
        "status": goal.status,
        "progress_percent": min(100, round(goal.current_value / goal.target_value * 100, 1)),
        "updates": [
            {
                "id": update.id,
                "current_value": update.current_value,
                "note": update.note,
                "proof_photo_url": update.proof_photo_url,
                "created_at": update.created_at.isoformat(),
            }
            for update in updates
        ],
    }


def _record_mutation(db: Session, actor: User, request: Request, event: str, row, details: dict):
    write_audit(
        db, actor, request, event, resource_type=type(row).__tablename__, resource_id=row.id,
        company_id=row.company_id, outlet_id=getattr(row, "outlet_id", None), changes=details,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Conflicting workforce operation") from exc
    emit(
        event, actor, company_id=row.company_id, outlet_id=getattr(row, "outlet_id", None),
        resource_type=type(row).__tablename__, resource_id=row.id, data=details,
    )


def _private_image_response(url: str | None, expected_folder: str):
    prefix = f"/uploads/{expected_folder}/"
    if not url or not url.startswith(prefix):
        raise HTTPException(404, "Proof image not found")
    root = file_storage.UPLOAD_ROOT.resolve()
    path = (root / url.removeprefix("/uploads/")).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise HTTPException(404, "Proof image not found") from exc
    media_type = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png", ".webp": "image/webp",
    }.get(path.suffix.lower())
    if not path.is_file() or media_type is None:
        raise HTTPException(404, "Proof image not found")
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, no-store"})


@router.post("/manager/tasks", status_code=201)
def create_outlet_task(
    payload: TaskCreatePayload,
    request: Request,
    ctx: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    assignee = db.query(User).filter(
        User.id == payload.assigned_to,
        User.company_id == ctx.company_id,
        or_(User.outlet_id == ctx.outlet_id, User.branch_id == ctx.outlet_id),
        User.is_staff.is_(True),
        User.is_active.is_(True),
        User.is_deleted.is_(False),
    ).first()
    if assignee is None:
        raise HTTPException(404, "Active staff member not found in this outlet")
    row = Task(
        company_id=ctx.company_id,
        outlet_id=ctx.outlet_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        assigned_to=assignee.id,
        assigned_by=ctx.user.id,
        due_date=payload.due_date,
        priority=payload.priority,
        status="pending",
        proof_required=payload.proof_required,
    )
    db.add(row)
    db.flush()
    _record_mutation(
        db, ctx.user, request, "workforce.task_created", row,
        {"assigned_to": row.assigned_to, "due_date": row.due_date.isoformat() if row.due_date else None},
    )
    return {"task": _task_dict(row, assignee)}


@router.get("/manager/tasks")
def list_outlet_tasks(
    ctx: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    rows = db.query(Task).filter_by(
        company_id=ctx.company_id, outlet_id=ctx.outlet_id,
    ).order_by(Task.due_date.asc().nullslast(), Task.id.desc()).limit(500).all()
    assignees = {
        user.id: user for user in db.query(User).filter(
            User.id.in_({row.assigned_to for row in rows}),
            User.company_id == ctx.company_id,
            User.is_deleted.is_(False),
        ).all()
    } if rows else {}
    return {"tasks": [_task_dict(row, assignees.get(row.assigned_to)) for row in rows]}


@router.get("/manager/tasks/{task_id}/proof")
def get_task_proof(
    task_id: int,
    ctx: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    row = db.query(Task).filter_by(
        id=task_id, company_id=ctx.company_id, outlet_id=ctx.outlet_id,
    ).first()
    if row is None:
        raise HTTPException(404, "Task not found")
    return _private_image_response(row.proof_photo_url, f"task-proofs/{row.id}")


@router.get("/company-ceo/goals/managers")
def list_goal_managers(
    ctx: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    rows = db.query(User, Branch).join(
        Branch, Branch.id == User.outlet_id,
    ).filter(
        User.company_id == ctx.company_id,
        User.role == "outlet_manager",
        User.is_outlet_manager.is_(True),
        User.is_active.is_(True),
        User.is_deleted.is_(False),
        Branch.company_id == ctx.company_id,
        Branch.is_deleted.is_(False),
    ).order_by(User.first_name, User.last_name, User.id).all()
    return {"managers": [
        {
            "id": manager.id,
            "name": " ".join(part for part in (manager.first_name, manager.last_name) if part)
            or manager.display_name or manager.username,
            "outlet_id": outlet.id,
            "outlet_name": outlet.name,
        }
        for manager, outlet in rows
    ]}


@router.post("/company-ceo/goals", status_code=201)
def create_company_goal(
    payload: GoalCreatePayload,
    request: Request,
    ctx: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    manager = db.query(User).filter(
        User.id == payload.assigned_to,
        User.company_id == ctx.company_id,
        User.role == "outlet_manager",
        User.is_outlet_manager.is_(True),
        User.is_active.is_(True),
        User.is_deleted.is_(False),
    ).first()
    if manager is None:
        raise HTTPException(404, "Active outlet manager not found in this company")
    if payload.deadline < date.today():
        raise HTTPException(422, "Goal deadline cannot be in the past")
    goal = Goal(
        company_id=ctx.company_id,
        assigned_to=manager.id,
        assigned_by=ctx.user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        metric_type=payload.metric_type,
        target_value=payload.target_value,
        current_value=0,
        deadline=payload.deadline,
        status="active",
    )
    db.add(goal)
    db.flush()
    _record_mutation(
        db, ctx.user, request, "workforce.goal_created", goal,
        {"assigned_to": goal.assigned_to, "target_value": goal.target_value},
    )
    outlet = db.query(Branch).filter_by(id=manager.outlet_id, company_id=ctx.company_id).first()
    return {"goal": _goal_dict(goal, manager, outlet, [])}


@router.get("/company-ceo/goals")
def list_company_goals(
    ctx: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    goals = db.query(Goal).filter_by(company_id=ctx.company_id).order_by(Goal.deadline, Goal.id.desc()).limit(500).all()
    manager_ids = {goal.assigned_to for goal in goals}
    managers = {
        user.id: user for user in db.query(User).filter(
            User.id.in_(manager_ids), User.company_id == ctx.company_id,
        ).all()
    } if manager_ids else {}
    outlet_ids = {manager.outlet_id for manager in managers.values() if manager.outlet_id}
    outlets = {
        branch.id: branch for branch in db.query(Branch).filter(
            Branch.id.in_(outlet_ids), Branch.company_id == ctx.company_id,
        ).all()
    } if outlet_ids else {}
    updates = db.query(GoalProgressUpdate).filter(
        GoalProgressUpdate.goal_id.in_({goal.id for goal in goals}),
    ).order_by(GoalProgressUpdate.created_at.desc()).all() if goals else []
    updates_by_goal: dict[int, list[GoalProgressUpdate]] = {}
    for update in updates:
        updates_by_goal.setdefault(update.goal_id, []).append(update)
    return {"goals": [
        _goal_dict(
            goal, managers.get(goal.assigned_to),
            outlets.get(managers[goal.assigned_to].outlet_id) if goal.assigned_to in managers else None,
            updates_by_goal.get(goal.id, []),
        )
        for goal in goals
    ]}


@router.get("/company-ceo/goals/{goal_id}/proof")
def get_goal_proof_for_ceo(
    goal_id: int,
    update_id: int,
    ctx: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    goal = db.query(Goal).filter_by(id=goal_id, company_id=ctx.company_id).first()
    if goal is None:
        raise HTTPException(404, "Goal not found")
    update = db.query(GoalProgressUpdate).filter_by(id=update_id, goal_id=goal.id).first()
    if update is None:
        raise HTTPException(404, "Goal progress update not found")
    return _private_image_response(update.proof_photo_url, f"goal-proofs/{goal.id}")


@router.get("/manager/me/goals")
def list_manager_goals(
    ctx: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    goals = db.query(Goal).filter_by(
        company_id=ctx.company_id, assigned_to=ctx.user.id,
    ).order_by(Goal.deadline, Goal.id.desc()).limit(200).all()
    updates = db.query(GoalProgressUpdate).filter(
        GoalProgressUpdate.goal_id.in_({goal.id for goal in goals}),
    ).order_by(GoalProgressUpdate.created_at.desc()).all() if goals else []
    updates_by_goal: dict[int, list[GoalProgressUpdate]] = {}
    for update in updates:
        updates_by_goal.setdefault(update.goal_id, []).append(update)
    return {"goals": [
        _goal_dict(goal, ctx.user, ctx.outlet, updates_by_goal.get(goal.id, []))
        for goal in goals
    ]}


@router.put("/manager/me/goals/{goal_id}/progress")
async def update_manager_goal_progress(
    goal_id: int,
    request: Request,
    current_value: float = Form(..., ge=0),
    note: str | None = Form(default=None, max_length=4000),
    proof_photo: UploadFile | None = File(default=None),
    ctx: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    goal = db.query(Goal).filter_by(
        id=goal_id, company_id=ctx.company_id, assigned_to=ctx.user.id,
    ).first()
    if goal is None:
        raise HTTPException(404, "Goal not found")
    if goal.status == "cancelled":
        raise HTTPException(409, "Cancelled goals cannot be updated")
    proof_url = None
    if proof_photo is not None:
        asset = await save_upload(proof_photo, "goal-proofs", goal.id)
        proof_url = str(asset["url"])
    clean_note = (note or "").strip() or None
    update = GoalProgressUpdate(
        goal_id=goal.id, updated_by=ctx.user.id, current_value=current_value,
        note=clean_note, proof_photo_url=proof_url,
    )
    goal.current_value = current_value
    goal.status = "completed" if current_value >= goal.target_value else "active"
    db.add(update)
    db.flush()
    _record_mutation(
        db, ctx.user, request, "workforce.goal_progress_updated", goal,
        {"current_value": current_value, "status": goal.status, "update_id": update.id},
    )
    return {"goal": _goal_dict(goal, ctx.user, ctx.outlet, [update])}


@router.get("/manager/me/goals/{goal_id}/progress/{update_id}/proof")
def get_goal_proof_for_manager(
    goal_id: int,
    update_id: int,
    ctx: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    goal = db.query(Goal).filter_by(
        id=goal_id, company_id=ctx.company_id, assigned_to=ctx.user.id,
    ).first()
    if goal is None:
        raise HTTPException(404, "Goal not found")
    update = db.query(GoalProgressUpdate).filter_by(id=update_id, goal_id=goal.id).first()
    if update is None:
        raise HTTPException(404, "Goal progress update not found")
    return _private_image_response(update.proof_photo_url, f"goal-proofs/{goal.id}")
