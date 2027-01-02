from datetime import timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import aliased

from app.core.database import get_db
from app.core.security import current_user, require_admin
from app.models.chat import Turn, TurnTiming
from app.models.document import Document
from app.models.user import User

router = APIRouter()


@router.get("/")
def statistics(response: Response, user=Depends(current_user), db=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    admin = user.role == "admin"
    turns = db.query(Turn).outerjoin(TurnTiming)
    if not admin:
        turns = turns.filter(Turn.owner == user.id, Turn.email == user.email)
    total, measured, average = turns.with_entities(
        func.count(Turn.id), func.count(TurnTiming.turn_id), func.avg(TurnTiming.elapsed_ms)
    ).one()
    recent = (turns.filter(TurnTiming.turn_id.isnot(None))
              .with_entities(TurnTiming.completed, TurnTiming.elapsed_ms)
              .order_by(Turn.id.desc()).limit(5))
    return {
        "admin": admin,
        "documents": db.query(Document).count(),
        "users": db.query(User).filter(User.role.in_(("employee", "admin"))).count(),
        "queries": total,
        "measured": measured,
        "average_ms": round(average, 1) if average is not None else None,
        "recent": [{"completed": stamp.replace(tzinfo=timezone.utc), "ms": round(ms, 1)}
                   for stamp, ms in recent],
    }


@router.get("/users")
def accounts(response: Response, admin=Depends(require_admin), db=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    rows = db.query(User.id, User.name, User.email, User.role).order_by(
        (User.role == "pending").desc(), User.id)
    return [{"id": row.id, "name": row.name, "email": row.email,
             "role": row.role, "self": row.id == admin.id} for row in rows]


class RoleChange(BaseModel):
    role: Literal["pending", "employee", "admin"]


@router.patch("/users/{user_id}", status_code=204)
def set_role(user_id: int, change: RoleChange, admin=Depends(require_admin), db=Depends(get_db)):
    if user_id == admin.id:
        raise HTTPException(409, "You cannot change your own access.")
    # Recheck the actor inside the write so concurrent demotions cannot remove all admins.
    actor = aliased(User)
    authorized = select(actor.id).where(actor.id == admin.id, actor.role == "admin").exists()
    result = db.execute(update(User).where(User.id == user_id, authorized)
                        .values(role=change.role).execution_options(synchronize_session=False))
    if not result.rowcount:
        raise HTTPException(404, "Account unavailable. Refresh the dashboard.")
    db.commit()
