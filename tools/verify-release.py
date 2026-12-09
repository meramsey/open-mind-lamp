#!/usr/bin/env python3
"""Validate release/candidate member hashes and private-directory exclusions without extraction."""
import hashlib
import json
from pathlib import PurePosixPath
import sys
import tarfile


def main():
    with tarfile.open(sys.argv[1], 'r:gz') as archive:
        members = archive.getmembers()
        names = [m.name for m in members]
        if len(names) != len(set(names)):
            raise ValueError('Duplicate archive members')
        for member in members:
            path = PurePosixPath(member.name)
            if not member.isfile() or path.is_absolute() or any(p in ('..', 'backups', '.git', '.tools', '__pycache__') for p in path.parts):
                raise ValueError(f'Unexpected/private archive path: {member.name}')
        manifest = json.load(archive.extractfile('manifest.json'))
        hashes = json.load(archive.extractfile('file-sha256.json'))
        if manifest.get('hardware_qualified') is not False:
            raise ValueError('Bundle must retain the documented hardware-qualification limits')
        if manifest.get('status') not in ('release', 'hardware-validation-candidate'):
            raise ValueError('Unknown bundle status')
        if manifest.get('status') == 'release' and (manifest.get('source_dirty') is not False or len(manifest.get('source_commit','')) != 40):
            raise ValueError('Official bundle lacks clean source provenance')
        if set(hashes) != set(names) - {'manifest.json', 'file-sha256.json'}:
            raise ValueError('File hash inventory does not match archive')
        for name, digest in hashes.items():
            if hashlib.sha256(archive.extractfile(name).read()).hexdigest() != digest:
                raise ValueError(f'Hash mismatch: {name}')
        for required in ('source/LICENSE', 'source/THIRD_PARTY_NOTICES.md', 'source/docs/validation.md',
                         'firmware/open-mind-lamp.bin', 'firmware/bootloader/bootloader.bin',
                         'firmware/partition_table/partition-table.bin', 'sbom.spdx.json', 'python-tools.txt'):
            if required not in hashes:
                raise ValueError(f'Missing release artifact: {required}')
        for stem in ('Open_Mind_Lamp_Owners_Manual', 'Open_Mind_Lamp_Experiment_Validation_Handbook'):
            name = f'manuals/{stem}_v{manifest["version"]}.pdf'
            if manifest['status'] == 'release' and name not in hashes:
                raise ValueError(f'Missing release manual: {name}')
            if name in hashes and not archive.extractfile(name).read(5) == b'%PDF-':
                raise ValueError(f'Missing or invalid manual PDF: {name}')
        print(f'Verified {manifest["status"]}: {len(hashes)} file hashes; source, binaries, notices and SBOM present; private data excluded.')


if __name__ == '__main__': main()
