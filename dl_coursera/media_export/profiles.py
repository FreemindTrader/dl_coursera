"""Export profiles for the media-library exporter."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    name: str
    container: str | None
    embed_subtitles: bool
    keep_external_subtitles: bool

    def resolved_embed(self, override=None):
        if override is None:
            return self.embed_subtitles
        return bool(override)


PROFILES = {
    'skybox': Profile(
        name='skybox',
        container=None,
        embed_subtitles=False,
        keep_external_subtitles=True,
    ),
    'plex': Profile(
        name='plex',
        container='mkv',
        embed_subtitles=True,
        keep_external_subtitles=False,
    ),
    'jellyfin': Profile(
        name='jellyfin',
        container='mkv',
        embed_subtitles=True,
        keep_external_subtitles=False,
    ),
}


def get(name):
    try:
        return PROFILES[name]
    except KeyError:
        raise ValueError(
            'unknown media profile %r; choose skybox, plex or jellyfin' % name
        )
