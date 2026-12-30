"""Media types and the one second-copy destination for each file."""
from pathlib import Path

PHOTO_SUFFIXES = {".jpg", ".jpeg"}
MEMORIES_VIDEO_SUFFIXES = {".mp4", ".mov", ".m4v"}
VIDEO_SUFFIXES = MEMORIES_VIDEO_SUFFIXES | {".avi", ".mts", ".m2ts"}
MEDIA_SUFFIXES = PHOTO_SUFFIXES | VIDEO_SUFFIXES


def is_video(name):
    return Path(name).suffix.lower() in VIDEO_SUFFIXES


def media_counts(items, name_key="renamed"):
    videos = sum(is_video(i.get(name_key, "")) for i in items)
    return len(items) - videos, videos


class SecondCopy:
    """Route approved playable videos to Memories, all other files privately.

    No extra media copy is created for publication. Metadata remains at the
    ordinary second-copy location. Concrete paths are exposed for locking.
    """
    def __init__(self, primary, videos=None):
        self.primary = Path(primary)
        self.videos = Path(videos) if videos else None

    @property
    def all_paths(self):
        return [self.primary] + ([self.videos] if self.videos else [])

    def __truediv__(self, name):
        root = self.videos if self.videos and Path(name).suffix.lower() in MEMORIES_VIDEO_SUFFIXES else self.primary
        return root / name

    def __str__(self):
        return str(self.primary)

    def mkdir(self, **kwargs):
        for root in self.all_paths:
            root.mkdir(**kwargs)

    def iterdir(self):
        for root in self.all_paths:
            yield from root.iterdir()
