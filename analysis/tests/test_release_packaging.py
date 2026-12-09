import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('release_package',ROOT/'tools/package-release.py')
package=importlib.util.module_from_spec(spec);spec.loader.exec_module(package)


class ReleasePackagingTests(unittest.TestCase):
    def fixture(self,root):
        tracked=['VERSION','LICENSE','THIRD_PARTY_NOTICES.md','README.md','docs/validation.md','tools/public.py']
        for name in tracked:
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('0.3.0\n' if name=='VERSION' else 'Public source\n')
        build=root/'firmware/build';build.mkdir(parents=True)
        for name in ['open-mind-lamp.bin','open-mind-lamp.elf','open-mind-lamp.map','bootloader/bootloader.bin','partition_table/partition-table.bin']:
            path=build/name;path.parent.mkdir(exist_ok=True);path.write_bytes(b'fixture artifact\n')
        app=bytearray(128);app[0]=0xe9;struct.pack_into('<I',app,32,0xabcd5432);app[48:53]=b'0.3.0'
        (build/'open-mind-lamp.bin').write_bytes(app+b'a'*40)
        (root/'firmware/sdkconfig').write_text('CONFIG_EXAMPLE=y\n')
        (root/'firmware/private-recording.json').write_text('DO NOT PACKAGE')
        idf=root/'idf';idf.mkdir();(idf/'LICENSE').write_text('Fixture upstream notice')
        def git(args,**kwargs):
            if 'ls-files' in args:value='\0'.join(tracked)+'\0'
            elif 'status' in args:value=''
            elif str(idf) in args:value='b'*40+'\n'
            else:value='a'*40+'\n'
            return value if kwargs.get('text') else value.encode()
        return build,idf,git

    def create(self,root,output,git):
        output.mkdir();(output/'sbom.spdx.json').write_text('{}');(output/'python-tools.txt').write_text('example==1\n')
        (output/'manuals').mkdir()
        for stem in ('Open_Mind_Lamp_Owners_Manual','Open_Mind_Lamp_Experiment_Validation_Handbook'):
            (output/'manuals'/f'{stem}_v0.3.0.pdf').write_bytes(b'%PDF-fixture')
        for name in ('manuals-manifest.json','pdf-validation.json'):(output/'manuals'/name).write_text('{}')
        args=['package-release.py',str(root/'idf'),'--official','--build-dir',str(root/'firmware/build'),
              '--sdkconfig',str(root/'firmware/sdkconfig'),'--output',str(output)]
        with patch.object(package,'ROOT',root),patch.object(sys,'argv',args),patch.object(package.subprocess,'check_output',side_effect=git),contextlib.redirect_stdout(io.StringIO()):
            package.main()
        return output/'open-mind-lamp-0.3.0.tar.gz'

    def test_official_bundle_excludes_untracked_private_and_host_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_,_,git=self.fixture(root);archive=self.create(root,root/'out',git)
            with tarfile.open(archive) as tar:
                names=tar.getnames();self.assertNotIn('source/firmware/private-recording.json',names)
                self.assertNotIn('firmware/open-mind-lamp.map',names)
                metadata=json.load(tar.extractfile('manifest.json'))
                self.assertEqual(metadata['status'],'release');self.assertEqual(metadata['source_commit'],'a'*40)
                self.assertFalse(metadata['source_dirty'])

    def test_bundle_is_byte_reproducible_for_identical_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_,_,git=self.fixture(root)
            first=self.create(root,root/'one',git);second=self.create(root,root/'two',git)
            self.assertEqual(first.read_bytes(),second.read_bytes())

    def test_official_dirty_tree_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_,_,git=self.fixture(root)
            def dirty(args,**kwargs):return b' M VERSION\n' if 'status' in args else git(args,**kwargs)
            with self.assertRaisesRegex(ValueError,'clean'):self.create(root,root/'out',dirty)

    def test_official_unmerged_head_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);_,_,git=self.fixture(root)
            def unmerged(args,**kwargs):return 'c'*40+'\n' if args[-1]=='origin/main' else git(args,**kwargs)
            with self.assertRaisesRegex(ValueError,'origin/main'):self.create(root,root/'out',unmerged)

    def test_stale_development_image_is_not_relabelled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);build,_,git=self.fixture(root)
            image=bytearray((build/'open-mind-lamp.bin').read_bytes());image[48:60]=b'0.3.0-dev.6\0';(build/'open-mind-lamp.bin').write_bytes(image)
            with self.assertRaisesRegex(ValueError,'descriptor/provenance'):self.create(root,root/'out',git)


if __name__=='__main__':unittest.main()
