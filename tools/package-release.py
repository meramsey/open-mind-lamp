#!/usr/bin/env python3
"""Package only allowlisted source, firmware and upstream notices. Never includes backups."""
import gzip
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import struct
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('idf', type=Path)
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'firmware/build')
    parser.add_argument('--sdkconfig', type=Path, default=ROOT / 'firmware/sdkconfig')
    parser.add_argument('--output', type=Path, default=ROOT / 'release')
    parser.add_argument('--official', action='store_true')
    parser.add_argument('--manuals-dir', type=Path)
    args = parser.parse_args()
    idf = args.idf.resolve()
    version = (ROOT / 'VERSION').read_text().strip()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    source_commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = bool(subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain']))
    if args.official:
        import re
        main_commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'origin/main'], text=True).strip()
        if dirty or source_commit != main_commit or not re.fullmatch(r'\d+\.\d+\.\d+', version):
            raise ValueError('Official packaging requires a clean, stable-version origin/main checkout')
    archive = output / f'open-mind-lamp-{version}{"" if args.official else "-candidate"}.tar.gz'
    if archive.exists():
        raise FileExistsError(f'Refusing to overwrite {archive}')
    files = {}
    roots = {'.github', 'firmware', 'web', 'analysis', 'tools', 'hardware', 'docs', 'examples', 'integrations'}
    top = {'.gitignore', 'LICENSE', 'THIRD_PARTY_NOTICES.md', 'README.md', 'VERSION', 'CHANGELOG.md', 'CONTRIBUTING.md', 'SECURITY.md'}
    tracked = subprocess.check_output(['git', '-C', str(ROOT), 'ls-files', '-z']).decode().split('\0')
    for name in filter(None, tracked):
        rel = Path(name); path = ROOT / rel
        if (rel.parts[0] in roots or name in top) and path.is_file() and not path.is_symlink():
            if not any(part in ('build', 'managed_components', '__pycache__', 'test-results') for part in rel.parts):
                if name not in ('firmware/sdkconfig', 'firmware/sdkconfig.old') and path.suffix not in ('.pyc', '.log'):
                    files[f'source/{rel.as_posix()}'] = path
    build = args.build_dir.resolve()
    if args.official:
        app = (build / 'open-mind-lamp.bin').read_bytes()
        if (len(app) < 112 or app[0] != 0xe9 or struct.unpack_from('<I', app, 32)[0] != 0xabcd5432 or
                app[48:80].split(b'\0', 1)[0] != version.encode() or source_commit.encode() not in app):
            raise ValueError('Application descriptor/provenance does not match the official release source')
    for name in ('open-mind-lamp.bin', 'open-mind-lamp.elf', 'open-mind-lamp.map',
                 'bootloader/bootloader.bin', 'partition_table/partition-table.bin'):
        if not (args.official and name.endswith('.map')):
            files[f'firmware/{name}'] = build / name
    files['firmware/sdkconfig'] = args.sdkconfig.resolve()
    files['sbom.spdx.json'] = output / 'sbom.spdx.json'
    files['python-tools.txt'] = output / 'python-tools.txt'
    manuals = args.manuals_dir or output / 'manuals'
    for name in (f'Open_Mind_Lamp_Owners_Manual_v{version}.pdf',
                 f'Open_Mind_Lamp_Experiment_Validation_Handbook_v{version}.pdf',
                 'manuals-manifest.json', 'pdf-validation.json'):
        if not (manuals / name).is_file():
            raise FileNotFoundError(f'Build and validate the manuals first: {manuals / name}')
        files[f'manuals/{name}'] = manuals / name
    # Include actual upstream notice/license texts, retaining source-relative paths.
    for base, prefix in ((idf, 'esp-idf'), (ROOT / 'firmware/managed_components', 'managed-components')):
        for directory, dirs, names in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__', 'build', 'node_modules')]
            for name in names:
                upper = name.upper()
                if upper.startswith(('LICENSE', 'LICENCE', 'COPYING', 'NOTICE', 'COPYRIGHT')):
                    path = Path(directory) / name
                    if path.is_file() and not path.is_symlink():
                        files[f'third-party/{prefix}/{path.relative_to(base)}'] = path
    metadata = dict(version=version, status='release' if args.official else 'hardware-validation-candidate', hardware_qualified=False,
                    source_commit=source_commit, source_dirty=dirty,
                    idf_commit=subprocess.check_output(['git', '-C', str(idf), 'rev-parse', 'HEAD'], text=True).strip(),
                    qualification='See source/docs/validation.md; physical checks remain outstanding.',
                    flash_offsets={'bootloader/bootloader.bin': '0x0', 'partition_table/partition-table.bin': '0x8000', 'open-mind-lamp.bin': '0x10000'})
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())}
    # Fixed archive timestamps make repackaging identical build inputs reproducible.
    with archive.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as gz, tarfile.open(fileobj=gz, mode='w') as tar:
        for name, path in sorted(files.items()):
            data = path.read_bytes(); info = tarfile.TarInfo(name); info.size = len(data)
            info.mode = 0o755 if os.access(path, os.X_OK) else 0o644
            tar.addfile(info, io.BytesIO(data))
        for name, value in (('manifest.json', metadata), ('file-sha256.json', hashes)):
            data = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()
            info = tarfile.TarInfo(name); info.size = len(data); info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
    (output / 'SHA256SUMS').write_text(f'{hashlib.sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n')
    print(f'Bundle: {archive} ({archive.stat().st_size} bytes; {len(files)} source/artifact/notice files)')
    print('See docs/validation.md for hardware coverage. Packaging does not publish or deploy.')


if __name__ == '__main__': main()
