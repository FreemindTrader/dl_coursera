import logging
import argparse
import os
import pickle
import json
import re
import socket
import sys
import textwrap
from urllib.parse import unquote

# A stalled Coursera API response must not hang the whole download forever.
# requests calls without an explicit timeout inherit this socket default.
socket.setdefaulttimeout(60)

import requests

from tqdm import tqdm

import dl_coursera

from dl_coursera.lib.misc import (
    change_ext,
    get_latest_app_version,
    get_current_app_version,
)
from dl_coursera.lib.TaskScheduler import TaskScheduler
from dl_coursera.Crawler import Crawler, login
from dl_coursera.DLTaskGatherer import DLTaskGatherer
from dl_coursera.Downloader import DownloaderBuiltin
from dl_coursera.define import *
from dl_coursera.media_export import cli as media_cli


def _dir_cache(outdir, slug):
    return os.path.join(outdir, slug, '.cache')


def _file_log(outdir, slug):
    return os.path.join(_dir_cache(outdir, slug), 'main.log')


def _file_pkl_crawl(outdir, slug):
    return os.path.join(_dir_cache(outdir, slug), 'crawl.pkl')


def _file_json_options(outdir, slug):
    return os.path.join(_dir_cache(outdir, slug), 'options.json')


def _options_for_cache(args):
    return {
        'quiz': args.get('quiz', False),
        'download_reading_audio': args.get('download_reading_audio', False),
    }


def _parse_subtitles(value):
    if not value:
        return None
    langs = value.split(',')
    if any(not lang or lang != lang.strip() for lang in langs):
        raise argparse.ArgumentTypeError(
            '--subtitles must be comma-separated language codes without spaces'
        )
    return langs


def _refresh_cache(outdir, slug, args):
    """Invalidate the crawl cache when crawl-affecting options change."""

    options = _options_for_cache(args)
    options_file = _file_json_options(outdir, slug)

    old_options = None
    if os.path.exists(options_file):
        try:
            with open(options_file, encoding='UTF-8') as ifs:
                old_options = json.load(ifs)
        except (OSError, ValueError):
            pass

    if old_options == options:
        return

    file_pkl = _file_pkl_crawl(outdir, slug)
    cache_files = {file_pkl, change_ext(file_pkl, 'json')}

    crawl_options = ('quiz', 'download_reading_audio')
    if old_options is not None and all(
        old_options.get(key) == options[key] for key in crawl_options
    ):
        cache_files = set()

    for filename in cache_files:
        try:
            os.remove(filename)
        except FileNotFoundError:
            pass

    with open(options_file, 'w', encoding='UTF-8') as ofs:
        json.dump(options, ofs, indent=4)


def crawl(
    cookies_file, slug, outdir, is_spec, include_quiz=False, download_reading_audio=False
):
    file_pkl = _file_pkl_crawl(outdir, slug)
    if os.path.exists(file_pkl):
        with open(file_pkl, 'rb') as ifs:
            return pickle.load(ifs)

    with requests.Session() as sess:
        login(sess, cookies_file=cookies_file)

        # Check whether the specialization/course exists

        if is_spec:
            if 'elements' not in sess.get(URL_SPEC(slug)).json():
                raise SpecNotExistExcepton(slug)
        else:
            if 'elements' not in sess.get(URL_COURSE_1(slug)).json():
                raise CourseNotExistExcepton(slug)

        # Check whether the cookies_file expires

        course = Course(slug=COURSE_0)
        d = sess.get(URL_COURSE_1(course['slug'])).json()
        course['id'] = d['elements'][0]['id']

        d = sess.get(URL_COURSE_REFERENCES(course['id'])).json()
        if d.get('errorCode') == 'Not Authorized':
            raise CookiesExpiredException()
        assert 'errorCode' not in d

    with TaskScheduler() as ts, requests.Session() as sess:
        with tqdm(
            desc='Crawling...',
            bar_format='{bar:31} [{percentage:3.0f}%] {n_fmt}/{total_fmt} {desc}',
        ) as bar:
            total = 0
            done = 0

            def _hook_add():
                nonlocal total
                total += 1
                bar.reset(total)
                bar.update(done)
                bar.refresh()

            def _hook_done():
                nonlocal done
                done += 1
                bar.update()
                bar.refresh()

            def _hook_retry():
                bar.refresh()

            ts.start(
                n_worker=1,
                hook_add=_hook_add,
                hook_done=_hook_done,
                hook_retry=_hook_retry,
            )
            crawler = Crawler(
                ts=ts,
                sess=sess,
                cookies_file=cookies_file,
                include_quiz=include_quiz,
                download_reading_audio=download_reading_audio,
            )
            soc = crawler.crawl(slug=slug, is_spec=is_spec)

    with open(file_pkl, 'wb') as ofs:
        pickle.dump(soc, ofs)

    file_json = change_ext(file_pkl, 'json')
    with open(file_json, 'w', encoding='UTF-8') as ofs:
        ofs.write(soc.to_json())

    return soc


def gather_dl_tasks(
    outdir, soc, subtitle_langs=None, download_reading_audio=False, return_manifest=False
):
    gatherer = DLTaskGatherer(
        soc=soc,
        outdir=outdir,
        subtitle_langs=subtitle_langs,
        download_reading_audio=download_reading_audio,
    )
    dl_tasks = gatherer.gather()
    if return_manifest:
        return dl_tasks, gatherer.audio_manifest
    return dl_tasks


def _postprocess_reading_audio(
    audio_manifest,
    *,
    generate_subtitle_files=False,
    generate_mp4=False,
    alignment_device='auto',
    alignment_language='en',
    alignment_model=None,
):
    """Generate optional subtitle and MP4 files after downloads complete."""

    if not (generate_subtitle_files or generate_mp4):
        return

    from dl_coursera import reading_audio

    for entry in audio_manifest or []:
        audio_path = entry.get('audio')
        basename = entry.get('basename')
        if not audio_path or not basename or not os.path.isfile(audio_path):
            logging.warning(
                '[reading-audio] skipping post-processing; audio file is missing: %s',
                audio_path,
            )
            continue

        output_base = os.path.join(os.path.dirname(audio_path), basename)
        name = entry.get('name') or basename

        if generate_subtitle_files:
            text = entry.get('text') or ''
            if not text.strip():
                logging.warning(
                    '[reading-audio] skipping subtitles for %s; reading text is empty',
                    name,
                )
            else:
                try:
                    segments, paths, stats = reading_audio.generate_subtitles(
                        audio_path,
                        text,
                        output_base,
                        language=alignment_language,
                        device=alignment_device,
                        alignment_model=alignment_model,
                        report_path=output_base + '.subtitle-report.json',
                        return_stats=True,
                    )
                    logging.info(
                        '[reading-audio] wrote %d subtitle cues for %s: %s',
                        len(segments),
                        name,
                        ', '.join(paths),
                    )
                    logging.info(
                        '[reading-audio] alignment coverage %.1f%% '
                        '(%d/%d words), max cue %.2fs',
                        stats['coverage'] * 100,
                        stats['timed_words'],
                        stats['source_words'],
                        stats['max_cue_duration'],
                    )
                    for unresolved in stats['unresolved_sentences']:
                        logging.warning(
                            '[reading-audio] unresolved text for %s (%s): %s',
                            name,
                            unresolved['reason'],
                            unresolved['text'][:120],
                        )
                except Exception as exc:
                    logging.error(
                        '[reading-audio] subtitle generation failed for %s: %s: %s',
                        name,
                        type(exc).__name__,
                        exc,
                    )

        if generate_mp4:
            try:
                output_path = reading_audio.create_mp4(
                    audio_path, output_base + '.mp4'
                )
                logging.info('[reading-audio] wrote MP4 for %s: %s', name, output_path)
            except Exception as exc:
                logging.error(
                    '[reading-audio] MP4 generation failed for %s: %s: %s',
                    name,
                    type(exc).__name__,
                    exc,
                )


def download(dl_tasks):
    """Download every task and return the tasks that failed permanently."""

    if len(dl_tasks) == 0:
        return []

    with TaskScheduler() as ts:
        with tqdm(
            desc='Downloading...',
            bar_format='{bar:31} [{percentage:3.0f}%] {n_fmt}/{total_fmt} {desc}',
            total=len(dl_tasks),
        ) as bar:

            def _hook_done():
                bar.update(1)
                bar.refresh()

            def _hook_retry():
                bar.refresh()

            ts.start(n_worker=1, hook_done=_hook_done, hook_retry=_hook_retry)
            _cls_downloader = DownloaderBuiltin
            return _cls_downloader(dl_tasks=dl_tasks, ts=ts).download()


def _report_download_failures(failures):
    if not failures:
        return
    logging.error(
        '#Download failures: %d task(s) did not complete after all retries',
        len(failures),
    )
    # DownloaderBuiltin.download() returns a list of task kwargs dicts.
    # Accept (task, traceback) tuples too for callers using TaskScheduler.wait() directly.
    for failure in failures:
        if isinstance(failure, dict):
            filename = failure.get('filename', '?')
            last_line = ''
        else:
            task, tb_msg = failure
            filename = (task.kwargs or {}).get('filename', '?')
            last_line = (tb_msg or '').strip().splitlines()[-1] if tb_msg else ''
        logging.error('[download-failed] %s: %s', filename, last_line)


def _signed_asset_suffix(value):
    """Normalise a signed Coursera asset name to its expiry/hmac suffix."""

    text = unquote(str(value or '')).replace('&amp;', '&')
    marker = text.find('expiry=')
    if marker < 0:
        return ''
    start = marker
    while start > 0 and text[start - 1] in '_?&':
        start -= 1
    return text[start:].casefold()


_SIGNED_ASSET_REF = re.compile(r'([^\s"\'<>/]*expiry[^\s"\'<>/]*)', re.IGNORECASE)


def _rewrite_asset_references(outdir, slug):
    """Point stored HTML at filenames shortened for Windows' per-component path limit."""
    root = os.path.join(outdir, slug)
    mapping = {}
    for base, _dirs, files in os.walk(root):
        if '.filename-map.json' in files:
            try:
                with open(os.path.join(base, '.filename-map.json'), encoding='utf-8') as f:
                    mapping.update(json.load(f))
            except (OSError, ValueError):
                pass
    if not mapping:
        return
    # Coursera sometimes serves HTML with an older signed basename than the asset
    # list used for the download. Both share the same expiry/hmac suffix, so use it
    # to repair those stale references too.
    signatures = {}
    for old, new in mapping.items():
        signature = _signed_asset_suffix(old)
        if not signature:
            continue
        if signature in signatures and signatures[signature] != new:
            signatures[signature] = None
        else:
            signatures.setdefault(signature, new)
    signatures = {key: value for key, value in signatures.items() if value}

    def replace_signed(match):
        token = match.group(1)
        new = signatures.get(_signed_asset_suffix(token))
        return new if new and token != new else token

    rewritten = 0
    for base, _dirs, files in os.walk(root):
        for name in files:
            if not name.lower().endswith('.html'):
                continue
            path = os.path.join(base, name)
            try:
                with open(path, encoding='utf-8') as f:
                    text = f.read()
                updated = text
                for old, new in mapping.items():
                    if old in updated:
                        updated = updated.replace(old, new)
                if signatures:
                    updated = _SIGNED_ASSET_REF.sub(replace_signed, updated)
                if updated != text:
                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(updated)
                    rewritten += 1
            except (OSError, UnicodeError) as exc:
                logging.warning('[assets] could not rewrite %s: %s', path, exc)
    logging.info('[assets] rewrote %d HTML files for %d shortened names', rewritten, len(mapping))


def _completeness_report_path(outdir, slug):
    return os.path.join(outdir, slug, 'completeness-report.json')


def _spec_audit_targets(spec_dir):
    """Map a specialization crawl cache to its downloaded child course dirs."""

    cache = os.path.join(spec_dir, '.cache', 'crawl.json')
    try:
        with open(cache, encoding='UTF-8') as ifs:
            payload = json.load(ifs)
    except (OSError, ValueError):
        return []
    courses = payload.get('courses') if isinstance(payload, dict) else None
    if not isinstance(courses, list):
        return []
    try:
        children = sorted(
            name
            for name in os.listdir(spec_dir)
            if os.path.isdir(os.path.join(spec_dir, name)) and not name.startswith('.')
        )
    except OSError:
        return []

    targets = []
    for index, course in enumerate(courses):
        if not isinstance(course, dict):
            continue
        prefix = '%02d@' % (index + 1)
        match = next((name for name in children if name.startswith(prefix)), None)
        slug = str(course.get('slug') or '')
        if match is None and slug:
            match = next(
                (
                    name
                    for name in children
                    if slug[:20].casefold() in name.casefold()
                ),
                None,
            )
        if match is not None:
            targets.append((os.path.join(spec_dir, match), course))
    return targets


def _audit_course_dirs(course_dir, *, is_spec=False, cookies_file=None, report_path=None):
    """Audit one course, or every course of a specialization."""

    if not is_spec:
        target = report_path or _completeness_report_path(
            os.path.dirname(os.path.normpath(course_dir)),
            os.path.basename(os.path.normpath(course_dir)),
        )
        _, code = _audit_download(
            course_dir, cookies_file=cookies_file, report_path=target
        )
        return code

    from dl_coursera import completeness

    code = 0
    for path, course in _spec_audit_targets(course_dir):
        name = os.path.basename(path)
        target = report_path
        if target:
            target = os.path.join(target, name + '.json')
        else:
            target = _completeness_report_path(course_dir, name)
        inventory = None
        slug = str(course.get('slug') or '')
        if cookies_file and slug:
            try:
                inventory = completeness.fetch_inventory(cookies_file, slug)
            except Exception as exc:
                logging.warning(
                    '[completeness] live inventory failed for %s (%s: %s); '
                    'falling back to the crawl cache',
                    slug,
                    type(exc).__name__,
                    exc,
                )
        if inventory is None:
            inventory = completeness.inventory_from_payload(
                course, fallback_title=name
            )
        cached = completeness.assets_from_payload(course)
        _, sub_code = _audit_download(
            path,
            cookies_file=None,
            inventory=inventory,
            cached=cached,
            report_path=target,
        )
        code = code or sub_code
    return code


def _audit_download(
    course_dir,
    *,
    cookies_file=None,
    report_path=None,
    inventory=None,
    cached=None,
):
    """Audit the finished download and never let a silent gap pass."""

    from dl_coursera import completeness

    if inventory is None and cookies_file:
        try:
            inventory = completeness.fetch_inventory(
                cookies_file, os.path.basename(os.path.normpath(course_dir))
            )
        except Exception as exc:
            logging.warning(
                '[completeness] live inventory failed (%s: %s); '
                'falling back to the crawl cache',
                type(exc).__name__,
                exc,
            )
    report, code = completeness.verify_and_report(
        course_dir,
        inventory=inventory,
        cached=cached,
        report_path=report_path,
    )
    return report, code


def config_logger(logfile: str):
    logger = logging.getLogger()
    for _ in list(logger.handlers):
        logger.removeHandler(_)
    logger.setLevel(logging.NOTSET)

    stderrHandler = logging.StreamHandler()
    fileHandler = logging.FileHandler(filename=logfile, encoding='UTF-8', mode='w')

    logger.addHandler(stderrHandler)
    logger.addHandler(fileHandler)

    formatter = logging.Formatter(
        fmt='%(asctime)s - %(levelname)s - %(message)s',
        style='%',
        datefmt='%Y-%m-%d %H:%M:%S',
    )

    def _config_handler(h: logging.Handler, name: str, level: int):
        h.set_name(name)
        h.setFormatter(formatter)
        h.setLevel(level)

    _config_handler(stderrHandler, 'stderr', logging.ERROR)
    _config_handler(fileHandler, 'file', logging.INFO)


def main():
    parser = argparse.ArgumentParser(
        allow_abbrev=False,
        add_help=True,
        description='A simple, fast, and reliable Coursera crawling & downloading tool',
        epilog=textwrap.dedent("""
            If the command succeeds, you shall see `Done :-)`.
            If errors occur, visit `https://github.com/FLZ101/dl_coursera`
            for the troubleshooting guide.
            """),
    )
    parser.add_argument(
        '--cookies',
        required=False,
        default=None,
        metavar='COOKIES_FILE',
        help='path of the cookies file (not needed with --media-export-only)',
    )
    parser.add_argument(
        '--outdir', default='.', help="the output directory. Default: `.'"
    )
    parser.add_argument(
        '--spec', action='store_true', help='indicate that @slug is of a specialization'
    )
    parser.add_argument(
        '--quiz',
        action='store_true',
        help='include quizzes',
    )
    parser.add_argument(
        '--subtitles',
        metavar='LANGUAGES',
        default=None,
        type=_parse_subtitles,
        help=(
            'comma-separated subtitle language codes without spaces, e.g. `en,zh-CN\'. '
            'Typical codes: en, zh-CN, es, fr, de, pt-BR, ja, ko, ru, it, ar, hi. '
            'Default: download the only available language; otherwise English if available.'
        ),
    )
    parser.add_argument(
        '--download-reading-audio',
        action='store_true',
        help='download narration audio for reading supplements',
    )
    parser.add_argument(
        '--generate-audio-subtitles',
        action='store_true',
        help=(
            'generate external SRT/ASS subtitles by forced alignment '
            '(requires WhisperX; implies --download-reading-audio)'
        ),
    )
    parser.add_argument(
        '--generate-audio-mp4',
        action='store_true',
        help=(
            'package narration audio into a lightweight H.264 MP4 '
            '(requires FFmpeg; implies --download-reading-audio)'
        ),
    )
    parser.add_argument(
        '--alignment-device',
        choices=['auto', 'cpu', 'cuda'],
        default='auto',
        help='forced-alignment device. Default: auto (CUDA when available, otherwise CPU).',
    )
    parser.add_argument(
        '--alignment-language',
        default='en',
        help='forced-alignment language code. Default: en.',
    )
    parser.add_argument(
        '--alignment-model',
        default=None,
        help='optional WhisperX alignment model name. Default: auto for the language.',
    )
    media_cli.add_arguments(parser)
    parser.add_argument(
        '--verify-download',
        action='store_true',
        help=(
            'after downloading, audit every outline item and write '
            'completeness-report.json; exit non-zero when content is missing'
        ),
    )
    parser.add_argument(
        '--verify-only',
        action='store_true',
        help=(
            'audit an existing download without crawling or downloading; '
            'works offline and does not require --cookies'
        ),
    )
    parser.add_argument(
        '--completeness-report',
        metavar='PATH',
        default=None,
        help=(
            'path of the JSON completeness report. '
            'Default: <outdir>/<slug>/completeness-report.json. '
            'With --spec, PATH is a directory receiving one report per course'
        ),
    )
    parser.add_argument(
        '--version', action='version', version='%%(prog)s %s' % dl_coursera.app_version
    )
    parser.add_argument(
        'slug',
        nargs='?',
        help='slug of the specialization/course (optional with --media-export-only)',
    )

    args = vars(parser.parse_args())
    if args['media_export_only']:
        args['export_media_library'] = True
    else:
        if args['verify_only']:
            if args['export_media_library']:
                parser.error(
                    '--verify-only cannot be combined with media library export'
                )
            if not args['slug']:
                parser.error('slug is required with --verify-only')
        else:
            if not args['cookies']:
                parser.error(
                    '--cookies is required unless --media-export-only '
                    'or --verify-only is used'
                )
            if not args['slug']:
                parser.error('slug is required unless --media-export-only is used')
    args['download_reading_audio'] = any(
        args[key]
        for key in (
            'download_reading_audio',
            'generate_audio_subtitles',
            'generate_audio_mp4',
        )
    )

    if args['fetch_certificate']:
        from dl_coursera import certificate

        if not args['cookies']:
            parser.error('--cookies is required with --fetch-certificate')
        if not args['slug']:
            parser.error('slug is required with --fetch-certificate')
        logging.basicConfig(level=logging.INFO)
        outdir = args['outdir']
        slug = args['slug']
        certificate_dir = os.path.join(outdir, slug)
        payload = certificate.fetch_and_cache(
            slug, certificate_dir, cookies_file=args['cookies']
        )
        print(
            'Certificate metadata: %s (%d course(s)) -> %s'
            % (
                payload['title'],
                len(payload['courses']),
                certificate.cache_path(certificate_dir),
            )
        )
        sys.stderr.flush()
        sys.exit(0)

    if args['media_export_only']:
        logging.basicConfig(level=logging.INFO)
        code = media_cli.run(args)
        sys.stderr.flush()
        sys.exit(code)

    if args['verify_only']:
        logging.basicConfig(level=logging.INFO)
        outdir = args['outdir']
        slug = args['slug']
        course_dir = os.path.join(outdir, slug)
        if not os.path.isdir(course_dir):
            parser.error('course directory does not exist: %s' % course_dir)
        code = _audit_course_dirs(
            course_dir,
            is_spec=args['spec'],
            cookies_file=args['cookies'],
            report_path=args['completeness_report'],
        )
        sys.stderr.flush()
        sys.exit(code)

    latest_version = get_latest_app_version()
    current_version = get_current_app_version()
    if latest_version > current_version:
        msg = textwrap.dedent(
            f"A newer version {latest_version} is available.",
        )
        print(msg, file=sys.stderr, flush=True)

    outdir = args['outdir']
    slug = args['slug']
    os.makedirs(_dir_cache(outdir, slug), exist_ok=True)

    config_logger(_file_log(outdir, slug))
    _refresh_cache(outdir, slug, args)

    soc = crawl(
        args['cookies'],
        slug,
        outdir,
        args['spec'],
        args['quiz'],
        args['download_reading_audio'],
    )

    if (
        args['export_media_library']
        and args['spec']
        and args['jellyfin_organization'] == 'certificate'
    ):
        from dl_coursera import certificate

        certificate_dir = os.path.join(outdir, slug)
        if certificate.load_cache(certificate_dir) is None:
            try:
                payload = certificate.fetch_and_cache(
                    slug, certificate_dir, cookies_file=args['cookies']
                )
                logging.info(
                    '[certificate] cached metadata for %s (%d course(s))',
                    payload['title'],
                    len(payload['courses']),
                )
            except Exception as exc:
                logging.warning(
                    '[certificate] cannot fetch certificate metadata: %s: %s',
                    type(exc).__name__,
                    exc,
                )

    dl_tasks, audio_manifest = gather_dl_tasks(
        outdir,
        soc,
        args['subtitles'],
        args['download_reading_audio'],
        return_manifest=True,
    )

    download_failures = download(dl_tasks)
    _rewrite_asset_references(outdir, slug)
    _report_download_failures(download_failures)

    _postprocess_reading_audio(
        audio_manifest,
        generate_subtitle_files=args['generate_audio_subtitles'],
        generate_mp4=args['generate_audio_mp4'],
        alignment_device=args['alignment_device'],
        alignment_language=args['alignment_language'],
        alignment_model=args['alignment_model'],
    )

    if args['export_media_library']:
        export_source = args['media_source'] or os.path.join(outdir, slug)
        code = media_cli.run(args, source_dir=export_source)
        if code:
            logging.warning('[media-export] media library export completed with errors')

    audit_code = 0
    if args['verify_download'] or args['completeness_report']:
        audit_code = _audit_course_dirs(
            os.path.join(outdir, slug),
            is_spec=args['spec'],
            cookies_file=args['cookies'],
            report_path=args['completeness_report'],
        )

    sys.stderr.flush()
    if download_failures:
        print(
            'Finished, but %d download task(s) failed. '
            'Re-run to retry the missing files; see %s.'
            % (len(download_failures), _file_log(outdir, slug)),
            file=sys.stderr,
            flush=True,
        )
        sys.exit(1)
    if audit_code:
        sys.exit(1)
    print('Done :-)')


if __name__ == '__main__':
    main()
