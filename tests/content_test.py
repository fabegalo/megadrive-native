import importlib.util,pathlib,tempfile,unittest
root=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pipeline',root/'scripts/megadrive.py');pipeline=importlib.util.module_from_spec(spec);spec.loader.exec_module(pipeline)
class ContentTests(unittest.TestCase):
    def test_optional_achievement_sdk_changes_native_identity(self):
        from unittest.mock import patch
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp)
            cache = build / 'CMakeCache.txt'
            self.assertEqual(pipeline.achievement_inputs(build), {})
            cache.write_text('NativeAchievements_DIR:PATH=NativeAchievements_DIR-NOTFOUND\n')
            with patch.object(pipeline, 'os') as platform:
                platform.name = 'nt'
                self.assertEqual(pipeline.achievement_inputs(build), {})
                sdk = build / 'local SDK'
                (sdk / 'lib').mkdir(parents=True)
                cache.write_text(f'NativeAchievements_DIR:UNINITIALIZED={sdk}\n', encoding='utf-8')
                (sdk / 'native_achievements.hpp').write_bytes(b'header')
                with self.assertRaises(FileNotFoundError):
                    pipeline.achievement_inputs(build)
                library = sdk / 'lib/NativeAchievements.lib'
                library.write_bytes(b'first')
                original = pipeline.achievement_inputs(build)
                library.write_bytes(b'updated')
                self.assertNotEqual(original, pipeline.achievement_inputs(build))
                install = build / 'New install'
                install.mkdir()
                (install / 'package-manifest.json').write_text('{}')
                with patch.object(pipeline, 'ROOT', install):
                    # An incomplete install may never silently use the developer SDK.
                    with self.assertRaises(FileNotFoundError):
                        pipeline.achievement_inputs(build)
                    bundled = install / 'tools/achievements'
                    bundled.parent.mkdir()
                    sdk.rename(bundled)
                    cache.unlink()
                    self.assertNotEqual(original, pipeline.achievement_inputs(build))
                    self.assertEqual(pipeline.package_options(build),
                                     ['-DNativeAchievements_DIR:PATH=' + bundled.as_posix()])
                    cache.write_text('CMAKE_PROJECT_NAME:STATIC=another-project\n')
                    with self.assertRaises(ValueError):
                        pipeline.package_options(build)
                    cache.write_text('CMAKE_PROJECT_NAME:STATIC=megadrive-native\n'
                                     f'CMAKE_HOME_DIRECTORY:INTERNAL={build}\nNativeAchievements_DIR:PATH={sdk}\n',
                                     encoding='utf-8')
                    self.assertIn('--fresh', pipeline.package_options(build))
                    self.assertNotEqual(original, pipeline.achievement_inputs(build))
                platform.name = 'posix'
                with patch.object(pipeline, 'ROOT', install):
                    with self.assertRaises(FileNotFoundError):
                        pipeline.achievement_inputs(build)
                    archive = bundled / 'lib/libNativeAchievements.a'
                    archive.write_bytes(b'posix')
                    identity = pipeline.achievement_inputs(build)
                    self.assertIn('lib/libNativeAchievements.a', identity)
                    archive.write_bytes(b'changed')
                    self.assertNotEqual(identity, pipeline.achievement_inputs(build))

    def test_compiler_feedback_is_part_of_native_identity(self):
        for option in ('-fprofile-instr-use','-fprofile-sample-use','-fprofile-use'):
            with self.subTest(option=option),tempfile.TemporaryDirectory() as tmp:
                d=pathlib.Path(tmp);compiler=d/'clang.bin';compiler.write_bytes(b'compiler')
                profile=d/'feedback data.profdata';profile.write_bytes(b'first')
                cache=d/'CMakeCache.txt'
                cache.write_text(f'CMAKE_CXX_COMPILER:FILEPATH={compiler}\nCMAKE_BUILD_TYPE:STRING=Release\nCMAKE_CXX_FLAGS:STRING=/clang:{option}="{profile}"\n')
                first=pipeline.compiler_identity(d)
                self.assertEqual(first['profile_inputs'],{str(profile.resolve()):pipeline.sha(b'first')})
                pipeline.write_compiler_stamp(d,first)
                stamp=d/'mdn-compiler-input.hpp';original_stamp=stamp.read_bytes();original_time=stamp.stat().st_mtime_ns
                pipeline.write_compiler_stamp(d,first)
                self.assertEqual(stamp.stat().st_mtime_ns,original_time)
                profile.write_bytes(b'second')
                second=pipeline.compiler_identity(d)
                self.assertNotEqual(first,second)
                pipeline.write_compiler_stamp(d,second)
                self.assertNotEqual(stamp.read_bytes(),original_stamp)
                profile.unlink()
                with self.assertRaisesRegex(ValueError,'Compiler profile'):pipeline.compiler_identity(d)
    def test_sh2_offline_decoding_fields(self):
        spec=importlib.util.spec_from_file_location('sh2_codegen',root/'scripts/sh2_codegen.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        table=module.decode_table()
        for opcode,expected in [(0x1234,('MOVLS4',(3,4,2))),(0x8123,('MOVWS4',(3,2))),(0xa801,('BRA',(2049,))),(0xc7ff,('MOVA',(255,))),(0x4f2b,('JMP',(15,))),(0x6a53,('MOV',(5,10))),(0x0009,('NOP',())),(0xffff,('ILLEGAL',()))]:
            self.assertEqual(table[opcode],expected)
        encode=lambda words:b''.join(v.to_bytes(2,'big') for v in words)
        loops=module.find_polls(encode([0x6090,0xc802,0x8bfc]),table)
        self.assertEqual(loops,[(4,[0x6090,0xc802,0x8bfc],9,1,0)])
        loops=module.find_polls(encode([0xc517,0x6008,0xc801,0x89fb]),table)
        self.assertEqual(loops,[(6,[0xc517,0x6008,0xc801,0x89fb],16,2,46)])
        self.assertEqual(module.find_polls(encode([0x6000,0xc802,0x8bfc]),table),[])
        self.assertEqual(module.find_polls(encode([0x6202,0x3120,0x89fc]),table),[(4,[0x6202,0x3120,0x89fc],0,4,0)])
        self.assertEqual(module.find_blocks(encode([0x4110,0x8bfd]),table),[(0,[0x4110,0x8bfd])])
        self.assertEqual(module.find_blocks(encode([0x0009,0x8b01]),table),[])
        self.assertEqual(module.find_blocks(encode([0x8bfc]),table),[])
    def test_32x_firmware_identity_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp)
            for name,size in [('vector',256),('master',2048),('slave',1024)]:
                b=bytearray(size);b[:4]=(0x20).to_bytes(4,'big');(d/(name+'.bin')).write_bytes(b)
            result=pipeline.inspect_32x_firmware(d)
            self.assertEqual(result['master']['size'],2048)
            p=d/'slave.bin';b=p.read_bytes();p.write_bytes(b[:20]+bytes([1])+b[21:])
            self.assertNotEqual(result['slave']['sha256'],pipeline.inspect_32x_firmware(d)['slave']['sha256'])
            (d/'duplicate.bin').write_bytes((d/'master.bin').read_bytes())
            with self.assertRaisesRegex(ValueError,'exactly one'):pipeline.inspect_32x_firmware(d)
    def test_32x_profile_and_changed_ram(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);p=d/'test.32x';b=bytearray(1024);b[256:264]=b'SEGA 32X';b[4:8]=(512).to_bytes(4,'big');p.write_bytes(b)
            pipeline.inspect(p,'32x-ntsc-u')
            with self.assertRaisesRegex(ValueError,'32x-ntsc-u'):pipeline.inspect(p)
            with self.assertRaisesRegex(ValueError,'32x-ntsc-u'):pipeline.inspect(p,'md-pal-no-tmss')
            b[256:264]=b'SEGA MEG';p.write_bytes(b)
            for profile in pipeline.CARTRIDGE:self.assertEqual(pipeline.inspect(p,profile)['sha256'],pipeline.sha(b))
            data=bytes(65536);ram=d/('sdram-030000-'+pipeline.sha(data)+'.bin');ram.write_bytes(data);pipeline.validate_variants(d)
            ram.write_bytes(bytes([1])+data[1:])
            with self.assertRaisesRegex(ValueError,'SH-2 variant'):pipeline.validate_variants(d)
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
            with self.assertRaisesRegex(ValueError,'header region U'):pipeline.inspect(p,'mega-cd-ntsc-u')
            self.assertEqual(pipeline.inspect(p,'mega-cd-ntsc-j')['region_header'],'J')
            b[496]=ord('E');p.write_bytes(b)
            self.assertEqual(pipeline.inspect(p,'mega-cd-pal')['region_header'],'E')
            b[497:499]=b' 2';p.write_bytes(b)
            with self.assertRaisesRegex(ValueError,'revision'):pipeline.inspect(p,'mega-cd-pal')
            b[497:499]=b'  ';b[288:304]=b'MEGA-LD BOOT ROM';p.write_bytes(b)
            with self.assertRaisesRegex(ValueError,'LaserActive'):pipeline.inspect(p,'mega-cd-pal')
            b[288:304]=b'BOOT ROM'+bytes(8);b[496]=ord('U')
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
    def test_cdc_track_requires_unambiguous_sector_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            cue = pathlib.Path(tmp) / 'data.cue'
            track = cue.with_suffix('.bin')
            track.write_bytes(bytes(2352))
            for mode, index, supported in [('MODE1/2352', '00:00:00', True),
                                           ('MODE1/2352', '00:00:01', False),
                                           ('AUDIO', '00:00:00', False)]:
                cue.write_text(f'FILE "data.bin" BINARY\n  TRACK 01 {mode}\n    INDEX 01 {index}\n')
                disc = pipeline.inspect_disc(cue)
                self.assertEqual(pipeline.cdc_track(disc), [str(track.resolve())] if supported else [])

    def test_mega_cd_disc_boot_area(self):
        # Raw MODE1/2352 sectors; the header's IP ends at $1000 and SP spans $1000-$1800 (3 sectors).
        def sector(data):return b'\x00'+b'\xff'*10+b'\x00'+bytes(3)+b'\x01'+data+bytes(288)
        user=bytearray(4*2048);user[:14]=b'SEGADISCSYSTEM'
        user[0x30:0x38]=(0x800).to_bytes(4,'big')+(0x800).to_bytes(4,'big');user[0x40:0x48]=(0x1000).to_bytes(4,'big')+(0x800).to_bytes(4,'big')
        user[0x200:0x204]=bytes.fromhex('4e714e75');user[0x1000:0x1004]=b'MAIN'
        with tempfile.TemporaryDirectory() as tmp:
            track=pathlib.Path(tmp)/'data.bin'
            def disc(data):
                track.write_bytes(b''.join(sector(bytes(data[i:i+2048])) for i in range(0,len(data),2048)))
                return {'tracks':[{'path':str(track)}]}
            boot=pipeline.disc_boot_area(disc(user))
            self.assertEqual(boot,bytes(user[:3*2048]))
            self.assertEqual(boot[0x200:0x204],bytes.fromhex('4e714e75'))
            self.assertIsNone(pipeline.disc_boot_area(disc(bytes(4*2048))))  # no SEGADISCSYSTEM: nothing seeded
            track.write_bytes(bytes(2352));self.assertIsNone(pipeline.disc_boot_area({'tracks':[{'path':str(track)}]}))  # audio track
            bad=bytearray(user);bad[0x44:0x48]=(0x100000).to_bytes(4,'big')
            with self.assertRaisesRegex(ValueError,'outside the boot area'):pipeline.disc_boot_area(disc(bad))
            short=disc(user[:2*2048])
            with self.assertRaisesRegex(ValueError,'truncated'):pipeline.disc_boot_area(short)
    def test_word_ram_page_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);b=bytes(65536)
            p=d/('wram-030000-'+pipeline.sha(b)+'.bin');p.write_bytes(b);pipeline.validate_variants(d)
            p.rename(d/('wram-040000-'+pipeline.sha(b)+'.bin'))
            with self.assertRaisesRegex(ValueError,'Word RAM'):pipeline.validate_variants(d)
    def test_cartridge_save_board(self):
        b=bytearray(4096);b[256:260]=b'SEGA';b[4:8]=(512).to_bytes(4,'big')
        board=lambda:pipeline.cartridge_board(bytes(b),'md')
        self.assertEqual(board()['save'],None)
        for start,end,expected in [(0x200001,0x203fff,('lower',8192)),(0x200000,0x203ffe,('upper',8192)),(0x200000,0x20ffff,('word',65536))]:
            b[0x1b0:0x1bc]=b'RA\xf8\x20'+start.to_bytes(4,'big')+end.to_bytes(4,'big')
            s=board()['save'];self.assertEqual((s['type'],s['mode'],s['size'],s['address']),('sram',*expected,0x200000))
        b[0x1b4:0x1bc]=(0x200001).to_bytes(4,'big')+(0x200000).to_bytes(4,'big')
        self.assertEqual(board()['save'],None)  # odd start, even end decodes no RAM, as on the provider
        b[0x1b4:0x1bc]=(0x200000).to_bytes(4,'big')+(0x400000).to_bytes(4,'big')
        with self.assertRaisesRegex(ValueError,'invalid backup RAM'):board()
        b[0x150:0x15d]=b'Virtua Racing';b[0x1b0:0x1b2]=b'  '
        with self.assertRaisesRegex(ValueError,'SVP'):board()
        boards,rewired,offsets=pipeline.ares_boards('mega-drive.cpp')
        facts=[v for v in boards.values()]
        self.assertEqual(sum('eeprom' in v for v in facts),37);self.assertEqual(sum(v.get('board')=='REALTEC' for v in facts),4)
        self.assertIn(('GM MK-1563 -00',4*1024*1024),offsets)
        self.assertEqual(pipeline.board_descriptor({'save':{'type':'eeprom','chip':'X24C01','address':0x200000,'size':128,'rsda':7,'wsda':7,'wscl':6}}),'eeprom:X24C01:2097152:128:7:7:6')
        self.assertEqual(pipeline.ares_boards('mega-32x.cpp')[0]['7f7e1059671a99405e3782cd9b4e5d4025ee4bb122a89357b95b0fcac512f74f']['eeprom']['mode'],'M24C04')
    def test_32x_boot_copy_pages(self):
        spec=importlib.util.spec_from_file_location('sh2_codegen',root/'scripts/sh2_codegen.py');sh2=importlib.util.module_from_spec(spec);spec.loader.exec_module(sh2)
        rom=bytearray(0x20000);rom[0x3c0:0x3d0]=b'MARS CHECK MODE '
        rom[0x3d4:0x3e0]=(0x1000).to_bytes(4,'big')+(0xfff0).to_bytes(4,'big')+(0x20).to_bytes(4,'big')
        rom[0x1000:0x1020]=bytes(range(1,33))
        pages=sh2.boot_copy(bytes(rom))
        self.assertEqual([(k,b) for k,b,_ in pages],[('sdram',0),('sdram',0x10000)])
        self.assertEqual(pages[0][2][0xfff0:],bytes(range(1,17)));self.assertEqual(pages[1][2][:16],bytes(range(17,33)))
        for field,value in ((0x3dc,0x1f),(0x3d8,0x3fff0),(0x3dc,0)):
            bad=bytearray(rom);bad[field:field+4]=value.to_bytes(4,'big');self.assertEqual(sh2.boot_copy(bytes(bad)),[])
        self.assertEqual(sh2.boot_copy(bytes(0x20000)),[])
    def test_model2_bios_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'bios.bin';b=bytearray(131072)
            b[256:272]=b'SEGA MEGA DRIVE ';b[288:304]=b'CD2 BOOT ROM    ';b[496:499]=b'U 2';b[4:8]=(1024).to_bytes(4,'big');p.write_bytes(b)
            self.assertEqual(pipeline.inspect(p,'mega-cd2-ntsc-u')['region_header'],'U 2')
            with self.assertRaisesRegex(ValueError,'header region U'):pipeline.inspect(p,'mega-cd-ntsc-u')
            with self.assertRaisesRegex(ValueError,'header region J 2'):pipeline.inspect(p,'mega-cd2-ntsc-j')
            for system,firmware in ((b'SEGA MEGA DRIVE ',b'CDX BOOT ROM    '),(b'SEGA MEGA HOAX  ',b'CD2 BOOTLEG     ')):
                b[256:272]=system;b[288:304]=firmware;p.write_bytes(b)
                with self.assertRaisesRegex(ValueError,'revision|boot ROM header'):pipeline.inspect(p,'mega-cd2-ntsc-u')
            b[256:272]=b'SEGA MEGA DRIVE ';b[288:304]=b'CD2 BOOT ROM    ';b[496:499]=b'E 2';p.write_bytes(b)
            self.assertEqual(pipeline.inspect(p,'mega-cd2-pal')['region_header'],'E 2')
    def test_x24c02_uses_the_provider_24c02_protocol(self):
        board={'save':{'type':'eeprom','chip':'X24C02','address':0x200000,'size':256,'rsda':1,'wsda':0,'wscl':1}}
        self.assertEqual(pipeline.board_descriptor(board),'eeprom:M24C02:2097152:256:1:0:1')
        facts=pipeline.ares_boards('mega-drive.cpp')[0]['9ee77c144505a10940976bb48e32600c83d5910c737612868ff6088faf3eb7f4']
        self.assertEqual(facts['eeprom']['mode'],'X24C02')
if __name__=='__main__':unittest.main()
