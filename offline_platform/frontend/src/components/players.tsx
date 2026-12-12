import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useRef, useState } from 'react';
import { apiText, type Lesson } from '../api';

type Cue = { start: number; end: number; text: string };

function parseTimestamp(value: string): number {
  const parts = value.trim().split(':');
  const seconds = Number(parts.pop()?.replace(',', '.') ?? 0);
  const minutes = Number(parts.pop() ?? 0);
  const hours = Number(parts.pop() ?? 0);
  return hours * 3600 + minutes * 60 + seconds;
}

export function parseVtt(body: string): Cue[] {
  const cues: Cue[] = [];
  const blocks = body.replace(/\r/g, '').split(/\n\n+/);
  for (const block of blocks) {
    const lines = block.split('\n').filter(Boolean);
    const timingIndex = lines.findIndex((line) => line.includes('-->'));
    if (timingIndex === -1) continue;
    const [from, to] = lines[timingIndex].split('-->');
    const text = lines.slice(timingIndex + 1).join(' ').replace(/<[^>]+>/g, '').trim();
    if (!text) continue;
    cues.push({ start: parseTimestamp(from), end: parseTimestamp(to), text });
  }
  return cues;
}

const speeds = [0.75, 1, 1.25, 1.5, 2];

function initialSpeed(): number {
  const stored = Number(localStorage.getItem('oc-playback-speed'));
  return speeds.includes(stored) ? stored : 1;
}

function SpeedControl({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  return (
    <div className="flex items-center gap-1 text-xs text-slate-500">
      <span className="mr-1">Speed</span>
      {speeds.map((speed) => (
        <button
          key={speed}
          onClick={() => onChange(speed)}
          className={`rounded px-1.5 py-0.5 ${value === speed ? 'bg-brand-700 text-white' : 'hover:bg-slate-100'}`}
          aria-pressed={value === speed}
        >
          {speed}×
        </button>
      ))}
    </div>
  );
}

type PlayerProps = {
  lesson: Lesson;
  onSavePosition: (seconds: number) => void;
  onCompleted: () => void;
};

export function VideoLesson({ lesson, onSavePosition, onCompleted }: PlayerProps) {
  const video = useRef<HTMLVideoElement>(null);
  const [speed, setSpeed] = useState(initialSpeed);
  const [resumed, setResumed] = useState(false);
  const lastSaved = useRef(0);

  const tracks = useMemo(() => {
    const seen = new Set<string>();
    return lesson.resources.filter((resource) => {
      if (resource.kind !== 'subtitle') return false;
      const key = resource.language || 'und';
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }, [lesson.resources]);

  useEffect(() => {
    const element = video.current;
    if (!element) return;
    const onLoaded = () => {
      element.playbackRate = speed;
      const saved = lesson.progress.position_seconds;
      if (!resumed && saved > 1 && Number.isFinite(element.duration) && saved < element.duration - 3) {
        element.currentTime = saved;
        setResumed(true);
      }
    };
    const onEnded = () => {
      onSavePosition(element.duration || element.currentTime);
      onCompleted();
    };
    const onPause = () => onSavePosition(element.currentTime);
    element.addEventListener('loadedmetadata', onLoaded);
    element.addEventListener('ended', onEnded);
    element.addEventListener('pause', onPause);
    return () => {
      element.removeEventListener('loadedmetadata', onLoaded);
      element.removeEventListener('ended', onEnded);
      element.removeEventListener('pause', onPause);
    };
  }, [lesson.progress.position_seconds, onCompleted, onSavePosition, resumed, speed]);

  useEffect(() => {
    if (video.current) video.current.playbackRate = speed;
  }, [speed]);

  useEffect(() => {
    const interval = window.setInterval(() => {
      const element = video.current;
      if (!element || element.paused) return;
      const now = element.currentTime;
      if (Math.abs(now - lastSaved.current) >= 10) {
        lastSaved.current = now;
        onSavePosition(now);
      }
    }, 10_000);
    return () => window.clearInterval(interval);
  }, [onSavePosition]);

  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const element = video.current;
    if (!element) return;
    if (event.key === ' ') {
      event.preventDefault();
      if (element.paused) void element.play();
      else element.pause();
    } else if (event.key === 'ArrowRight') {
      element.currentTime = Math.min(element.duration || 0, element.currentTime + 5);
    } else if (event.key === 'ArrowLeft') {
      element.currentTime = Math.max(0, element.currentTime - 5);
    } else if (event.key.toLowerCase() === 'f') {
      void element.requestFullscreen?.();
    }
  };

  const source = lesson.resources.find((resource) => resource.kind === 'video');
  if (!source) return <UnavailableMedia kind="video" />;

  return (
    <div>
      <div className="overflow-hidden rounded-xl bg-black shadow-card" tabIndex={0} onKeyDown={onKeyDown} aria-label="Video player">
        <video ref={video} controls preload="metadata" className="aspect-video w-full bg-black" poster="" crossOrigin="use-credentials">
          <source src={`/api/library/resources/${source.id}/file`} type={source.mime || 'video/mp4'} />
          {tracks.map((track) => (
            <track
              key={track.id}
              kind="subtitles"
              src={`/api/library/lessons/${lesson.id}/subtitles?language=${encodeURIComponent(track.language)}`}
              srcLang={track.language || 'en'}
              label={track.language ? track.language.toUpperCase() : 'Subtitles'}
              default={track === tracks[0]}
            />
          ))}
          Your browser cannot play this video.
        </video>
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
        <SpeedControl value={speed} onChange={setSpeed} />
        <p className="text-xs text-slate-400">Space: play · ←/→: seek 5 s · F: fullscreen</p>
      </div>
      {resumed ? <p className="mt-2 text-xs text-slate-500">Resumed from {Math.floor(lesson.progress.position_seconds)} s.</p> : null}
      {tracks.length === 0 ? <p className="mt-2 text-xs text-amber-600">No subtitle track was downloaded for this lesson.</p> : null}
    </div>
  );
}

export function AudioLesson({ lesson, onSavePosition, onCompleted }: PlayerProps) {
  const audio = useRef<HTMLAudioElement>(null);
  const [speed, setSpeed] = useState(initialSpeed);
  const [showTranscript, setShowTranscript] = useState(true);
  const [currentTime, setCurrentTime] = useState(0);
  const lastSaved = useRef(0);

  const source = lesson.resources.find((resource) => resource.kind === 'audio');
  const transcript = useQuery({
    queryKey: ['transcript', lesson.id],
    queryFn: () => apiText(`/api/library/lessons/${lesson.id}/transcript`),
    enabled: showTranscript,
    retry: false,
  }).data;

  const subtitles = useQuery({
    queryKey: ['subtitles', lesson.id],
    queryFn: () => fetch(`/api/library/lessons/${lesson.id}/subtitles`).then((response) => (response.ok ? response.text() : '')),
    enabled: lesson.has_subtitles,
  }).data;
  const cues = useMemo(() => (subtitles ? parseVtt(subtitles) : []), [subtitles]);
  const activeCue = cues.find((cue) => currentTime >= cue.start && currentTime <= cue.end);

  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    const onLoaded = () => {
      element.playbackRate = speed;
      const saved = lesson.progress.position_seconds;
      if (saved > 1 && Number.isFinite(element.duration) && saved < element.duration - 3) {
        element.currentTime = saved;
      }
    };
    element.addEventListener('loadedmetadata', onLoaded);
    return () => element.removeEventListener('loadedmetadata', onLoaded);
  }, [lesson.progress.position_seconds, speed]);

  useEffect(() => {
    if (audio.current) audio.current.playbackRate = speed;
  }, [speed]);

  useEffect(() => {
    const interval = window.setInterval(() => {
      const element = audio.current;
      if (!element || element.paused) return;
      if (Math.abs(element.currentTime - lastSaved.current) >= 10) {
        lastSaved.current = element.currentTime;
        onSavePosition(element.currentTime);
      }
    }, 10_000);
    return () => window.clearInterval(interval);
  }, [onSavePosition]);

  if (!source) return <UnavailableMedia kind="audio" />;

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
        <div className="mb-3 flex items-center gap-3">
          <div className="grid h-12 w-12 place-items-center rounded-full bg-brand-700 text-white">
            <svg className="h-6 w-6" viewBox="0 0 20 20" fill="currentColor" aria-hidden>
              <path d="M9 3.5a1 1 0 0 1 1 1v11a1 1 0 0 1-1.6.8L5 13.5H3.5A1.5 1.5 0 0 1 2 12V8a1.5 1.5 0 0 1 1.5-1.5H5l3.4-2.8a1 1 0 0 1 .6-.2Z" />
            </svg>
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-800">Narration audio</p>
            <p className="text-xs text-slate-500">Downloaded MP3 · plays fully offline</p>
          </div>
        </div>
        <audio
          ref={audio}
          controls
          preload="metadata"
          className="w-full"
          src={`/api/library/resources/${source.id}/file`}
          onTimeUpdate={(event) => setCurrentTime(event.currentTarget.currentTime)}
          onEnded={() => {
            onSavePosition(audio.current?.duration ?? 0);
            onCompleted();
          }}
          onPause={() => onSavePosition(audio.current?.currentTime ?? 0)}
        />
        <div className="mt-2 flex items-center justify-between">
          <SpeedControl value={speed} onChange={setSpeed} />
        </div>
        {activeCue ? (
          <p className="mt-3 rounded bg-white px-3 py-2 text-sm text-slate-700 shadow-sm">{activeCue.text}</p>
        ) : null}
      </div>

      <div>
        <button className="text-sm font-medium text-brand-700 hover:underline" onClick={() => setShowTranscript((open) => !open)}>
          {showTranscript ? 'Hide transcript' : 'Show transcript'}
        </button>
        {showTranscript ? (
          <div className="mt-2 max-h-80 overflow-auto rounded-lg border border-slate-200 bg-white p-4 text-sm leading-relaxed text-slate-700">
            {transcript ? (
              <div className="whitespace-pre-wrap">{transcript}</div>
            ) : (
              <p className="text-slate-500">
                {lesson.has_subtitles
                  ? 'Subtitle cues are shown above the player while audio plays.'
                  : 'No transcript was downloaded for this lesson.'}
              </p>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export function ReadingLesson({ lesson, courseId }: { lesson: Lesson; courseId: number }) {
  const reading = lesson.resources.filter((resource) => resource.kind === 'reading');
  if (reading.length === 0) return <UnavailableMedia kind="reading" />;
  return (
    <div>
      <iframe
        title={lesson.title}
        src={`/api/library/lessons/${lesson.id}/reading`}
        sandbox=""
        referrerPolicy="no-referrer"
        className="h-[70vh] w-full rounded-xl border border-slate-200 bg-white shadow-card"
      />
      <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
        <span>Rendered safely from the downloaded reading page. Scripts and remote resources are blocked.</span>
        <a
          href={`/api/library/lessons/${lesson.id}/reading`}
          target="_blank"
          rel="noreferrer noopener"
          className="font-medium text-brand-700 hover:underline"
        >
          Open full page
        </a>
      </div>
      <p className="sr-only">Course {courseId}</p>
    </div>
  );
}

export function UnavailableMedia({ kind }: { kind: string }) {
  const message = kind && kind !== 'unavailable'
    ? `No ${kind} file is available offline.`
    : 'No offline copy is available for this item.';
  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
      <p className="font-semibold">{message}</p>
      <p className="mt-1">
        This item was not downloadable, was skipped, or belongs to an external lab. Nothing is
        fabricated to fill the gap.
      </p>
    </div>
  );
}

export function AttachmentLinks({ lesson }: { lesson: Lesson }) {
  const attachments = lesson.resources.filter((resource) => resource.kind === 'attachment');
  if (attachments.length === 0) return null;
  return (
    <section className="mt-8">
      <h2 className="text-sm font-semibold text-slate-800">Downloadable resources</h2>
      <ul className="mt-2 divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white text-sm">
        {attachments.map((attachment) => (
          <li key={attachment.id} className="flex items-center justify-between gap-4 px-4 py-2">
            <span className="truncate text-slate-700">{attachment.name || 'Attachment'}</span>
            <a
              className="shrink-0 text-xs font-medium text-brand-700 hover:underline"
              href={`/api/library/resources/${attachment.id}/file`}
              download
            >
              Download
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
