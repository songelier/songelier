"""Make a small copy of a real iTunes or Music library, to try Migration on.

    uv run scripts/make_sample_library.py <folder with the library> ../dev-library

It takes a few Albums of every kind a Migration has to deal with (held back for
each reason, with the year or cover missing, with a song twice), some of every
thing that is left behind, and fills up with others. The library file is cut
down to the same songs and the playlists with any of them. The library itself is
only read. Keep the copy out of git: ../dev-library is ignored.
"""

import argparse
import os
import plistlib
import random
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any

from songelier.migration.itunes_library import find_files, read_library
from songelier.migration.plan import (
    AUDIOBOOKS,
    VIDEOS,
    Album,
    ScannedFile,
    make_plan,
)
from songelier.storage.audio_files import (
    IMAGES,
    OTHER_AUDIO,
    READABLE_AUDIO,
    TrackMetadata,
)

OF_EACH_KIND = 3
# A film or a whole audiobook says no more than a small file does.
MAX_BYTES = 100_000_000


def music_in(folder: Path) -> list[ScannedFile]:
    """The files a Migration looks at. Their own tags aren't read, which would
    take long; the library file has them."""
    kinds = READABLE_AUDIO | OTHER_AUDIO | VIDEOS | AUDIOBOOKS | IMAGES
    files = []
    for where, folders, names in os.walk(folder):
        folders[:] = [f for f in folders if not f.startswith(".")]
        for name in names:
            path = Path(where) / name
            suffix = path.suffix.lower()
            if name.startswith(".") or suffix not in kinds:
                continue
            files.append(
                ScannedFile(
                    path.relative_to(folder).as_posix(),
                    path.stat().st_size,
                    TrackMetadata(title=path.stem)
                    if suffix in READABLE_AUDIO
                    else None,
                )
            )
    return files


def kinds_of(album: Album) -> set[str]:
    """What there is to see in an Album."""
    kinds = {" ".join(reason.split(":")[0].split()[:2]) for reason in album.reasons}
    kinds |= {s.file.suffix for s in album.songs}
    if not any(s.metadata.year for s in album.songs):
        kinds.add("no year")
    if any(s.metadata.compilation for s in album.songs):
        kinds.add("compilation")
    if any(e.get("Rating") for s in album.songs for e in s.entries):
        kinds.add("rated")
    return kinds


def choose(files: list[ScannedFile], library: dict[str, Any], albums: int) -> set[str]:
    """The paths of the files to copy."""
    plan = make_plan(files, library)
    sizes = {f.path: f.size for f in files}
    chosen: set[str] = set()
    for names in plan.left_behind.values():
        small = [n for n in names if sizes.get(n, MAX_BYTES) < MAX_BYTES]
        chosen.update(small[:OF_EACH_KIND])
    # Songs that are there twice, with the Albums they are in.
    folders = {path.rpartition("/")[0] for path in chosen}

    seen: dict[str, int] = defaultdict(int)
    picked: list[Album] = []
    rest: list[Album] = []
    for album in random.Random(1).sample(plan.albums, len(plan.albums)):
        kinds = kinds_of(album)
        wanted = any(seen[kind] < OF_EACH_KIND for kind in kinds)
        if wanted or folders & {s.file.folder for s in album.songs}:
            picked.append(album)
            for kind in kinds:
                seen[kind] += 1
        else:
            rest.append(album)
    picked += rest[: max(0, albums - len(picked))]
    # The other parts of a split Album belong to the picture.
    titles = {a.title.lower() for a in picked if a.reasons and a.title}
    picked += [a for a in rest if a.title.lower() in titles and a not in picked]

    chosen |= {s.file.path for a in picked for s in a.songs}
    folders = {path.rpartition("/")[0] for path in chosen}
    chosen |= {f.path for f in files if f.suffix in IMAGES and f.folder in folders}
    print(f"{len(picked)} Albums, of these {sum(bool(a.reasons) for a in picked)} held")
    return chosen


def cut_down(raw: dict[str, Any], keep: set[int]) -> dict[str, Any]:
    """The library file with only these songs, and playlists with any left."""
    tracks = {k: t for k, t in raw["Tracks"].items() if t["Track ID"] in keep}
    playlists = []
    for playlist in raw["Playlists"]:
        items = [i for i in playlist.get("Playlist Items", []) if i["Track ID"] in keep]
        if items:
            playlists.append(playlist | {"Playlist Items": items})
    return raw | {"Tracks": tracks, "Playlists": playlists}


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("library", type=Path, help="folder with the library file in it")
    parser.add_argument("target", type=Path, help="folder to make")
    parser.add_argument("--albums", type=int, default=60)
    args = parser.parse_args()
    if args.target.exists():
        parser.error(f"{args.target} exists already")
    xml = max(args.library.glob("*.xml"), key=lambda p: p.stat().st_size, default=None)
    if xml is None:
        parser.error(f"There's no library file in {args.library}")

    data = xml.read_bytes()
    library = read_library(data)
    print("Listing the files…")
    files = music_in(args.library)
    chosen = choose(files, library, args.albums)
    total = sum(f.size for f in files if f.path in chosen)
    print(f"Copying {len(chosen)} files, {total / 1e9:.1f} GB…")
    for path in sorted(chosen):
        target = args.target / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.library / path, target)

    entries = find_files(library["songs"], {f.path: "" for f in files})
    keep = {e["Track ID"] for path in chosen for e in entries.get(path, [])}
    # A few without a file here too, as every old library has.
    found = {e["Track ID"] for known in entries.values() for e in known}
    missing = [s["Track ID"] for s in library["songs"] if s["Track ID"] not in found]
    keep |= set(random.Random(1).sample(missing, min(len(missing), 20)))
    (args.target / xml.name).write_bytes(
        plistlib.dumps(cut_down(plistlib.loads(data), keep))
    )


if __name__ == "__main__":
    main()
