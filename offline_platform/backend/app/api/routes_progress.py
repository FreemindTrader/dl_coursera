from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import CourseProgressOut, ProgressOut, ProgressUpdate
from ..services import progress as service

router = APIRouter(prefix='/api/progress', tags=['progress'])


def _out(progress) -> ProgressOut:
    return ProgressOut(
        completed=bool(progress.completed),
        position_seconds=float(progress.position_seconds),
        updated_at=progress.updated_at,
    )


@router.get('/lessons/{lesson_id}', response_model=ProgressOut)
def lesson_progress(lesson_id: int, db: Session = Depends(get_db)) -> ProgressOut:
    return _out(service.lesson_progress(db, lesson_id))


@router.put('/lessons/{lesson_id}', response_model=ProgressOut)
def update_lesson_progress(
    lesson_id: int,
    payload: ProgressUpdate,
    db: Session = Depends(get_db),
) -> ProgressOut:
    progress = service.update_lesson(
        db,
        lesson_id,
        completed=payload.completed,
        position_seconds=payload.position_seconds,
    )
    return _out(progress)


@router.get('/courses/{course_id}', response_model=CourseProgressOut)
def course_progress(course_id: int, db: Session = Depends(get_db)) -> CourseProgressOut:
    _course, completed, total, state = service.course_progress(db, course_id)
    percent = (completed / total * 100.0) if total else 0.0
    return CourseProgressOut(
        course_id=course_id,
        completed_count=completed,
        lesson_count=total,
        progress_percent=round(percent, 1),
        last_lesson_id=state.last_lesson_id if state else None,
        last_accessed=state.last_accessed if state else None,
    )
