from __future__ import annotations

import asyncio
import datetime as dt
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..models import DownloadJob
from ..schemas import DownloadCreate, DownloadDetailOut, DownloadOut
from ..services import downloads as service

router = APIRouter(prefix='/api/downloads', tags=['downloads'])


def _out(job: DownloadJob) -> DownloadOut:
    return DownloadOut(
        id=job.id,
        slug=job.slug,
        url=job.url,
        spec=job.spec,
        destination=job.destination,
        status=job.status,
        progress=round(float(job.progress), 1),
        message=job.message,
        error=job.error,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


@router.post('', response_model=DownloadOut, status_code=201)
def create_download(payload: DownloadCreate, db: Session = Depends(get_db)) -> DownloadOut:
    try:
        job = service.create_job(
            db,
            url=payload.url,
            destination=payload.destination,
            options=payload.options.model_dump(),
        )
    except service.DownloadError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    service.start_job(job.id)
    return _out(job)


@router.get('', response_model=list[DownloadOut])
def list_downloads(db: Session = Depends(get_db)) -> list[DownloadOut]:
    jobs = db.scalars(select(DownloadJob).order_by(DownloadJob.id.desc()).limit(50)).all()
    return [_out(job) for job in jobs]


@router.get('/events')
async def events():
    async def stream():
        while True:
            with SessionLocal() as session:
                jobs = session.scalars(
                    select(DownloadJob).order_by(DownloadJob.id.desc()).limit(20)
                ).all()
                payload = [
                    {
                        'id': job.id,
                        'status': job.status,
                        'progress': round(float(job.progress), 1),
                        'message': job.message,
                    }
                    for job in jobs
                ]
            yield 'data: %s\n\n' % json.dumps(payload)
            await asyncio.sleep(2)

    return StreamingResponse(stream(), media_type='text/event-stream', headers={'Cache-Control': 'no-cache'})


@router.get('/{job_id}', response_model=DownloadDetailOut)
def download_detail(job_id: int, db: Session = Depends(get_db)) -> DownloadDetailOut:
    job = db.get(DownloadJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail='Download job not found')
    base = _out(job)
    return DownloadDetailOut(**base.model_dump(), recent_log=service.file_log(job_id))


@router.post('/{job_id}/cancel', response_model=DownloadOut)
def cancel_download(job_id: int, db: Session = Depends(get_db)) -> DownloadOut:
    job = db.get(DownloadJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail='Download job not found')
    if job.status not in {'queued', 'running', 'importing'}:
        raise HTTPException(status_code=409, detail='This job is not running')
    if not service.cancel_job(job_id):
        job.status = 'cancelled'
        job.message = 'Cancelled before start'
        job.finished_at = dt.datetime.now(dt.timezone.utc)
        db.commit()
    db.refresh(job)
    return _out(job)


@router.post('/{job_id}/retry', response_model=DownloadOut, status_code=201)
def retry_download(job_id: int, db: Session = Depends(get_db)) -> DownloadOut:
    job = db.get(DownloadJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail='Download job not found')
    try:
        options = json.loads(job.options_json or '{}')
    except ValueError:
        options = {}
    try:
        new_job = service.create_job(
            db,
            url=job.url,
            destination=job.destination,
            options=options,
        )
    except service.DownloadError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    service.start_job(new_job.id)
    return _out(new_job)
