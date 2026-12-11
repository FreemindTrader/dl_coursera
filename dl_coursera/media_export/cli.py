"""Command-line integration for the media-library exporter."""

import json
import logging
import os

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
    return group


def _output_dir(args):
    if args.get('media_output'):
        return args['media_output']
    return os.path.join(args.get('outdir') or '.', 'Coursera-Media')


def run(args, source_dir=None):
    """Run the exporter and print a concise report. Returns a process code."""

    media_args = {
        'profile_name': args.get('media_profile') or 'skybox',
        'season_mode': args.get('media_season_mode') or 'module',
        'embed_subtitles': args.get('media_embed_subtitles'),
        'dry_run': bool(args.get('media_dry_run')),
        'copy_mode': args.get('media_copy_mode') or 'copy',
        'replace': bool(args.get('media_replace')),
    }
    output_dir = _output_dir(args)
    if source_dir is None and args.get('media_source'):
        source_dir = args['media_source']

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

    result = organizer.export_library(sources, output_dir, **media_args)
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
            % (operations['estimated_bytes'] / (1024 * 1024), operations['conflicts'])
        )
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
