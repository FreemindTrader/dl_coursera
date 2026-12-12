"""Persistent lesson and course progress."""
from __future__ import annotations

import datetime as dt

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Course, CourseState, Lesson, LessonProgress, Module


def _lesson_or_404(session: Session, lesson_id: int) -> Lesson:
    lesson = session.get(Lesson, lesson_id)
    if lesson is None:
        raise HTTPException(status_code=404, detail='Lesson not found')
    return lesson


def update_lesson(
    session: Session,
    lesson_id: int,
    *,
    completed: bool | None = None,
    position_seconds: float | None = None,
    touch: bool = True,
) -> LessonProgress:
    lesson = _lesson_or_404(session, lesson_id)
    progress = session.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson.id)
    )
    if progress is None:
        progress = LessonProgress(lesson_id=lesson.id)
        session.add(progress)
    if completed is not None:
        progress.completed = completed
    if position_seconds is not None:
        progress.position_seconds = max(0.0, float(position_seconds))
    progress.updated_at = dt.datetime.now(dt.timezone.utc)

    module = session.get(Module, lesson.module_id)
    course = session.get(Course, module.course_id) if module else None
    if course is not None:
        state = session.get(CourseState, course.id)
        if state is None:
            state = CourseState(course_id=course.id)
            session.add(state)
        if touch:
            state.last_lesson_id = lesson.id
            state.last_accessed = dt.datetime.now(dt.timezone.utc)
    session.commit()
    session.refresh(progress)
    return progress


def lesson_progress(session: Session, lesson_id: int) -> LessonProgress:
    _lesson_or_404(session, lesson_id)
    progress = session.scalar(
        select(LessonProgress).where(LessonProgress.lesson_id == lesson_id)
    )
    if progress is None:
        progress = LessonProgress(lesson_id=lesson_id)
        session.add(progress)
        session.commit()
        session.refresh(progress)
    return progress


def course_progress(session: Session, course_id: int) -> tuple[Course, int, int, CourseState | None]:
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail='Course not found')
    lesson_count = session.scalar(
        select(func.count(Lesson.id)).join(Module).where(Module.course_id == course_id)
    ) or 0
    completed_count = session.scalar(
        select(func.count(LessonProgress.id))
        .join(Lesson, LessonProgress.lesson_id == Lesson.id)
        .join(Module, Lesson.module_id == Module.id)
        .where(Module.course_id == course_id, LessonProgress.completed.is_(True))
    ) or 0
    state = session.get(CourseState, course_id)
    return course, int(completed_count), int(lesson_count), state
