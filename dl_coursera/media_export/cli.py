"""Command-line integration for the media-library exporter."""

import json
import logging
import os

from .. import certificate
from . import metadata, organizer, profiles


def add_arguments(parser):
    group = parser.add_argument_group('media library export')
    group.add_argument(
        '--export-media-library',
        action='store_true',
        help='export downloaded courses into a media library after downloading',
    )
    group.add_argument(
        '--media-export-only',
        action='store_true',
        help='export already-downloaded courses without Coursera authentication',
    )
    group.add_argument(
        '--media-source',
        metavar='PATH',
        default=None,
        help='course archive directory to export (default: <outdir>/<slug>)',
    )
    group.add_argument(
        '--media-profile',
        choices=sorted(profiles.PROFILES),
        default='skybox',
        help='media-library target profile. Default: skybox.',
    )
    group.add_argument(
        '--media-output',
        metavar='PATH',
        default=None,
        help='media-library root directory. Default: <outdir>/Coursera-Media',
    )
    group.add_argument(
        '--media-dry-run',
        action='store_true',
        help='print planned export operations without writing any file',
    )
    group.add_argument(
        '--media-copy-mode',
        choices=['copy', 'hardlink'],
        default='copy',
        help='copy or hardlink media where possible. Default: copy.',
    )
    group.add_argument(
        '--media-embed-subtitles',
        action='store_true',
        default=None,
        help='embed subtitles into MKV for the selected profile',
    )
    group.add_argument(
        '--media-season-mode',
        choices=['module', 'course'],
        default='module',
        help='one season per Coursera module (default) or one season per course.',
    )
    group.add_argument(
        '--media-replace',
        action='store_true',
        help='replace existing differing destinations instead of reporting conflicts',
    )
    group.add_argument(
        '--generate-jellyfin-nfo',
        action='store_true',
        help='write Jellyfin NFO metadata for the exported library',
    )
    group.add_argument(
        '--jellyfin-organization',
        choices=['course', 'certificate'],
        default='course',
        help=(
            'course: one show per course, seasons are modules (default). '
            'certificate: one show per Professional Certificate, seasons are courses.'
        ),
    )
    group.add_argument(
        '--jellyfin-metadata-only',
        action='store_true',
        help=(
            'write NFO and artwork only; do not copy, mux or remux media and '
            'do not require Coursera access'
        ),
    )
    group.add_argument(
        '--jellyfin-artwork',
        choices=['auto', 'off'],
        default='auto',
        help=(
            'auto: reuse cached artwork and download known public artwork URLs. '
            'off: use cached artwork only.'
        ),
    )
    group.add_argument(
        '--fetch-certificate',
        action='store_true',
        help=(
            'fetch and cache Professional Certificate metadata, then exit; '
            'requires --cookies and the certificate slug'
        ),
    )
    return group


def _output_dir(args):
    if args.get('media_output'):
        return args['media_output']
    return os.path.join(args.get('outdir') or '.', 'Coursera-Media')


def run(args, source_dir=None):
    """Run the exporter and print a concise report. Returns a process code."""

    profile_name = args.get('media_profile') or 'skybox'
    organization = args.get('jellyfin_organization') or 'course'
    metadata_only = bool(args.get('jellyfin_metadata_only'))
    generate_nfo = bool(args.get('generate_jellyfin_nfo')) or (
        profile_name == 'jellyfin'
    ) or metadata_only
    download_artwork = (args.get('jellyfin_artwork') or 'auto') != 'off'

    media_args = {
        'profile_name': profile_name,
        'season_mode': args.get('media_season_mode') or 'module',
        'embed_subtitles': args.get('media_embed_subtitles'),
        'dry_run': bool(args.get('media_dry_run')),
        'copy_mode': args.get('media_copy_mode') or 'copy',
        'replace': bool(args.get('media_replace')),
    }
    output_dir = _output_dir(args)
    if source_dir is None and args.get('media_source'):
        source_dir = args['media_source']

    if organization == 'certificate':
        source = source_dir or (
            os.path.join(args.get('outdir') or '.', args['slug'])
            if args.get('slug')
            else None
        )
        if not source or not os.path.isdir(source):
            logging.error(
                '[media-export] certificate source directory not found: %s', source
            )
            return 1
        certificate_payload = certificate.load_cache(source)
        if not certificate_payload:
            logging.error(
                '[media-export] no certificate metadata in %s; run '
                '--fetch-certificate first',
                source,
            )
            return 1
        certificate_args = dict(media_args)
        certificate_args.pop('season_mode', None)
        result = organizer.export_certificate_library(
            source,
            output_dir,
            certificate_payload=certificate_payload,
            metadata_only=metadata_only,
            generate_nfo=generate_nfo,
            download_artwork=download_artwork,
            **certificate_args,
        )
        _print_certificate_report(result)
        if result['counts']['failures']:
            return 1
        if not result['plan'].episodes:
            return 1
        return 0

    if source_dir is not None:
        sources = metadata.course_source_dirs(source_dir)
    else:
        sources = organizer.export_only_sources(
            args.get('outdir') or '.',
            args.get('slug'),
            args.get('media_source'),
            output_dir,
        )

    if not sources:
        logging.error(
            '[media-export] no downloaded course found; use --media-source or '
            '--outdir with a downloaded course'
        )
        return 1

    result = organizer.export_library(
        sources,
        output_dir,
        generate_nfo=generate_nfo,
        metadata_only=metadata_only,
        download_artwork=download_artwork,
        **media_args,
    )
    _print_report(result)

    failures = result['counts']['failures']
    if failures:
        return 1
    if any(show['plan'].warnings and not show['plan'].episodes for show in result['shows']):
        return 1
    return 0


def _print_report(result):
    mode = 'DRY RUN' if result['dry_run'] else 'export'
    print(
        'Media library %s: profile=%s output=%s'
        % (mode, result['profile'], result['output'])
    )
    for show in result['shows']:
        summary = show['summary']
        operations = summary['operations']
        episodes = len(summary['episodes'])
        if not episodes:
            print('  %s: no playable media' % summary['show'])
            for warning in summary['warnings']:
                print('    warning: %s' % warning)
            continue
        if result.get('metadata_only'):
            print(
                '  %s: %d episode(s) [metadata only]'
                % (summary['show'], episodes)
            )
        else:
            print(
                '  %s: %d episode(s), %d new, %d reused, %d muxed, '
                '%d external subtitle(s), %d asset(s)'
                % (
                    summary['show'],
                    episodes,
                    operations['new_media'],
                    operations['unchanged'],
                    operations['muxed'],
                    operations['external_subtitles'],
                    operations['assets'],
                )
            )
            print(
                '    estimated new data: %.1f MiB; conflicts: %d'
                % (
                    operations['estimated_bytes'] / (1024 * 1024),
                    operations['conflicts'],
                )
            )
        if show.get('jellyfin'):
            _print_jellyfin(show['jellyfin'])
        if operations['conflicts']:
            for conflict in summary['conflicts']:
                print(
                    '    conflict: S%02dE%02d -> %s'
                    % (
                        conflict['season'],
                        conflict['episode'],
                        conflict['destination'],
                    )
                )
        if result['dry_run']:
            for episode in summary['episodes']:
                print(
                    '    plan S%02dE%02d %s -> %s [%s]'
                    % (
                        episode['season'],
                        episode['episode'],
                        episode['title'],
                        episode['media'],
                        episode['status'],
                    )
                )
    if result['dry_run']:
        print(json.dumps(
            [show['summary'] for show in result['shows']],
            indent=2,
            ensure_ascii=False,
        ))
    else:
        print('Media manifest: %s' % result['manifest'])


def _print_jellyfin(report):
    nfo = report.get('nfo') or {}
    artwork = report.get('artwork') or {}
    print(
        '    jellyfin: %d NFO written, %d unchanged; poster=%s fanart=%s'
        % (
            nfo.get('written', 0),
            nfo.get('unchanged', 0),
            'yes' if artwork.get('poster') else 'missing',
            'yes' if artwork.get('fanart') else 'missing',
        )
    )
    thumbnails = artwork.get('thumbnails') or {}
    if thumbnails:
        print(
            '    thumbnails: %d exported, %d kept, %d failed'
            % (
                thumbnails.get('exported', 0),
                thumbnails.get('kept', 0),
                thumbnails.get('failed', 0),
            )
        )
    missing = artwork.get('missing') or []
    if missing:
        print('    artwork missing: %s' % ', '.join(missing[:6]))


def _print_certificate_report(result):
    mode = 'DRY RUN' if result['dry_run'] else (
        'metadata only' if result['metadata_only'] else 'export'
    )
    plan = result['plan']
    print(
        'Media library %s: profile=%s output=%s'
        % (mode, result['profile'], result['output'])
    )
    print(
        '  %s: %d episode(s), %d season(s)'
        % (plan.show_name, len(plan.episodes), len(plan.summary()['seasons']))
    )
    if result['metadata_only']:
        print(
            '    conflicts: %d; failures: %d'
            % (result['counts']['conflicts'], result['counts']['failures'])
        )
    else:
        print(
            '    new media: %d; conflicts: %d; failures: %d'
            % (
                plan.summary()['operations']['new_media'],
                result['counts']['conflicts'],
                result['counts']['failures'],
            )
        )
    if result.get('jellyfin'):
        _print_jellyfin(result['jellyfin'])
    for warning in plan.warnings:
        print('    warning: %s' % warning)
    if not result['dry_run']:
        print('Media manifest: %s' % result['manifest'])
