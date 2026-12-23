"""Save ROG 6 settings from inside Nix-on-Droid. Keep the output private."""

import contextlib
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tarfile
import tempfile

HOME = Path.home()
SERVICES = Path("rog-services")
ARR = SERVICES / "arr"
IMMICH = Path("rog-immich")
DATABASES = [SERVICES / "data/data/jellyfin.db"]
FILES = [
    Path(name) for name in (
        ".config/nixpkgs/nix-on-droid.nix", ".nix-channels", ".termux/termux.properties",
        ".bash_profile", ".bashrc", ".profile", "rog-boot.sh", "rog-start.sh",
        "rog-channel", "rog-channel-inner", "rog-nix-eval.sh", "pgcheck-V010hJ6u/passwd",
        "pgcheck-V010hJ6u/ext",
    )
]
FILES += [SERVICES / name for name in (
    "Caddyfile", "backup", "db-launch", "testrestore", "enable-https", "inside",
    "jf.sh", "launch", "libs", "media.key", "tsproxy.py", "wdmedia.py", "verified",
    "config", "data/root", "data/plugins/configurations", "data/data/playlists",
    "data/data/ScheduledTasks", "data/data/device.txt", "hw/ffmpeg", "hw/runner",
    "hw/native.py", "hw/ffmpeg-android",
)]
FILES += [ARR / name for name in (
    "arr-launch", "enabled", "use-import", "service", "startarr", "ts-run",
    "jelly-update", "jf.key", "notify-jellyfin", "wd-live.so", "Medier.apk",
    "rogstatus.py", "status.html", "status.owner", "status-run", "traffic.zip",
    "packages/Radarr/Radarr", "packages/Radarr/ffprobe", "packages/Radarr/Openur.Mono.Unix.dll",
    "v5/Sonarr/Sonarr", "v5/Sonarr/ffprobe", "v5/Sonarr/Openur.Mono.Unix.dll", "packages/Prowlarr/Prowlarr",
)]
FILES += [IMMICH / name for name in (
    "config.json", "inside", "launch", "rog_ml.py", "start-cpu.sh", "start-ml.sh",
    "tailnet.cjs", "ai-watch", "ai-import.mjs", "health24.py", "wd/active.json",
    "wd/erik.json", "wd/jaz.json", "wd/jaz.key", "wd/hooks.mjs", "wd/jazstart",
    "wd/library.mjs", "wd/refresh-jaz.py", "wd/refresh.py", "wd/remote.mjs",
    "wd/streaming.py", "db/postgresql.conf", "db/pg_hba.conf", "db/pg_ident.conf",
)]
for app in ("Sonarr", "Radarr", "Prowlarr"):
    folder = ARR / "migration" / (app + "-data")
    FILES.append(folder / "config.xml")
    DATABASES.append(folder / (app.lower() + ".db"))


def snapshot_db(source, target):
    with contextlib.closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
        with contextlib.closing(sqlite3.connect(target)) as copy:
            db.backup(copy, pages=512)
            if copy.execute("pragma integrity_check").fetchall() != [("ok",)]:
                raise ValueError(source)


def save(output):
    os.umask(0o077)
    os.chdir(HOME)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        stage = Path(tmp)
        for path in DATABASES:
            snapshot_db(path.absolute(), stage / path.name)
        metadata = {
            "profile": os.path.realpath(".nix-profile"),
            "channels": {p.name: str(p.resolve()) for p in Path(".nix-defexpr/channels").iterdir()},
            "store": sorted(os.listdir("/nix/store")),
            "links": {str(p): os.readlink(p) for d in (IMMICH, SERVICES, SERVICES / "hw")
                      for p in d.iterdir() if p.is_symlink()},
        }
        (stage / "nix.json").write_text(json.dumps(metadata, indent=2))
        with tarfile.open(output, "x:gz", compresslevel=3) as archive:
            for path in FILES:
                archive.add(path, arcname=str(Path("home") / path))
            for name in (".codex/config.toml", ".config/nix/nix.conf"):
                path = Path(name)
                if path.is_file() and not path.is_symlink():
                    archive.add(path, arcname=str(Path("home") / path))
            for path in DATABASES:
                archive.add(stage / path.name, arcname=str(Path("home") / path))
            archive.add(stage / "nix.json", arcname="nix.json")
            archive.add(Path(".nix-defexpr/channels/manifest.nix").resolve(), "channels.nix")
            archive.add(Path(".nix-profile/manifest.nix").resolve(), "profile.nix")
    with output.open("rb") as f:
        print(hashlib.file_digest(f, "sha256").hexdigest(), output.name, sep="  ")


if __name__ == "__main__":
    save(Path(sys.argv[1]).absolute())
