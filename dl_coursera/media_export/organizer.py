"""Plan and execute a non-destructive media-library export."""

import logging
import os
import re
import shutil
from dataclasses import dataclass, field

from .. import certificate
from . import (
    artwork,
    assets,
    jellyfin,
    manifest,
    metadata,
    muxer,
    naming,
    profiles,
    subtitles,
    validator,
)

MEDIA_EXTENSIONS = assets.MEDIA_EXTENSIONS
_EXTENSION_PRIORITY = ['.mp4', '.mkv', '.webm', '.m4v', '.mov', '.avi']
_SCAN_IGNORES = assets.IGNORED_DIRECTORIES


@dataclass
class Episode:
    source_media: str
    source_dir: str
    relative_source: str
    title: str
    module_title: str
    lesson_title: str
    module_index: int
    season: int
    episode: int
    subtitles: list
    course_id: str = ''
    course_title: str = ''
    course_slug: str = ''
    course_description: str = ''
    item_id: str = ''
    item_slug: str = ''
    item_type: str = ''
    item_description: str = ''
    module_id: str = ''
    module_description: str = ''


@dataclass
class EpisodePlan:
    episode: Episode
    media_destination: str
    subtitle_destinations: list
    assets_folder: str
    asset_copies: list
    mux: bool
    embed: bool
    key: tuple
    source_fingerprint: str
    status: str
    reuse_media: bool
    existing_entry: dict | None = None


@dataclass
class Plan:
    source_dir: str
    output_dir: str
    show_name: str
    show_dir: str
    profile: str
    embed: bool
    season_mode: str
    episodes: list = field(default_factory=list)
    show_assets: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)

    def operations(self):
        counts = {
            'new_media': 0,
            'reused_media': 0,
            'muxed': 0,
            'external_subtitles': 0,
            'assets': 0,
            'unchanged': 0,
            'conflicts': len(self.conflicts),
            'estimated_bytes': 0,
        }

        def missing(path):
            return not os.path.exists(naming.fs_path(path))

        for copy in self.show_assets:
            if missing(copy.destination):
                counts['assets'] += 1
                counts['estimated_bytes'] += copy.size

        for item in self.episodes:
            if item.status == 'conflict':
                continue
            if item.reuse_media:
                counts['unchanged'] += 1
            else:
                counts['new_media'] += 1
                counts['estimated_bytes'] += _size(item.episode.source_media)
                if item.mux:
                    counts['muxed'] += 1
            for subtitle, destination in item.subtitle_destinations:
                if missing(destination):
                    counts['external_subtitles'] += 1
                    counts['estimated_bytes'] += copy_size(subtitle.path)
            for copy in item.asset_copies:
                if missing(copy.destination):
                    counts['assets'] += 1
                    counts['estimated_bytes'] += copy.size
        return counts

    def summary(self):
        seasons = {}
        for item in self.episodes:
            seasons.setdefault(item.episode.season, 0)
            seasons[item.episode.season] += 1
        return {
            'source': self.source_dir,
            'show': self.show_name,
            'output': self.show_dir,
            'profile': self.profile,
            'embed_subtitles': self.embed,
            'season_mode': self.season_mode,
            'seasons': [
                {'season': season, 'episodes': count}
                for season, count in sorted(seasons.items())
            ],
            'operations': self.operations(),
            'warnings': list(self.warnings),
            'conflicts': list(self.conflicts),
            'episodes': [
                {
                    'season': item.episode.season,
                    'episode': item.episode.episode,
                    'title': item.episode.title,
                    'source': item.episode.relative_source,
                    'media': item.media_destination,
                    'mux': item.mux,
                    'status': item.status,
                    'subtitles': [
                        destination for _subtitle, destination in item.subtitle_destinations
                    ],
                }
                for item in self.episodes
            ],
        }


def copy_size(path):
    try:
        return os.path.getsize(naming.fs_path(path))
    except OSError:
        return 0


def _size(path):
    return copy_size(path)


def _match(items, name):
    index = metadata.index_from_name(name)
    if index is not None and 0 <= index < len(items):
        return items[index]
    normalized = re.sub(r'^\s*\d+\s*@\s*', '', str(name)).casefold()
    if not normalized:
        return None
    for item in items:
        slug = (item.slug or '').casefold()
        if slug and (
            slug[:24] in normalized or normalized in slug
        ):
            return item
    return None


def _media_groups(directory):
    try:
        names = sorted(os.listdir(naming.fs_path(directory)), key=metadata.sort_key)
    except OSError:
        return []
    groups = {}
    for name in names:
        extension = os.path.splitext(name)[1].lower()
        if extension not in MEDIA_EXTENSIONS:
            continue
        if name.endswith('.part'):
            continue
        path = os.path.join(directory, name)
        if not os.path.isfile(naming.fs_path(path)):
            continue
        stem = os.path.splitext(name)[0]
        groups.setdefault(stem, []).append(path)

    selected = []
    for stem, paths in groups.items():
        paths.sort(
            key=lambda path: (
                _EXTENSION_PRIORITY.index(os.path.splitext(path)[1].lower())
                if os.path.splitext(path)[1].lower() in _EXTENSION_PRIORITY
                else len(_EXTENSION_PRIORITY),
                metadata.sort_key(os.path.basename(path)),
            )
        )
        selected.append((stem, paths[0]))
        for extra in paths[1:]:
            logging.warning(
                '[media-export] ignoring duplicate media file %s', extra
            )
    selected.sort(key=lambda item: metadata.sort_key(item[1]))
    return selected


def scan_episodes(source_dir, courses, season_mode='module'):
    """Discover playable lessons in downloader order."""

    course = courses[0] if courses else None
    try:
        module_names = [
            name
            for name in os.listdir(naming.fs_path(source_dir))
            if os.path.isdir(naming.fs_path(os.path.join(source_dir, name)))
            and not name.startswith('.')
            and name.casefold() not in _SCAN_IGNORES
        ]
    except OSError:
        return []

    module_names.sort(key=metadata.sort_key)
    collected = []
    for module_position, module_name in enumerate(module_names):
        module_dir = os.path.join(source_dir, module_name)
        module_index = metadata.index_from_name(module_name)
        if module_index is None:
            module_index = module_position
        module_meta = course.module(module_index) if course else None
        module_title = (
            module_meta.title if module_meta else naming.humanize_slug(module_name)
        )

        module_episodes = []
        for root, directories, _files in os.walk(module_dir):
            directories[:] = sorted(
                [
                    name
                    for name in directories
                    if not name.startswith('.')
                    and name.casefold() not in _SCAN_IGNORES
                ],
                key=metadata.sort_key,
            )
            groups = _media_groups(root)
            if not groups:
                continue

            relative_dir = os.path.relpath(root, module_dir)
            parts = [] if relative_dir == '.' else relative_dir.split(os.sep)
            lesson_meta = None
            item_meta = None
            if parts and module_meta is not None:
                lesson_meta = _match(module_meta.lessons, parts[0])
                if len(parts) > 1:
                    item_meta = _match(lesson_meta.items, parts[1]) if lesson_meta else None

            lesson_title = (
                lesson_meta.title
                if lesson_meta
                else (naming.humanize_slug(parts[0]) if parts else module_title)
            )
            if item_meta is not None:
                base_title = item_meta.title
            elif lesson_meta is not None:
                base_title = lesson_meta.title
            else:
                stem_title = naming.humanize_slug(
                    os.path.splitext(os.path.basename(groups[0][1]))[0]
                )
                base_title = stem_title or lesson_title

            multiple = len(groups) > 1
            for part_index, (_stem, media_path) in enumerate(groups, start=1):
                title = base_title
                if multiple:
                    title = '%s (Part %d)' % (base_title, part_index)
                module_episodes.append(
                    Episode(
                        source_media=media_path,
                        source_dir=root,
                        relative_source=os.path.relpath(
                            media_path, source_dir
                        ).replace(os.sep, '/'),
                        title=title,
                        module_title=module_title,
                        lesson_title=lesson_title,
                        module_index=module_index,
                        season=0,
                        episode=0,
                        subtitles=subtitles.discover(media_path),
                        course_id=(course.course_id if course else ''),
                        course_title=(course.title if course else ''),
                        course_slug=(course.slug if course else ''),
                        item_id=(item_meta.id if item_meta else ''),
                        item_slug=(item_meta.slug if item_meta else ''),
                        item_type=(item_meta.type if item_meta else ''),
                        item_description=(item_meta.description if item_meta else ''),
                        module_id=(module_meta.id if module_meta else ''),
                        module_description=(
                            module_meta.description if module_meta else ''
                        ),
                    )
                )
        module_episodes.sort(
            key=lambda item: (
                metadata.sort_key(os.path.dirname(item.relative_source)),
                metadata.sort_key(os.path.basename(item.source_media)),
            )
        )
        collected.append((module_meta, module_episodes))

    episodes = []
    if season_mode == 'course':
        episode_number = 0
        for _module, module_episodes in collected:
            for episode in module_episodes:
                episode_number += 1
                episode.season = 1
                episode.episode = episode_number
                episodes.append(episode)
    else:
        season_number = 0
        for _module, module_episodes in collected:
            if not module_episodes:
                continue
            season_number += 1
            for episode_number, episode in enumerate(module_episodes, start=1):
                episode.season = season_number
                episode.episode = episode_number
                episodes.append(episode)
    return episodes


def _ensure_output_separate(source_dir, output_dir):
    source = os.path.abspath(source_dir)
    output = os.path.abspath(output_dir)
    try:
        common = os.path.commonpath([source, output])
    except ValueError:
        return
    if common == source:
        raise ValueError(
            'media output must not be inside the course archive: %s' % output
        )


def _allocate_episode_title(season, episode, title, extension, season_dir, used):
    candidate = title
    index = 2
    while True:
        leaf = naming.episode_title(
            season, episode, candidate, extension, season_dir
        )
        if leaf.casefold() not in used:
            used.add(leaf.casefold())
            return candidate, leaf
        candidate = '%s (%d)' % (title, index)
        index += 1


def build_plan(
    source_dir,
    output_dir,
    *,
    show_name,
    profile_name='skybox',
    embed_subtitles=None,
    season_mode='module',
    replace=False,
    existing=None,
    fixed_season=None,
    include_show_assets=True,
    courses=None,
):
    profile = profiles.get(profile_name)
    embed = profile.resolved_embed(embed_subtitles)
    source_dir = os.path.abspath(source_dir)
    if courses is None:
        courses = metadata.load_courses(source_dir)
    episodes = scan_episodes(source_dir, courses, season_mode=season_mode)
    if fixed_season is not None:
        for episode in episodes:
            episode.season = int(fixed_season)
    show = naming.sanitize_component(show_name, fallback='Coursera Course')
    show_dir = os.path.join(output_dir, show)
    plan = Plan(
        source_dir=os.path.abspath(source_dir),
        output_dir=os.path.abspath(output_dir),
        show_name=show,
        show_dir=show_dir,
        profile=profile.name,
        embed=embed,
        season_mode=season_mode,
    )
    if not episodes:
        plan.warnings.append('no playable media found under %s' % source_dir)
        return plan

    _ensure_output_separate(source_dir, output_dir)
    existing = existing or {}
    allocator = assets.Allocator()
    show_asset_destinations = set()

    if include_show_assets:
        for copy in assets.plan_resource_tree(source_dir, show_dir, allocator):
            plan.show_assets.append(copy)
            show_asset_destinations.add(
                os.path.normcase(os.path.abspath(copy.destination))
            )

        module_asset_dirs = {}
        for episode in episodes:
            module_asset_dirs.setdefault((episode.season, episode.module_index), episode)
        for (season, _module_index), episode in module_asset_dirs.items():
            module_dir = os.path.join(
                source_dir, os.path.dirname(episode.relative_source).split('/')[0]
            )
            destination = os.path.join(show_dir, 'Assets', 'Season %02d' % season)
            for copy in assets.plan_loose_assets(module_dir, destination, allocator):
                plan.show_assets.append(copy)
                show_asset_destinations.add(
                    os.path.normcase(os.path.abspath(copy.destination))
                )

        for copy in assets.plan_loose_assets(
            source_dir, os.path.join(show_dir, 'Assets', 'Course'), allocator
        ):
            plan.show_assets.append(copy)
            show_asset_destinations.add(
                os.path.normcase(os.path.abspath(copy.destination))
            )

    used_by_season = {}
    for episode in episodes:
        season_dir = os.path.join(show_dir, 'Season %02d' % episode.season)
        used = used_by_season.setdefault(season_dir, set())
        source_extension = os.path.splitext(episode.source_media)[1].lower()
        use_mkv = embed and bool(episode.subtitles)
        container_extension = '.mkv' if use_mkv else source_extension
        final_title, media_leaf = _allocate_episode_title(
            episode.season,
            episode.episode,
            episode.title,
            container_extension,
            season_dir,
            used,
        )
        media_destination = os.path.join(season_dir, media_leaf)

        subtitle_destinations = []
        if profile.keep_external_subtitles or not embed:
            for subtitle in episode.subtitles:
                leaf = subtitles.external_leaf(
                    episode.season, episode.episode, final_title, subtitle, season_dir
                )
                if leaf.casefold() in used:
                    base, extension = os.path.splitext(leaf)
                    leaf = naming.unique_leaf(season_dir, leaf, used)
                else:
                    used.add(leaf.casefold())
                subtitle_destinations.append(
                    (subtitle, os.path.join(season_dir, leaf))
                )

        assets_folder = os.path.join(
            show_dir, 'Assets', os.path.splitext(media_leaf)[0]
        )
        asset_copies = [
            copy
            for copy in assets.plan_assets(
                episode.source_dir,
                assets_folder,
                source_dir,
                allocator,
                shared_resources=os.path.join(show_dir, 'Assets', '_resources'),
            )
            if os.path.normcase(os.path.abspath(copy.destination))
            not in show_asset_destinations
        ]

        fingerprint = manifest.fingerprint(episode.source_media)
        key = (courses[0].slug if courses else os.path.basename(source_dir), episode.season, episode.episode)
        old = existing.get(key)
        relative_media = manifest.relative(media_destination, output_dir)
        if os.path.exists(naming.fs_path(media_destination)):
            if (
                old
                and old.get('status') not in {'conflict', 'failed'}
                and old.get('source_fingerprint') == fingerprint
                and old.get('profile') == profile.name
                and (old.get('media') or {}).get('path') == relative_media
            ):
                status = 'unchanged'
                reuse = True
            elif replace:
                status = 'replaced'
                reuse = False
            else:
                status = 'conflict'
                reuse = False
                plan.conflicts.append(
                    {
                        'season': episode.season,
                        'episode': episode.episode,
                        'destination': relative_media,
                        'reason': 'destination exists and does not match the source manifest',
                    }
                )
        else:
            status = 'new'
            reuse = False

        plan.episodes.append(
            EpisodePlan(
                episode=episode,
                media_destination=media_destination,
                subtitle_destinations=subtitle_destinations,
                assets_folder=assets_folder,
                asset_copies=asset_copies,
                mux=use_mkv,
                embed=embed,
                key=key,
                source_fingerprint=fingerprint,
                status=status,
                reuse_media=reuse,
                existing_entry=old,
            )
        )

    return plan


def _certificate_course_dirs(spec_dir, spec_courses, plan):
    """Map each certificate course to its downloaded directory and order."""

    try:
        children = [
            name
            for name in os.listdir(naming.fs_path(spec_dir))
            if os.path.isdir(naming.fs_path(os.path.join(spec_dir, name)))
            and not name.startswith('.')
            and name.casefold() not in _SCAN_IGNORES
        ]
    except OSError:
        children = []

    pairs = []
    for index, course in enumerate(spec_courses):
        match = None
        for name in children:
            if metadata.index_from_name(name) == index:
                match = os.path.join(spec_dir, name)
                break
        if match is None and course.slug:
            for name in children:
                if course.slug[:20].casefold() in name.casefold():
                    match = os.path.join(spec_dir, name)
                    break
        if match is None:
            plan.warnings.append(
                'course directory not found for %s'
                % (course.slug or course.title or 'course %d' % (index + 1))
            )
            continue
        pairs.append((index + 1, match, course))
    return pairs


def build_certificate_plan(
    spec_dir,
    output_dir,
    *,
    show_name,
    certificate_payload,
    profile_name='jellyfin',
    embed_subtitles=None,
    replace=False,
    existing=None,
):
    """Plan one Professional Certificate show: course = season."""

    profile = profiles.get(profile_name)
    embed = profile.resolved_embed(embed_subtitles)
    spec_dir = os.path.abspath(spec_dir)
    output_dir = os.path.abspath(output_dir)
    show = naming.sanitize_component(show_name, fallback='Coursera Certificate')
    show_dir = os.path.join(output_dir, show)
    plan = Plan(
        source_dir=spec_dir,
        output_dir=output_dir,
        show_name=show,
        show_dir=show_dir,
        profile=profile.name,
        embed=embed,
        season_mode='course',
    )
    course_dirs = metadata.course_source_dirs(spec_dir)
    if not course_dirs:
        plan.warnings.append('no course directory found under %s' % spec_dir)
        return plan
    _ensure_output_separate(spec_dir, output_dir)
    existing = existing or {}
    spec_courses = metadata.load_courses(spec_dir)
    course_pairs = _certificate_course_dirs(spec_dir, spec_courses, plan)
    if not course_pairs:
        plan.warnings.append('no certificate course directory found under %s' % spec_dir)
        return plan

    allocator = assets.Allocator()
    planned_assets = set()
    for copy in assets.plan_resource_tree(spec_dir, show_dir, allocator):
        key = os.path.normcase(os.path.abspath(copy.destination))
        if key not in planned_assets:
            planned_assets.add(key)
            plan.show_assets.append(copy)

    for season, course_dir, course_meta in course_pairs:
        sub = build_plan(
            course_dir,
            output_dir,
            show_name=show,
            profile_name=profile.name,
            embed_subtitles=embed,
            season_mode='course',
            replace=replace,
            existing=existing,
            fixed_season=season,
            include_show_assets=False,
            courses=[course_meta] if course_meta else None,
        )
        for item in sub.episodes:
            episode = item.episode
            if course_meta is not None:
                episode.course_id = course_meta.course_id
                episode.course_title = course_meta.title
                episode.course_slug = course_meta.slug
                episode.course_description = course_meta.description
            plan.episodes.append(item)
        plan.conflicts.extend(sub.conflicts)
        plan.warnings.extend(sub.warnings)

        season_assets = os.path.join(show_dir, 'Assets', 'Season %02d' % season)
        try:
            module_names = [
                name
                for name in sorted(os.listdir(naming.fs_path(course_dir)))
                if os.path.isdir(naming.fs_path(os.path.join(course_dir, name)))
                and not name.startswith('.')
                and name.casefold() not in _SCAN_IGNORES
            ]
        except OSError:
            module_names = []
        for module_name in module_names:
            for copy in assets.plan_loose_assets(
                os.path.join(course_dir, module_name), season_assets, allocator
            ):
                key = os.path.normcase(os.path.abspath(copy.destination))
                if key not in planned_assets:
                    planned_assets.add(key)
                    plan.show_assets.append(copy)

    if not plan.episodes:
        plan.warnings.append('no playable media found under %s' % spec_dir)
    return plan


def _probe_minutes(path, ffprobe='ffprobe'):
    if not os.path.isfile(naming.fs_path(path)):
        return None
    try:
        duration = validator.probe(path, ffprobe=ffprobe)['duration']
    except Exception:
        return None
    if not duration:
        return None
    return max(1, int(round(float(duration) / 60.0)))


def _show_info(plan, courses, certificate_payload):
    if certificate_payload:
        tags = ['Coursera', 'Professional Certificate']
        if certificate_payload.get('partner'):
            tags.append(certificate_payload['partner'])
        return jellyfin.ShowInfo(
            title=certificate_payload.get('title') or plan.show_name,
            description=certificate_payload.get('description', ''),
            tagline=certificate_payload.get('tagline', ''),
            studio=certificate_payload.get('partner', ''),
            genres=['Education'],
            tags=tags,
            premiered=certificate_payload.get('premiered', ''),
            unique_id=certificate_payload.get('id', ''),
            website=certificate_payload.get('url', ''),
        )

    course = courses[0] if courses else None
    tags = ['Coursera']
    if course and course.partner:
        tags.append(course.partner)
    return jellyfin.ShowInfo(
        title=(course.title if course and course.title else plan.show_name),
        description=course.description if course else '',
        studio=course.partner if course else '',
        genres=['Education'],
        tags=tags,
        unique_id=course.course_id if course else '',
        website=certificate.course_url(course.slug) if course and course.slug else '',
    )


def _season_infos(plan, certificate_payload, show_title=None):
    grouped = {}
    for item in plan.episodes:
        grouped.setdefault(item.episode.season, []).append(item.episode)
    by_slug = {}
    if certificate_payload:
        by_slug = {
            course.get('slug'): course
            for course in certificate_payload.get('courses') or []
        }
    seasons = []
    for number in sorted(grouped):
        first = grouped[number][0]
        if certificate_payload:
            course = by_slug.get(first.course_slug) or {}
            seasons.append(
                jellyfin.SeasonInfo(
                    number=number,
                    title=course.get('title') or first.course_title or (
                        'Season %02d' % number
                    ),
                    description=course.get('description', ''),
                    show_title=show_title or plan.show_name,
                    unique_id=course.get('id', ''),
                )
            )
        else:
            seasons.append(
                jellyfin.SeasonInfo(
                    number=number,
                    title=first.module_title or ('Season %02d' % number),
                    description=first.module_description,
                    show_title=show_title or plan.show_name,
                    unique_id=first.module_id,
                )
            )
    return seasons


def _episode_infos(plan, *, show_title=None, ffprobe='ffprobe'):
    episodes = []
    for item in plan.episodes:
        episode = item.episode
        probe_path = item.media_destination
        if not os.path.isfile(naming.fs_path(probe_path)):
            probe_path = episode.source_media
        runtime = _probe_minutes(probe_path, ffprobe=ffprobe)
        website = certificate.lesson_url(
            episode.course_slug, episode.item_type, episode.item_slug
        )
        info = jellyfin.EpisodeInfo(
            season=episode.season,
            number=episode.episode,
            title=episode.title,
            show_title=show_title or plan.show_name,
            description=episode.item_description,
            module_title=episode.module_title,
            course_title=episode.course_title,
            unique_id=episode.item_id,
            runtime_minutes=runtime,
            website=website,
        )
        episodes.append((info, item.media_destination))
    return episodes


def _artwork_cache_dir(source_dir):
    return os.path.join(source_dir, '.cache', 'artwork')


def _cached_artwork(cache_dir, key):
    for extension in ('.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif'):
        path = os.path.join(cache_dir, key + extension)
        if os.path.isfile(naming.fs_path(path)):
            return path
    return None


def _fetch_artwork(url, cache_dir, key, *, download):
    cached = _cached_artwork(cache_dir, key)
    if cached or not download or not url:
        return cached
    return artwork.cache_remote_image(url, cache_dir, key)


def _jellyfin_artwork_sources(plan, certificate_payload, *, download_artwork):
    cache_dir = _artwork_cache_dir(plan.source_dir)
    sources = {
        'poster': None,
        'fanart': None,
        'seasons': {},
        'fallback': None,
    }

    def course_images(slug, poster_url, branding_url):
        """Return ``(poster, branding)`` paths, downloading only what is needed."""

        key = slug or 'course'
        poster = _fetch_artwork(
            poster_url,
            cache_dir,
            'course-%s-poster' % key,
            download=download_artwork,
        )
        if poster and artwork.suitable_poster(poster):
            return poster, None
        branding = _fetch_artwork(
            branding_url,
            cache_dir,
            'course-%s-branding' % key,
            download=download_artwork,
        )
        return poster, branding

    if certificate_payload:
        logo = _fetch_artwork(
            certificate_payload.get('logo_url'),
            cache_dir,
            'certificate',
            download=download_artwork,
        )
        sources['poster'] = artwork.first_suitable(
            [logo], artwork.suitable_poster
        )
        backdrops = []
        for course in certificate_payload.get('courses') or []:
            poster, branding = course_images(
                course.get('slug'),
                course.get('poster_url'),
                course.get('logo_url'),
            )
            season_image = artwork.first_suitable(
                [poster, branding], artwork.suitable_season_poster
            )
            if season_image:
                sources['seasons'][int(course.get('order') or 0)] = season_image
            backdrops.extend(path for path in (poster, branding) if path)
        sources['fanart'] = artwork.first_suitable(
            backdrops, artwork.suitable_backdrop
        )
        sources['fallback'] = sources['poster'] or sources['fanart']
        return sources

    courses = metadata.load_courses(plan.source_dir)
    course = courses[0] if courses else None
    if course is not None:
        poster, branding = course_images(
            course.slug,
            course.poster_url,
            course.logo_url,
        )
        candidates = [poster, branding]
        sources['poster'] = artwork.first_suitable(
            candidates, artwork.suitable_poster
        )
        sources['fanart'] = artwork.first_suitable(
            candidates, artwork.suitable_backdrop
        )
    sources['fallback'] = sources['poster'] or sources['fanart']
    return sources


def _apply_jellyfin_artwork(
    plan,
    sources,
    *,
    dry_run=False,
    replace=False,
    ffmpeg='ffmpeg',
    ffprobe='ffprobe',
):
    report = {
        'poster': None,
        'fanart': None,
        'seasons': [],
        'thumbnails': {'exported': 0, 'kept': 0, 'failed': 0, 'skipped': 0},
        'missing': [],
    }
    if not sources.get('poster'):
        report['missing'].append('poster')
    if not sources.get('fanart'):
        report['missing'].append('fanart')
    if dry_run:
        report['poster'] = sources.get('poster')
        report['fanart'] = sources.get('fanart')
        return report

    for kind in ('poster', 'fanart'):
        source = sources.get(kind)
        if not source:
            continue
        extension = artwork.extension_for_path(source) or '.jpg'
        destination = os.path.join(plan.show_dir, kind + extension)
        status = artwork.copy_image(source, destination)
        report[kind] = {'path': destination, 'status': status}
        if status == 'conflict':
            plan.warnings.append(
                '%s artwork exists with different bytes: %s' % (kind, destination)
            )

    planned_seasons = {item.episode.season for item in plan.episodes}
    for season in sorted(planned_seasons):
        source = sources.get('seasons', {}).get(season)
        if not source:
            report['missing'].append('Season %02d poster' % season)
            continue
        extension = artwork.extension_for_path(source) or '.jpg'
        destination = os.path.join(
            plan.show_dir, 'Season %02d' % season, 'poster' + extension
        )
        status = artwork.copy_image(source, destination)
        report['seasons'].append(
            {'season': season, 'path': destination, 'status': status}
        )

    fallback_extension = '.jpg'
    if sources.get('fallback'):
        fallback_extension = artwork.extension_for_path(sources['fallback']) or '.jpg'
    for item in plan.episodes:
        episode = item.episode
        destination = (
            os.path.splitext(item.media_destination)[0] + '-thumb' + fallback_extension
        )
        if episode.item_type.casefold() == 'supplement' and sources.get('fallback'):
            if os.path.exists(naming.fs_path(destination)):
                report['thumbnails']['kept'] += 1
                continue
            status = artwork.copy_image(sources['fallback'], destination)
            report['thumbnails']['exported' if status == 'exported' else 'kept'] += 1
            continue
        if not os.path.isfile(naming.fs_path(item.media_destination)):
            if not os.path.isfile(naming.fs_path(episode.source_media)):
                report['thumbnails']['skipped'] += 1
                continue
            status = artwork.extract_thumbnail(
                episode.source_media,
                os.path.splitext(item.media_destination)[0] + '-thumb.jpg',
                ffmpeg=ffmpeg,
                ffprobe=ffprobe,
            )
        else:
            status = artwork.extract_thumbnail(
                item.media_destination,
                os.path.splitext(item.media_destination)[0] + '-thumb.jpg',
                ffmpeg=ffmpeg,
                ffprobe=ffprobe,
            )
        if status == 'failed':
            report['thumbnails']['failed'] += 1
        else:
            report['thumbnails'][status] += 1
    return report


def _write_jellyfin_metadata(
    plan,
    certificate_payload,
    *,
    dry_run=False,
    download_artwork=True,
    replace=False,
    ffmpeg='ffmpeg',
    ffprobe='ffprobe',
):
    courses = metadata.load_courses(plan.source_dir)
    show = _show_info(plan, courses, certificate_payload)
    seasons = _season_infos(plan, certificate_payload, show_title=show.title)
    episodes = _episode_infos(plan, show_title=show.title, ffprobe=ffprobe)
    nfo = jellyfin.generate_jellyfin_metadata(
        plan.show_dir, show, seasons, episodes, dry_run=dry_run
    )
    sources = _jellyfin_artwork_sources(
        plan, certificate_payload, download_artwork=download_artwork
    )
    images = _apply_jellyfin_artwork(
        plan,
        sources,
        dry_run=dry_run,
        replace=replace,
        ffmpeg=ffmpeg,
        ffprobe=ffprobe,
    )
    return {'nfo': nfo, 'artwork': images, 'show': show, 'seasons': seasons}


def export_certificate_library(
    source_dir,
    output_dir,
    *,
    certificate_payload,
    profile_name='jellyfin',
    embed_subtitles=None,
    dry_run=False,
    copy_mode='copy',
    replace=False,
    metadata_only=False,
    generate_nfo=True,
    download_artwork=True,
    ffmpeg='ffmpeg',
    ffprobe='ffprobe',
):
    """Export a Professional Certificate as one show with courses as seasons."""

    if not certificate_payload or not certificate_payload.get('title'):
        raise ValueError(
            'certificate metadata is required for certificate organization; '
            'run --fetch-certificate first'
        )

    output_dir = os.path.abspath(output_dir)
    profile = profiles.get(profile_name)
    payload = manifest.load(output_dir)
    existing = manifest.index_entries(payload)
    plan = build_certificate_plan(
        source_dir,
        output_dir,
        show_name=certificate_payload['title'],
        certificate_payload=certificate_payload,
        profile_name=profile.name,
        embed_subtitles=embed_subtitles,
        replace=replace,
        existing=existing,
    )

    result = {'plan': plan, 'entries': []}
    if not dry_run and not metadata_only and plan.episodes:
        result = execute_plan(plan, replace=replace, copy_mode=copy_mode)
        plan.warnings.extend(
            entry['error'] for entry in result['entries'] if entry.get('error')
        )
        grouped = {}
        for entry in result['entries']:
            grouped.setdefault(str(entry.get('course_slug') or ''), []).append(entry)
        for course_slug, entries in grouped.items():
            payload = manifest.replace_entries(payload, course_slug, entries)
        payload['profile'] = profile.name
        manifest.save(output_dir, payload)

    jellyfin_report = None
    if generate_nfo and plan.episodes:
        jellyfin_report = _write_jellyfin_metadata(
            plan,
            certificate_payload,
            dry_run=dry_run,
            download_artwork=download_artwork,
            replace=replace,
            ffmpeg=ffmpeg,
            ffprobe=ffprobe,
        )

    return {
        'source': os.path.abspath(source_dir),
        'output': output_dir,
        'profile': profile.name,
        'dry_run': dry_run,
        'metadata_only': metadata_only,
        'plan': plan,
        'entries': result['entries'],
        'jellyfin': jellyfin_report,
        'manifest': manifest.manifest_path(output_dir),
        'counts': {
            'shows': 1,
            'episodes': len(plan.episodes),
            'conflicts': len(plan.conflicts),
            'failures': sum(
                1 for entry in result['entries'] if entry.get('status') == 'failed'
            ),
        },
    }



def _atomic(source, destination, *, hardlink=False):
    """Copy or hardlink via a temporary name, then atomically replace."""

    parent = os.path.dirname(destination)
    os.makedirs(naming.fs_path(parent), exist_ok=True)
    temporary = destination + '.part'
    try:
        os.remove(naming.fs_path(temporary))
    except OSError:
        pass

    mode = 'copy'
    if hardlink:
        try:
            os.link(naming.fs_path(source), naming.fs_path(temporary))
            mode = 'hardlink'
        except OSError as exc:
            logging.warning(
                '[media-export] hardlink failed for %s; copying instead: %s',
                destination,
                exc,
            )
    if mode == 'copy':
        shutil.copy2(naming.fs_path(source), naming.fs_path(temporary))
    os.replace(naming.fs_path(temporary), naming.fs_path(destination))
    return mode


def _copy_html(copy, destination):
    os.makedirs(naming.fs_path(os.path.dirname(destination)), exist_ok=True)
    temporary = destination + '.part'
    assets.write_rewritten(copy.source, temporary, copy.rewrite_map)
    os.replace(naming.fs_path(temporary), naming.fs_path(destination))


def _probe_duration(path):
    try:
        return validator.probe(path)['duration']
    except (OSError, ValueError, Exception):
        return None


def _copy_asset(copy, destination, *, replace, hardlink):
    rel = os.path.basename(destination)
    if os.path.exists(naming.fs_path(destination)):
        if not replace:
            return {'path': destination, 'status': 'kept', 'size': copy.size}
    if copy.rewrite_html:
        _copy_html(copy, destination)
    else:
        _atomic(copy.source, destination, hardlink=hardlink and not copy.rewrite_html)
    return {
        'path': destination,
        'status': 'replaced' if replace else 'exported',
        'size': copy.size,
        'fingerprint': manifest.fingerprint(copy.source),
        'html_rewritten': copy.rewrite_html,
    }


def execute_plan(plan, *, replace=False, copy_mode='copy', ffprobe='ffprobe'):
    """Execute a plan, preserving valid outputs and recording failures."""

    hardlink = copy_mode == 'hardlink'
    asset_results = []
    for copy in plan.show_assets:
        try:
            result = _copy_asset(
                copy, copy.destination, replace=replace, hardlink=hardlink
            )
            asset_results.append(result)
        except OSError as exc:
            logging.error('[media-export] asset copy failed: %s: %s', copy.source, exc)
            plan.warnings.append('asset copy failed: %s' % copy.source)

    entries = []
    course_id = _course_id(plan)
    for item in plan.episodes:
        episode = item.episode
        key = item.key
        relative_media = manifest.relative(item.media_destination, plan.output_dir)
        if item.status == 'conflict':
            entry = dict(item.existing_entry or {})
            entry.update(
                {
                    'course_id': episode.course_id or course_id,
                    'course_title': episode.course_title or plan.show_name,
                    'course_slug': key[0],
                    'module_title': episode.module_title,
                    'lesson_title': episode.lesson_title,
                    'season': episode.season,
                    'episode': episode.episode,
                    'title': episode.title,
                    'source': episode.relative_source,
                    'profile': plan.profile,
                    'status': 'conflict',
                    'error': 'destination exists and differs from the source',
                    'media': dict(entry.get('media') or {'path': relative_media}),
                }
            )
            entry['media'].setdefault('path', relative_media)
            entry.setdefault('source_fingerprint', None)
            entry.setdefault('subtitles', [])
            entry.setdefault('assets', [])
            entries.append(entry)
            continue

        errors = []
        pending_writes = False
        media_action = 'unchanged' if item.reuse_media else 'exported'
        validation = None
        if not item.reuse_media:
            pending_writes = True
            try:
                if item.mux:
                    embedded = validator.embedded_languages(
                        episode.source_media, ffprobe=ffprobe
                    )
                    expected = {
                        subtitle.mux_language
                        for subtitle in episode.subtitles
                        if subtitle.mux_language != 'und'
                    }
                    if (
                        os.path.splitext(episode.source_media)[1].lower() == '.mkv'
                        and expected
                        and expected.issubset(embedded)
                    ):
                        _atomic(episode.source_media, item.media_destination, hardlink=hardlink)
                        media_action = 'kept'
                    else:
                        result = muxer.mux(
                            episode.source_media,
                            episode.subtitles,
                            item.media_destination,
                        )
                        media_action = 'muxed:%s' % result['tool']
                else:
                    media_action = _atomic(
                        episode.source_media, item.media_destination, hardlink=hardlink
                    )
            except Exception as exc:
                errors.append('media: %s' % exc)
                logging.error(
                    '[media-export] media export failed for %s: %s',
                    episode.source_media,
                    exc,
                )

        if not errors:
            for subtitle, destination in item.subtitle_destinations:
                try:
                    if os.path.exists(naming.fs_path(destination)) and not replace:
                        continue
                    pending_writes = True
                    _atomic(subtitle.path, destination)
                except OSError as exc:
                    errors.append('subtitle: %s' % exc)
                    logging.error(
                        '[media-export] subtitle copy failed for %s: %s',
                        subtitle.path,
                        exc,
                    )

            for copy in item.asset_copies:
                try:
                    if (
                        os.path.exists(naming.fs_path(copy.destination))
                        and not replace
                    ):
                        continue
                    pending_writes = True
                    _copy_asset(
                        copy, copy.destination, replace=replace, hardlink=hardlink
                    )
                except OSError as exc:
                    errors.append('asset: %s' % exc)
                    logging.error(
                        '[media-export] asset copy failed for %s: %s',
                        copy.source,
                        exc,
                    )

            if item.reuse_media and item.existing_entry:
                validation = item.existing_entry.get('validation')
            else:
                try:
                    media_info = validator.probe(
                        item.media_destination, ffprobe=ffprobe
                    )
                    source_duration = _probe_duration(episode.source_media)
                    duration_ok = validator.compare_duration(
                        source_duration, media_info['duration']
                    )
                    check = validator.validate_media(
                        item.media_destination,
                        embed_subtitles=item.embed,
                        subtitles=episode.subtitles if item.embed else (),
                        ffprobe=ffprobe,
                    )
                    validation = {
                        'ok': bool(check['ok'] and (duration_ok is not False)),
                        'errors': list(check['errors']),
                        'source_duration': source_duration,
                        'duration': media_info['duration'],
                    }
                    if duration_ok is False:
                        validation['errors'].append('duration mismatch')
                        validation['ok'] = False
                    if not validation['ok']:
                        errors.append('validation: ' + '; '.join(validation['errors']))
                except Exception as exc:
                    errors.append('validation: %s' % exc)
                    logging.error(
                        '[media-export] validation failed for %s: %s',
                        item.media_destination,
                        exc,
                    )

        status = item.status
        if errors:
            status = 'failed'
        elif item.reuse_media and not pending_writes:
            status = 'unchanged'
        elif item.status in {'new', 'replaced'} or pending_writes:
            status = 'exported'

        entries.append(
            {
                'course_id': episode.course_id or course_id,
                'course_title': episode.course_title or plan.show_name,
                'course_slug': key[0],
                'module_title': episode.module_title,
                'lesson_title': episode.lesson_title,
                'season': episode.season,
                'episode': episode.episode,
                'title': episode.title,
                'source': episode.relative_source,
                'source_fingerprint': item.source_fingerprint,
                'profile': plan.profile,
                'status': status,
                'error': '; '.join(errors) if errors else None,
                'media': {
                    'path': relative_media,
                    'action': media_action,
                    'duration': (validation or {}).get('duration'),
                    'source_duration': (validation or {}).get('source_duration'),
                },
                'subtitles': [
                    {
                        'path': manifest.relative(destination, plan.output_dir),
                        'format': subtitle.format,
                        'language': subtitle.language,
                        'embedded': item.embed,
                    }
                    for subtitle, destination in item.subtitle_destinations
                ],
                'assets': [
                    {
                        'path': manifest.relative(copy.destination, plan.output_dir),
                        'fingerprint': manifest.fingerprint(copy.source),
                    }
                    for copy in item.asset_copies
                    if os.path.exists(naming.fs_path(copy.destination))
                ],
                'validation': validation,
            }
        )
    return {'plan': plan, 'entries': entries, 'assets': asset_results}


def _course_id(plan):
    courses = metadata.load_courses(plan.source_dir)
    return courses[0].course_id if courses else ''


def export_library(
    source_dirs,
    output_dir,
    *,
    profile_name='skybox',
    season_mode='module',
    embed_subtitles=None,
    dry_run=False,
    copy_mode='copy',
    replace=False,
    generate_nfo=False,
    metadata_only=False,
    download_artwork=True,
    ffmpeg='ffmpeg',
    ffprobe='ffprobe',
):
    """Export one or more downloaded courses into a media library."""

    output_dir = os.path.abspath(output_dir)
    profile = profiles.get(profile_name)
    payload = manifest.load(output_dir)
    existing = manifest.index_entries(payload)

    unique_shows = _unique_show_names(source_dirs)
    shows = []
    all_entries = []
    for source_dir, show_name in unique_shows:
        plan = build_plan(
            source_dir,
            output_dir,
            show_name=show_name,
            profile_name=profile.name,
            embed_subtitles=embed_subtitles,
            season_mode=season_mode,
            replace=replace,
            existing=existing,
        )
        summary = plan.summary()
        result = {'plan': plan, 'entries': []}
        jellyfin_report = None
        if not dry_run and not metadata_only and plan.episodes:
            result = execute_plan(
                plan,
                replace=replace,
                copy_mode=copy_mode,
            )
            plan.warnings.extend(
                entry['error']
                for entry in result['entries']
                if entry.get('error')
            )
            if plan.episodes:
                payload = manifest.replace_entries(
                    payload,
                    plan.episodes[0].key[0],
                    result['entries'],
                )
                all_entries.extend(result['entries'])
        elif dry_run:
            plan.warnings.append('dry run: no files were written')
        if generate_nfo and plan.episodes:
            jellyfin_report = _write_jellyfin_metadata(
                plan,
                None,
                dry_run=dry_run,
                download_artwork=download_artwork,
                replace=replace,
                ffmpeg=ffmpeg,
                ffprobe=ffprobe,
            )
        shows.append(
            {
                'summary': summary,
                'plan': plan,
                'entries': result.get('entries') or [],
                'jellyfin': jellyfin_report,
            }
        )

    payload['profile'] = profile.name if shows else payload.get('profile')
    if not dry_run and not metadata_only and shows:
        manifest.save(output_dir, payload)

    return {
        'output': output_dir,
        'profile': profile.name,
        'dry_run': dry_run,
        'metadata_only': metadata_only,
        'shows': shows,
        'manifest': manifest.manifest_path(output_dir),
        'entries': all_entries,
        'counts': {
            'shows': len(shows),
            'episodes': sum(len(show['summary']['episodes']) for show in shows if show['plan'].episodes),
            'conflicts': sum(
                show['summary']['operations']['conflicts'] for show in shows
            ),
            'failures': sum(
                1
                for show in shows
                for entry in show['entries']
                if entry.get('status') == 'failed'
            ),
        },
    }


def _unique_show_names(source_dirs):
    names = []
    used = set()
    for source_dir in source_dirs:
        courses = metadata.load_courses(source_dir)
        name = metadata.show_name(source_dir, courses)
        clean = naming.sanitize_component(name, fallback='Coursera Course')
        candidate = clean
        index = 2
        slug = (courses[0].slug if courses else '') or os.path.basename(
            os.path.normpath(source_dir)
        )
        while candidate.casefold() in used:
            candidate = '%s (%s)' % (clean, slug)
            if index > 2:
                candidate = '%s %d' % (candidate, index)
            index += 1
        used.add(candidate.casefold())
        names.append((source_dir, candidate))
    return names


def export_only_sources(outdir, slug=None, media_source=None, output_dir=None):
    """Resolve export-only inputs without any Coursera authentication."""

    if media_source:
        roots = [media_source]
    elif slug:
        roots = [os.path.join(outdir, slug)]
    else:
        try:
            roots = [
                os.path.join(outdir, name)
                for name in sorted(os.listdir(naming.fs_path(outdir)))
                if os.path.isdir(naming.fs_path(os.path.join(outdir, name)))
                and not name.startswith('.')
                and name.casefold() not in {'coursera-media', 'media-library'}
            ]
        except OSError:
            roots = []

    expanded = []
    for root in roots:
        if not os.path.isdir(naming.fs_path(root)):
            continue
        if output_dir and os.path.abspath(root) == os.path.abspath(output_dir):
            continue
        expanded.extend(metadata.course_source_dirs(root))
    return expanded
