import importlib.util,pathlib,tempfile,unittest
root=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pipeline',root/'scripts/megadrive.py');pipeline=importlib.util.module_from_spec(spec);spec.loader.exec_module(pipeline)
class ContentTests(unittest.TestCase):
    def test_read_only_identity_and_bad_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'original.md';b=bytearray(1024);b[256:260]=b'SEGA';b[4:8]=(512).to_bytes(4,'big');p.write_bytes(b)
            result=pipeline.inspect(p);self.assertEqual(result['sha256'],pipeline.sha(b));self.assertEqual(p.read_bytes(),b)
            b[4:8]=(513).to_bytes(4,'big');p.write_bytes(b)
            with self.assertRaisesRegex(ValueError,'reset'):pipeline.inspect(p)
    def test_rejects_archive_and_odd_rom(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'bad.md'
            for b in [b'PK'+bytes(1022),bytes(1025)]:
                p.write_bytes(b)
                with self.assertRaises(ValueError):pipeline.inspect(p)
    def test_discovery_rejects_changed_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);data=bytes(8192);p=d/('z80-'+pipeline.sha(data)+'.bin');p.write_bytes(data)
            pipeline.validate_variants(d);p.write_bytes(bytes([1])+data[1:])
            with self.assertRaisesRegex(ValueError,'hash/size'):pipeline.validate_variants(d)
    def test_bios_profile_and_byte_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'bios.bin';b=bytearray(131072)
            b[256:260]=b'SEGA';b[288:296]=b'BOOT ROM';b[496]=ord('U');b[4:8]=(1024).to_bytes(4,'big');p.write_bytes(b)
            result=pipeline.inspect(p,'mega-cd-ntsc-u')
            self.assertEqual(result['sha256'],pipeline.sha(b));self.assertEqual(p.read_bytes(),b)
            b[496]=ord('J');p.write_bytes(b)
            with self.assertRaisesRegex(ValueError,'NTSC-U'):pipeline.inspect(p,'mega-cd-ntsc-u')
            b[496]=ord('U');b[::2],b[1::2]=b[1::2],b[::2];p.write_bytes(b)
            with self.assertRaisesRegex(ValueError,'byte-swapped'):pipeline.inspect(p,'mega-cd-ntsc-u')
    def test_program_ram_page_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);b=bytes(65536)
            p=d/('pram-070000-'+pipeline.sha(b)+'.bin');p.write_bytes(b);pipeline.validate_variants(d)
            p.rename(d/('pram-080000-'+pipeline.sha(b)+'.bin'))
            with self.assertRaisesRegex(ValueError,'page name'):pipeline.validate_variants(d)
    def test_disc_tracks_identity_and_directory_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);disc=d/'disc';disc.mkdir();track=disc/'audio.bin';track.write_bytes(bytes(2352))
            cue=disc/'disc.cue';cue.write_text('FILE "audio.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n')
            original=pipeline.inspect_disc(cue)
            self.assertEqual(original['tracks'][0]['sha256'],pipeline.sha(bytes(2352)))
            track.write_bytes(bytes([1])+bytes(2351));changed=pipeline.inspect_disc(cue)
            self.assertNotEqual(original['sha256'],changed['sha256'])
            disc.rename(d/'relocated');cue=d/'relocated/disc.cue'
            self.assertEqual(pipeline.inspect_disc(cue)['sha256'],changed['sha256'])
            (d/'outside.bin').write_bytes(bytes(2352));cue.write_text('FILE "../outside.bin" BINARY\n')
            with self.assertRaisesRegex(ValueError,'escapes'):pipeline.inspect_disc(cue)
    def test_word_ram_page_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);b=bytes(65536)
            p=d/('wram-030000-'+pipeline.sha(b)+'.bin');p.write_bytes(b);pipeline.validate_variants(d)
            p.rename(d/('wram-040000-'+pipeline.sha(b)+'.bin'))
            with self.assertRaisesRegex(ValueError,'Word RAM'):pipeline.validate_variants(d)
if __name__=='__main__':unittest.main()
