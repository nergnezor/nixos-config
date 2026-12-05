"""Validate the selected MiniMe images and publish companion-flash progress to Noctalia."""

import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile


def firmware_version(directory):
    versions = []
    for index, address in enumerate((0x08020000, 0x08210000)):
        path = directory / f"bank{index}.bin"
        with path.open("rb") as file:
            data = file.read(247 * 8192 + 1)
        if not 1032 <= len(data) <= 247 * 8192:
            raise ValueError(f"Ogiltig storlek på {path.name}")
        major, minor, patch, model, checksum, size, bank = struct.unpack_from("<7I", data)
        reset, = struct.unpack_from("<I", data, 0x404)
        if (model != (568 << 16 | 1210) or bank != index + 1 or size != len(data) - 1024
                or not reset & 1 or not address + 1024 <= reset < address + len(data)
                or sum(data[1024:]) != checksum):
            raise ValueError(f"{path.name} är ingen giltig MiniMe-bank")
        versions.append(f"{major}.{minor}.{patch}")
    if versions[0] != versions[1]:
        raise ValueError("Firmwarebankerna har olika versioner")
    return versions[0]


def save(state, job):
    temp = state / "job.tmp"
    temp.write_text(json.dumps(job, ensure_ascii=False))
    temp.replace(state / "job.json")


def paired_peer(number):
    result = subprocess.run(["bluetoothctl", "devices", "Paired"], capture_output=True, text=True, timeout=8)
    matches = re.findall(rf"^Device ([A-Fa-f0-9:]{{17}}) Companion {int(number)}$", result.stdout, re.M)
    return matches[0] if len(matches) == 1 else None


def flash(number, directory, state, expected):
    state.mkdir(parents=True, exist_ok=True)
    job = dict(active=True, progress=0, error=False, message=f"Söker efter Companion {number} …")
    save(state, job)
    try:
        if not number.isdecimal() or not 0 <= int(number) <= 65535:
            raise ValueError("Ogiltigt Companion-nummer")
        exe = shutil.which("companion-flash") or str(Path.home() / ".local/bin/companion-flash")
        with tempfile.TemporaryDirectory() as tmp:
            images = Path(tmp)
            for name in ("bank0.bin", "bank1.bin"):
                shutil.copyfile(directory / name, images / name)
            if firmware_version(images) != expected:
                raise ValueError("Bygget har ändrats. Kontrollera firmwaremappen igen.")
            for attempt in range(2):
                size = 0
                verified = False
                errors = []
                with subprocess.Popen([exe, number, images], stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True) as process:
                    for raw in process.stdout:
                        line = raw.strip()
                        print(line, flush=True)
                        if not line:
                            continue
                        if line.startswith("Error:") or errors:
                            errors.append(line)
                        if match := re.fullmatch(r"Writing (\d+) bytes to bank (\d+)", line):
                            size = int(match[1])
                            job["message"] = f"Skriver till bank {match[2]} …"
                        elif match := re.fullmatch(r"(\d+) bytes confirmed", line):
                            sent = int(match[1])
                            job.update(progress=sent / size, message=f"{sent:,} av {size:,} byte bekräftade")
                        elif line.startswith("Firmware sent."):
                            job.update(progress=1, message="Väntar på omstart och verifiering …")
                        elif match := re.fullmatch(rf"Companion {int(number)} restarted on bank (\d+)\. Firmware checksum verified\.", line):
                            verified = True
                            job["message"] = f"Companion {number} · {expected} · bank {match[1]} verifierad"
                        else:
                            continue
                        save(state, job)
                if process.returncode == 0 and verified:
                    job["active"] = False
                    save(state, job)
                    peer = paired_peer(number)
                    if peer:
                        subprocess.run(["bluetoothctl", "disconnect", peer], timeout=10, check=False)
                    return
                detail = " ".join(errors) or "Kunde inte verifiera firmware efter överföringen."
                if attempt == 0 and not size and "Failed to register notify session" in detail:
                    peer = paired_peer(number)
                    if peer:
                        job["message"] = "Förnyar datorns parkoppling och ansluter igen …"
                        save(state, job)
                        if subprocess.run(["bluetoothctl", "remove", peer], timeout=10).returncode == 0:
                            continue
                raise RuntimeError(detail)
    except Exception as error:
        if job["active"]:
            job.update(active=False, error=True, message=str(error))
            save(state, job)
        raise


if __name__ == "__main__":
    try:
        action, *args = sys.argv[1:]
        if action == "inspect":
            print(firmware_version(Path(args[0]).expanduser()))
        elif action == "flash":
            number, path, state, expected = args
            flash(number, Path(path).expanduser(), Path(state), expected)
        elif action == "stopped":
            path = Path(args[0])
            file = path / "job.json"
            if file.is_file():
                job = json.loads(file.read_text())
                if job["active"]:
                    job.update(active=False, error=True, message="Uppdateraren avbröts före verifiering.")
                    save(path, job)
        else:
            raise ValueError("Okänd åtgärd")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
