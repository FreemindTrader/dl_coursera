"""Database models.

Lesson progress is attached to a lesson row that the importer upserts by a stable key, so a
library rescan keeps completion state instead of recreating lessons with new identities.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Course(Base):
    __tablename__ = 'courses'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[str] = mapped_column(String(160), default='')
    slug: Mapped[str] = mapped_column(String(320), default='', index=True)
    title: Mapped[str] = mapped_column(String(500), default='')
    description: Mapped[str] = mapped_column(Text, default='')
    artwork_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str] = mapped_column(String(600), default='')
    local_dir: Mapped[str] = mapped_column(Text, unique=True)
    kind: Mapped[str] = mapped_column(String(24), default='course')
    position: Mapped[int] = mapped_column(Integer, default=0)
    collection_slug: Mapped[str] = mapped_column(String(320), default='', index=True)
    collection_title: Mapped[str] = mapped_column(String(500), default='')
    imported_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow
    )

    modules: Mapped[list['Module']] = relationship(
        back_populates='course',
        cascade='all, delete-orphan',
        order_by='Module.position',
    )
    state: Mapped['CourseState | None'] = relationship(
        back_populates='course', cascade='all, delete-orphan', uselist=False
    )


class Module(Base):
    __tablename__ = 'modules'
    __table_args__ = (UniqueConstraint('course_id', 'position', name='uq_module_position'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey('courses.id', ondelete='CASCADE'), index=True
    )
    source_id: Mapped[str] = mapped_column(String(160), default='')
    title: Mapped[str] = mapped_column(String(500), default='')
    description: Mapped[str] = mapped_column(Text, default='')
    position: Mapped[int] = mapped_column(Integer, default=1)

    course: Mapped[Course] = relationship(back_populates='modules')
    lessons: Mapped[list['Lesson']] = relationship(
        back_populates='module',
        cascade='all, delete-orphan',
        order_by='Lesson.position',
    )


class Lesson(Base):
    __tablename__ = 'lessons'
    __table_args__ = (UniqueConstraint('module_id', 'position', name='uq_lesson_position'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    module_id: Mapped[int] = mapped_column(
        ForeignKey('modules.id', ondelete='CASCADE'), index=True
    )
    source_id: Mapped[str] = mapped_column(String(160), default='')
    stable_key: Mapped[str] = mapped_column(String(700), default='', index=True)
    title: Mapped[str] = mapped_column(String(700), default='')
    group_title: Mapped[str] = mapped_column(String(700), default='')
    lesson_type: Mapped[str] = mapped_column(String(24), default='reading')
    position: Mapped[int] = mapped_column(Integer, default=1)
    duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    available: Mapped[bool] = mapped_column(Boolean, default=True)

    module: Mapped[Module] = relationship(back_populates='lessons')
    resources: Mapped[list['Resource']] = relationship(
        back_populates='lesson',
        cascade='all, delete-orphan',
        order_by='Resource.position',
    )
    progress: Mapped['LessonProgress | None'] = relationship(
        back_populates='lesson', cascade='all, delete-orphan', uselist=False
    )


class Resource(Base):
    __tablename__ = 'resources'
    __table_args__ = (UniqueConstraint('lesson_id', 'kind', 'path', name='uq_resource'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lesson_id: Mapped[int] = mapped_column(
        ForeignKey('lessons.id', ondelete='CASCADE'), index=True
    )
    kind: Mapped[str] = mapped_column(String(32), default='attachment')
    path: Mapped[str] = mapped_column(Text, default='')
    language: Mapped[str] = mapped_column(String(24), default='')
    mime: Mapped[str] = mapped_column(String(160), default='')
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    position: Mapped[int] = mapped_column(Integer, default=0)

    lesson: Mapped[Lesson] = relationship(back_populates='resources')


class LessonProgress(Base):
    __tablename__ = 'lesson_progress'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lesson_id: Mapped[int] = mapped_column(
        ForeignKey('lessons.id', ondelete='CASCADE'), unique=True, index=True
    )
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    position_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow
    )

    lesson: Mapped[Lesson] = relationship(back_populates='progress')


class CourseState(Base):
    __tablename__ = 'course_state'

    course_id: Mapped[int] = mapped_column(
        ForeignKey('courses.id', ondelete='CASCADE'), primary_key=True
    )
    last_lesson_id: Mapped[int | None] = mapped_column(
        ForeignKey('lessons.id', ondelete='SET NULL'), nullable=True
    )
    last_accessed: Mapped[dt.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow
    )

    course: Mapped[Course] = relationship(back_populates='state')


class DownloadJob(Base):
    __tablename__ = 'download_jobs'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(320), default='')
    url: Mapped[str] = mapped_column(String(600), default='')
    spec: Mapped[bool] = mapped_column(Boolean, default=False)
    destination: Mapped[str] = mapped_column(Text, default='')
    options_json: Mapped[str] = mapped_column(Text, default='{}')
    status: Mapped[str] = mapped_column(String(24), default='queued', index=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    message: Mapped[str] = mapped_column(Text, default='')
    error: Mapped[str] = mapped_column(Text, default='')
    log_path: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_utcnow)
    started_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)


class Setting(Base):
    __tablename__ = 'settings'

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default='')


class Device(Base):
    """A paired client holding the private half of a server-generated ECDSA key pair."""

    __tablename__ = 'devices'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), default='')
    public_key_pem: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_utcnow)
    last_used_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)

    sessions: Mapped[list['DeviceSession']] = relationship(
        back_populates='device', cascade='all, delete-orphan'
    )


class DeviceSession(Base):
    """A bearer token issued after a successful challenge-signature verification."""

    __tablename__ = 'device_sessions'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(
        ForeignKey('devices.id', ondelete='CASCADE'), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_utcnow)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime)

    device: Mapped[Device] = relationship(back_populates='sessions')
