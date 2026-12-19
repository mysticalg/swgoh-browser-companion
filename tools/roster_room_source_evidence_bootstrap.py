"""Restore only the pinned, account-free primary metadata into this task's work."""
from pathlib import Path
import tarfile,hashlib
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'work/roster-room-source-evidence/primary-6edcebc3'
ARCHIVE=BASE/'source-evidence-handoff.tar.gz'
SHA='6edcebc3f7e18d34ac52ee526a4b65d7956b1a8c0ed53c02945871dbe3ae1576'
def main():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=SHA:raise ValueError('Primary input fingerprint differs')
    destination=(BASE/'extracted').resolve()
    with tarfile.open(ARCHIVE) as archive:
        for member in archive.getmembers():
            target=(destination/member.name).resolve()
            if not target.is_relative_to(destination) or member.issym() or member.islnk() or not (member.isfile() or member.isdir()):raise ValueError('Non-metadata archive entry refused')
        archive.extractall(destination,filter='data')
    print('Restored pinned primary metadata (no GLB binaries, accounts or sessions)')
if __name__=='__main__':main()
