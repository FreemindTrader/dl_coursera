"""Read models for the library API."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..models import Course, CourseState, Lesson, LessonProgress, Module, Resource
from ..schemas import (
    CourseDetailOut,
    CourseSummaryOut,
    LessonOut,
    LessonSearchOut,
    ModuleOut,
    ProgressOut,
    ResourceOut,
)


def _counts_subqueries():
    lessons = (
        select(Module.course_id.label('course_id'), func.count(Lesson.id).label('lesson_count'))
        .join(Lesson, Lesson.module_id == Module.id)
        .group_by(Module.course_id)
        .subquery()
    )
    modules = (
        select(Module.course_id.label('course_id'), func.count(Module.id).label('module_count'))
        .group_by(Module.course_id)
        .subquery()
    )
    distinct_groups = (
        select(Module.course_id.label('course_id'), Lesson.module_id, Lesson.group_title)
        .join(Lesson, Lesson.module_id == Module.id)
        .where(Lesson.group_title != '')
        .distinct()
        .subquery()
    )
    groups = (
        select(
            distinct_groups.c.course_id,
            func.count().label('group_count'),
        )
        .group_by(distinct_groups.c.course_id)
        .subquery()
    )
    completed = (
        select(
            Module.course_id.label('course_id'),
            func.count(LessonProgress.id).label('completed_count'),
        )
        .join(Lesson, Lesson.module_id == Module.id)
        .join(LessonProgress, LessonProgress.lesson_id == Lesson.id)
        .where(LessonProgress.completed.is_(True))
        .group_by(Module.course_id)
        .subquery()
    )
    return lessons, modules, groups, completed


def list_course_summaries(
    session: Session,
    *,
    query: str | None = None,
    collection: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[CourseSummaryOut], int]:
    lessons, modules, groups, completed = _counts_subqueries()
    statement = (
        select(
            Course,
            func.coalesce(modules.c.module_count, 0),
            func.coalesce(lessons.c.lesson_count, 0),
            func.coalesce(groups.c.group_count, 0),
            func.coalesce(completed.c.completed_count, 0),
        )
        .outerjoin(modules, modules.c.course_id == Course.id)
        .outerjoin(lessons, lessons.c.course_id == Course.id)
        .outerjoin(groups, groups.c.course_id == Course.id)
        .outerjoin(completed, completed.c.course_id == Course.id)
    )
    if query:
        needle = '%%%s%%' % query.strip()
        statement = statement.where(
            or_(
                Course.title.ilike(needle),
                Course.description.ilike(needle),
                Course.slug.ilike(needle),
                Course.collection_title.ilike(needle),
            )
        )
    if collection:
        statement = statement.where(Course.collection_slug == collection)
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    statement = (
        statement.order_by(
            case((Course.collection_title == '', 1), else_=0),
            Course.collection_title.asc(),
            Course.position.asc(),
            Course.title.asc(),
        )
        .limit(max(1, min(limit, 500)))
        .offset(max(0, offset))
    )
    rows = session.execute(statement).all()
    states = {
        state.course_id: state
        for state in session.scalars(select(CourseState))
    }
    summaries = [
        _summary(
            course,
            int(module_count),
            int(lesson_count),
            int(group_count),
            int(done),
            states.get(course.id),
        )
        for course, module_count, lesson_count, group_count, done in rows
    ]
    return summaries, int(total)


def _summary(
    course: Course,
    module_count: int,
    lesson_count: int,
    group_count: int,
    completed_count: int,
    state: CourseState | None,
) -> CourseSummaryOut:
    percent = (completed_count / lesson_count * 100.0) if lesson_count else 0.0
    return CourseSummaryOut(
        id=course.id,
        slug=course.slug,
        title=course.title,
        description=course.description,
        kind=course.kind,
        collection_slug=course.collection_slug,
        collection_title=course.collection_title,
        artwork_url='/api/artwork/%s' % course.id if course.artwork_path else None,
        source_url=course.source_url,
        module_count=module_count,
        lesson_count=lesson_count,
        group_count=group_count,
        completed_count=completed_count,
        progress_percent=round(percent, 1),
        last_lesson_id=state.last_lesson_id if state else None,
        last_accessed=state.last_accessed if state else None,
    )


def get_course(session: Session, course_id: int) -> Course | None:
    return session.scalar(
        select(Course)
        .where(Course.id == course_id)
        .options(
            selectinload(Course.modules)
            .selectinload(Module.lessons)
            .selectinload(Lesson.resources),
            selectinload(Course.modules)
            .selectinload(Module.lessons)
            .selectinload(Lesson.progress),
            selectinload(Course.state),
        )
    )


def lesson_out(lesson: Lesson) -> LessonOut:
    progress = lesson.progress
    has_subtitles = any(resource.kind == 'subtitle' for resource in lesson.resources)
    return LessonOut(
        id=lesson.id,
        module_id=lesson.module_id,
        title=lesson.title,
        group_title=lesson.group_title,
        lesson_type=lesson.lesson_type,
        position=lesson.position,
        duration=lesson.duration,
        available=lesson.available,
        has_subtitles=has_subtitles,
        progress=ProgressOut(
            completed=bool(progress.completed) if progress else False,
            position_seconds=float(progress.position_seconds) if progress else 0.0,
            updated_at=progress.updated_at if progress else None,
        ),
        resources=[
            ResourceOut(
                id=resource.id,
                kind=resource.kind,
                name=Path(resource.path).name,
                language=resource.language,
                mime=resource.mime,
                available=resource.available,
            )
            for resource in lesson.resources
        ],
    )


def course_detail(course: Course) -> CourseDetailOut:
    lessons = [lesson for module in course.modules for lesson in module.lessons]
    completed = sum(1 for lesson in lessons if lesson.progress and lesson.progress.completed)
    group_count = len(
        {
            (module.id, lesson.group_title)
            for module in course.modules
            for lesson in module.lessons
            if lesson.group_title
        }
    )
    state = course.state
    percent = (completed / len(lessons) * 100.0) if lessons else 0.0
    summary = CourseSummaryOut(
        id=course.id,
        slug=course.slug,
        title=course.title,
        description=course.description,
        kind=course.kind,
        collection_slug=course.collection_slug,
        collection_title=course.collection_title,
        artwork_url='/api/artwork/%s' % course.id if course.artwork_path else None,
        source_url=course.source_url,
        module_count=len(course.modules),
        lesson_count=len(lessons),
        group_count=group_count,
        completed_count=completed,
        progress_percent=round(percent, 1),
        last_lesson_id=state.last_lesson_id if state else None,
        last_accessed=state.last_accessed if state else None,
    )
    return CourseDetailOut(
        **summary.model_dump(),
        modules=[
            ModuleOut(
                id=module.id,
                title=module.title,
                description=module.description,
                position=module.position,
                lessons=[lesson_out(lesson) for lesson in module.lessons],
            )
            for module in course.modules
        ],
    )


def get_lesson(session: Session, lesson_id: int) -> Lesson | None:
    return session.scalar(
        select(Lesson)
        .where(Lesson.id == lesson_id)
        .options(
            selectinload(Lesson.resources),
            selectinload(Lesson.progress),
            selectinload(Lesson.module),
        )
    )


def search_lessons(session: Session, query: str, limit: int = 30) -> list[LessonSearchOut]:
    needle = '%%%s%%' % query.strip()
    rows = session.execute(
        select(Lesson, Module, Course)
        .join(Module, Lesson.module_id == Module.id)
        .join(Course, Module.course_id == Course.id)
        .where(or_(Lesson.title.ilike(needle), Module.title.ilike(needle)))
        .order_by(Course.title.asc(), Module.position.asc(), Lesson.position.asc())
        .limit(max(1, min(limit, 100)))
    ).all()
    return [
        LessonSearchOut(
            lesson_id=lesson.id,
            course_id=course.id,
            course_title=course.title,
            module_title=module.title,
            title=lesson.title,
            lesson_type=lesson.lesson_type,
        )
        for lesson, module, course in rows
    ]
