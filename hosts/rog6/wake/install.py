from pathlib import Path
import os, shutil, subprocess

here = Path(__file__).resolve().parent
home = Path.home()
root = home / "rog-services"
boot = home / "rog-boot.sh"
before = boot.read_text()
marker = "exec </dev/null\n"
fragment = (here / "boot.fragment").read_text()
assert before.count(marker) == 1
assert "jelly-wake-start" not in before or fragment in before
after = before if fragment in before else before.replace(marker,marker+fragment)
archive = root / "wake-build/wake.zip"
assert archive.is_file()
for src, name, mode in [(here/"start","jelly-wake-start",0o700),(archive,"jelly-wake.zip",0o400)]:
    dst=root/name
    if dst.exists() and dst.read_bytes()==src.read_bytes():
        continue
    tmp=root/(name+".new")
    shutil.copyfile(src,tmp)
    tmp.chmod(mode)
    tmp.replace(dst)
if after != before:
    backup = home/"rog-boot.before-jelly-wake"
    if not backup.exists():
        shutil.copy2(boot,backup)
    tmp=home/"rog-boot.sh.new"
    tmp.write_text(after)
    tmp.chmod(boot.stat().st_mode & 0o777)
    subprocess.run(["/bin/sh","-n",str(tmp)],check=True)
    assert boot.read_text()==before
    tmp.replace(boot)
