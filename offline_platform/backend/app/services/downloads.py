"""Download jobs backed by the existing dl_coursera command line.

The platform never reimplements downloading. It validates the URL, builds the existing CLI
command, runs it as a subprocess, records status, and imports the result on success.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import threading
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

from .. import config
from ..models import DownloadJob
from . import importer
from .settings import get_settings, path_setting

SLUG_PATTERN = re.compile(r'^[a-z0-9][a-z0-9-]{1,120}$')
PERCENT_PATTERN = re.compile(r'\[\s*(\d{1,3})\s*%\s*\]')
ALLOWED_HOSTS = {'www.coursera.org', 'coursera.org'}
SPEC_SEGMENTS = {'specializations', 'professional-certificates'}
_active: dict[int, subprocess.Popen] = {}
_active_lock = threading.Lock()
_log_buffers: dict[int, list[str]] = {}


class DownloadError(ValueError):
    pass


def parse_target(url: str) -> tuple[str, bool]:
    """Return (slug, is_specialization) for a Coursera course or certificate URL."""
    value = (url or '').strip()
    if not value:
        raise DownloadError('A Coursera URL is required')
    if '://' not in value:
        value = 'https://' + value
    parsed = urlparse(value)
    if parsed.scheme not in {'http', 'https'}:
        raise DownloadError('Only http and https URLs are accepted')
    if parsed.username or parsed.password:
        raise DownloadError('URLs with credentials are not accepted')
    host = (parsed.hostname or '').lower()
    if host not in ALLOWED_HOSTS:
        raise DownloadError('Only coursera.org URLs are accepted')
    segments = [segment for segment in parsed.path.split('/') if segment]
    if not segments:
        raise DownloadError('The URL does not contain a course slug')
    spec = any(segment in SPEC_SEGMENTS for segment in segments)
    slug = segments[-1].lower()
    if not SLUG_PATTERN.match(slug):
        raise DownloadError('The URL slug is not valid: %s' % slug)
    return slug, spec


def build_command(
    job: DownloadJob,
    *,
    python: str,
    cookies_path: str,
    options: dict,
    script: Path | None = None,
) -> list[str]:
    script = script or config.DOWNLOADER_SCRIPT
    command = [
        python,
        str(script),
        job.slug,
        '--outdir',
        job.destination,
    ]
    if job.spec:
        command.append('--spec')
    if cookies_path:
        command.extend(['--cookies', cookies_path])
    if options.get('quizzes'):
        command.append('--quiz')
    if options.get('reading_audio'):
        command.append('--download-reading-audio')
    subtitles = str(options.get('subtitles') or '').strip()
    if subtitles:
        command.extend(['--subtitles', subtitles])
    return command


def create_job(
    session,
    *,
    url: str,
    destination: str | None,
    options: dict,
) -> DownloadJob:
    slug, spec = parse_target(url)
    settings = get_settings(session)
    root = Path(path_setting(settings, 'library_root'))
    target = Path(destination).expanduser() if destination else Path(
        path_setting(settings, 'download_dir') or root
    )
    target = target.resolve()
    if root.exists() and root.resolve() not in target.parents and target != root.resolve():
        raise DownloadError('The download destination must be inside the library root')
    job = DownloadJob(
        slug=slug,
        url=url if '://' in url else 'https://' + url,
        spec=spec,
        destination=str(target),
        options_json=json.dumps(options or {}),
        status='queued',
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def start_job(job_id: int) -> None:
    thread = threading.Thread(target=run_job, args=(job_id,), daemon=True)
    thread.start()


def resume_interrupted_jobs() -> int:
    """Re-enqueue jobs that were in flight when the process last exited.

    A container restart orphans jobs recorded as queued/running/importing: their
    worker threads and subprocesses died with the old process. Re-queue them and
    start fresh workers; dl_coursera skips content it already downloaded.
    """
    from ..database import SessionLocal

    with SessionLocal() as session:
        stuck = (
            session.query(DownloadJob)
            .filter(DownloadJob.status.in_(['queued', 'running', 'importing']))
            .all()
        )
        job_ids = [job.id for job in stuck]
        for job in stuck:
            job.status = 'queued'
            job.message = 'Resumed after restart'
        session.commit()
    for job_id in job_ids:
        start_job(job_id)
    return len(job_ids)


def _update(job_id: int, **values) -> None:
    from ..database import SessionLocal

    with SessionLocal() as session:
        job = session.get(DownloadJob, job_id)
        if job is None:
            return
        for key, value in values.items():
            setattr(job, key, value)
        session.commit()


def _append_log(job_id: int, line: str) -> None:
    buffer = _log_buffers.setdefault(job_id, [])
    buffer.append(line)
    if len(buffer) > 200:
        del buffer[:50]
    path = config.DATA_DIR / 'logs' / ('%s.log' % job_id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as handle:
            handle.write(line + '\n')
    except OSError:
        pass


def run_job(job_id: int) -> None:
    from ..database import SessionLocal

    with SessionLocal() as session:
        job = session.get(DownloadJob, job_id)
        if job is None or job.status not in {'queued', 'retrying'}:
            return
        settings = get_settings(session)
        python = settings.get('downloader_python') or 'python'
        cookies_path = path_setting(settings, 'cookies_path')
        slug = job.slug

        # The platform owns authentication: fail fast with an actionable message when the
        # stored session is missing or rejected, instead of letting the scraper error out.
        if cookies_path:
            from . import auth_manager, coursera_api

            try:
                auth_manager.validate_for_download(settings, config.DATA_DIR)
            except coursera_api.CourseraAuthError as exc:
                job.status = 'failed'
                job.message = 'Coursera authentication failed'
                job.error = str(exc)
                job.finished_at = dt.datetime.now(dt.timezone.utc)
                session.commit()
                return

        try:
            options = json.loads(job.options_json or '{}')
        except ValueError:
            options = {}
        command = build_command(
            job,
            python=python,
            cookies_path=cookies_path,
            options=options,
        )
        job.status = 'running'
        job.started_at = dt.datetime.now(dt.timezone.utc)
        job.message = 'Starting downloader'
        job.progress = 2.0
        session.commit()
        slug = job.slug

    _append_log(job_id, '$ ' + ' '.join(command))
    log_path = str(config.DATA_DIR / 'logs' / ('%s.log' % job_id))
    _update(job_id, log_path=log_path)

    try:
        process = subprocess.Popen(
            command,
            cwd=str(config.REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            bufsize=1,
        )
    except OSError as exc:
        _update(
            job_id,
            status='failed',
            message='Could not start the downloader',
            error=str(exc),
            finished_at=dt.datetime.now(dt.timezone.utc),
        )
        return

    with _active_lock:
        _active[job_id] = process

    progress = 10.0
    try:
        assert process.stdout is not None
        for line in process.stdout:
            text = line.rstrip()
            if not text:
                continue
            _append_log(job_id, text)
            # tqdm prints e.g. "[ 21%] 20/96 Crawling..." — map the real percentage
            # into the 10..90 range instead of advancing one point per log line.
            match = PERCENT_PATTERN.search(text)
            if match:
                reported = min(100.0, max(0.0, float(match.group(1))))
                progress = max(progress, 10.0 + reported * 0.8)
            else:
                progress = min(90.0, progress + 0.2)
            _update(job_id, message=text[:300], progress=progress)
        code = process.wait()
    finally:
        if process.stdout is not None:
            process.stdout.close()
        with _active_lock:
            _active.pop(job_id, None)

    if code == 0:
        _update(job_id, status='importing', progress=95.0, message='Download complete, importing library')
        with SessionLocal() as session:
            stats = importer.import_library(
                session,
                Path(path_setting(get_settings(session), 'library_root')),
                media_root=Path(path_setting(get_settings(session), 'media_root')),
            )
        _update(
            job_id,
            status='completed',
            progress=100.0,
            message='Completed: %s courses, %s lessons imported' % (stats.courses, stats.lessons),
            finished_at=dt.datetime.now(dt.timezone.utc),
        )
    else:
        _update(
            job_id,
            status='cancelled' if code in (-15, 1) and _cancelled.get(job_id) else 'failed',
            message='Downloader exited with code %s' % code,
            error='exit code %s' % code,
            finished_at=dt.datetime.now(dt.timezone.utc),
        )
    _cancelled.discard(job_id)


_cancelled: set[int] = set()


def cancel_job(job_id: int) -> bool:
    with _active_lock:
        process = _active.get(job_id)
    if process is None:
        return False
    _cancelled.add(job_id)
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
    _update(
        job_id,
        status='cancelled',
        message='Cancelled by user',
        finished_at=dt.datetime.now(dt.timezone.utc),
    )
    return True


def recent_log(job_id: int, limit: int = 40) -> list[str]:
    return list(_log_buffers.get(job_id, [])[-limit:])


def file_log(job_id: int, limit: int = 40) -> list[str]:
    path = config.DATA_DIR / 'logs' / ('%s.log' % job_id)
    if not path.is_file():
        return recent_log(job_id, limit)
    try:
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return recent_log(job_id, limit)
    return lines[-limit:]
