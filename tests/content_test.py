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
if __name__=='__main__':unittest.main()
