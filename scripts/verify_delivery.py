"""Verify the release member manifest and safe portable paths."""
import argparse
from hashlib import sha256
from pathlib import PurePosixPath, Path
import stat
from zipfile import ZipFile

def verify(archive):
    with ZipFile(archive) as z:
        assert not z.testzip()
        members=z.infolist()
        assert len(members)==len({x.filename for x in members})
        sums=dict(line.split("  ",1)[::-1] for line in z.read("SOC-ATP/SHA256SUMS.txt").decode().splitlines())
        for entry in members:
            p=PurePosixPath(entry.filename)
            assert p.parts[0]=="SOC-ATP" and ".." not in p.parts and not stat.S_ISLNK(entry.external_attr>>16)
            assert not any(x in p.parts for x in (".git",".venv","node_modules",".next",".runtime","raw","__pycache__"))
            assert not p.name.endswith((".sqlite",".zip",".log"))
            if p.name=="SHA256SUMS.txt":continue
            assert sha256(z.read(entry)).hexdigest()==sums.pop(p.relative_to("SOC-ATP").as_posix())
            if p.suffix in (".sh",".command"):assert (entry.external_attr>>16)&0o111
        assert not sums
        print(f"{len(members)} files verified.")
    print(sha256(archive.read_bytes()).hexdigest(),archive.name)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    verify(p.parse_args().archive)
