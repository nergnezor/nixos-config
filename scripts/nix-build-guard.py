import os
import pwd
import subprocess
import sys
import time
from pathlib import Path

CGROUP = Path("/sys/fs/cgroup")
NIX = CGROUP / "system.slice/nix-daemon.service"
ACCOUNT = pwd.getpwnam("erik")
RUNTIME = Path(f"/run/user/{ACCOUNT.pw_uid}")
SESSION = CGROUP / f"user.slice/user-{ACCOUNT.pw_uid}.slice/user@{ACCOUNT.pw_uid}.service"
PROBES = {
    "niri.service": ("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
                     "org.gnome.Mutter.DisplayConfig", "GetCurrentState"),
    "noctalia.service": ("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                         "org.freedesktop.Notifications", "GetServerInformation"),
}


def session_command(args, timeout):
    return subprocess.run(
        args, user=ACCOUNT.pw_uid, group=ACCOUNT.pw_gid, extra_groups=[],
        env={"PATH": os.environ["PATH"], "HOME": ACCOUNT.pw_dir, "LC_ALL": "C",
             "XDG_RUNTIME_DIR": str(RUNTIME), "DBUS_SESSION_BUS_ADDRESS": f"unix:path={RUNTIME}/bus"},
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        timeout=timeout, text=True,
    )


def stalled_units():
    stalled = set()
    for folder in (SESSION / "app.slice", SESSION / "session.slice"):
        for unit in folder.glob("*"):
            if str(unit) == os.environ.get("CURRENT_REBUILD_CGROUP"):
                continue
            if not (unit.name.startswith(("app-", "kitty-")) or unit.name in PROBES):
                continue
            for resource in ("cpu", "memory", "io"):
                try:
                    lines = (unit / f"{resource}.pressure").read_text().splitlines()
                except FileNotFoundError:
                    break
                for line in lines:
                    fields = line.split()
                    if fields[0] == "full" and float(fields[1].removeprefix("avg10=")) >= 25:
                        stalled.add(unit.name)
    if (RUNTIME / "bus").exists():
        for unit, method in PROBES.items():
            try:
                reply = session_command(["busctl", "--user", "--auto-start=no", "--timeout=2",
                                         "call", *method], timeout=3)
                if "timed out" in reply.stderr.lower():
                    stalled.add(unit)
            except subprocess.TimeoutExpired:
                stalled.add(unit)
    return stalled


def set_limits(limited):
    groups = [NIX]
    # An existing root rebuild can run outside nix-daemon's cgroup.
    if extra := os.environ.get("CURRENT_REBUILD_CGROUP"):
        groups.append(Path(extra))
    for group in groups:
        for name, value in (("cpu.max", "200000 100000" if limited else "max 100000"),
                            ("memory.high", str(14 * 1024**3) if limited else "max")):
            path = group / name
            try:
                if path.read_text().strip() != value:
                    path.write_text(value)
            except FileNotFoundError:
                continue


def monitor():
    limited = False
    previous = set()
    healthy_since = None
    pending = ""
    set_limits(False)
    while True:
        stalled = stalled_units()
        now = time.monotonic()
        if len(stalled) >= 2:
            healthy_since = None
        elif healthy_since is None:
            healthy_since = now
        repeated = previous & stalled
        if not limited and len(repeated) >= 2:
            limited = True
            pending = "Flera program svarar långsamt. Nix-byggen bromsas."
            print(pending, ", ".join(sorted(repeated)), flush=True)
        elif limited and healthy_since is not None and now - healthy_since >= 30:
            limited = False
            message = "Nix-byggen körs med normal hastighet igen."
            print(message, flush=True)
            pending = f"{pending} {message}".strip()
        set_limits(limited)
        if pending and (RUNTIME / "bus").exists():
            try:
                reply = session_command(["notify-send", "--app-name=Nix", "--urgency=critical",
                                         "Byggskydd", pending], timeout=3)
                if reply.returncode == 0:
                    pending = ""
            except subprocess.TimeoutExpired:
                pass
        previous = stalled
        time.sleep(3)


if __name__ == "__main__":
    if sys.argv[1:] == ["--restore"]:
        set_limits(False)
    else:
        monitor()
