"""Synthetic MODE1 track and original 68000 loaders for the offline CDC probe."""
import argparse
import hashlib
import pathlib
import struct
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def sector(lba, data):
    raw = bytearray(2352)
    raw[1:11] = b'\xff' * 10
    frame = lba + 150
    raw[12:16] = bytes(int(str(n), 16) for n in (frame // 4500, frame // 75 % 60, frame % 75, 1))
    raw[16:16 + len(data)] = data
    return raw


def media(directory, dest=0x31400, mode=3, change=False, handoff=None):
    # Upload the two sub BIOS vectors used by this fixture through bank 0.
    bios = bytearray(0x20000)
    struct.pack_into('>II', bios, 0, 0xfff000, 0x200)
    code = bytes.fromhex('13fc000000a12003 23fc4e754e7500025f10 23fc4e754e7500025f22 60fe')
    bios[512:512 + len(code)] = code
    (directory / 'bios').write_bytes(bios)
    boot = bytearray(4096)
    boot[:14] = b'SEGADISCSYSTEM'
    struct.pack_into('>II', boot, 0x30, 512, 512)
    struct.pack_into('>II', boot, 0x40, 2048, 2048)
    boot[512:514] = b'\x60\xfe'
    struct.pack_into('>I', boot, 2048 + 24, 32)
    struct.pack_into('>4H', boot, 2048 + 32, 16, 32, 16, 0)
    boot[2048 + 48:2048 + 50] = b'\x4e\x75'
    if handoff is not None:
        # Request the sub bank, issue a command and relocate a returned longword.
        ip = bytes.fromhex('13fc000200a12003 33fc000500a12010 23f90020000600ff3400 4ef900ff3400')
        boot[512:512 + len(ip)] = ip
        boot[2096:2106] = bytes.fromhex(f'13fc{handoff:04x}00ff8003 4e75')
    code = bytearray.fromhex(f'13fc{mode:04x}00ff8004')
    for lba in (2, 3):
        # ROMREADN descriptor, CDCSTAT, CDCREAD, CDCTRN, CDCACK. Enter at +6.
        word = lba == 3 and handoff is not None
        if word:
            dest = 0x80000
        param = 0x6500 + 8 * lba
        struct.pack_into('>II', boot, 2048 + param - 0x6000, lba, 1)
        code.extend(bytes.fromhex(f'207c{param:08x}'))
        for command in (0x20, 0x8a, 0x8b, 0x8c, 0x8d):
            if command == 0x8c:
                code.extend(bytes.fromhex(f'207c{dest:08x} 227c00007100'))
            code.extend(bytes.fromhex(f'303c{command:04x} 4eb85f22'))
        if word:
            code.extend(bytes.fromhex('13fc000100ff8003'))
        else:
            code.extend(bytes.fromhex(f'4eb9{dest + 6:08x}'))
    code.extend(bytes.fromhex('60fe'))
    boot[2112:2112 + len(code)] = code
    (directory / 'boot').write_bytes(boot)
    first = sector(2, bytes.fromhex('112233445566 7001 4e75'))
    second = sector(3, bytes.fromhex('112233445566 7002 4e75'))
    if change:
        second[23] ^= 1
    raw = sector(0, boot[:2048]) + sector(1, boot[2048:]) + first + second
    (directory / 'track').write_bytes(raw)
    return hashlib.sha256(second).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('generator', type=pathlib.Path)
    parser.add_argument('--machine', type=pathlib.Path, help='Optional executable prepared with CDC entries')
    parser.add_argument('--bios', type=pathlib.Path, help='Matching original BIOS for the stale-disc refusal')
    args = parser.parse_args()
    if bool(args.machine) != bool(args.bios):
        parser.error('Supply both --machine and --bios')
    generator = args.generator.resolve()
    with tempfile.TemporaryDirectory() as temp:
        directory = pathlib.Path(temp)
        (directory / 'empty').mkdir()

        def generate():
            run = subprocess.run([generator, 'bios', '.', 'empty', 'mega-cd-ntsc-u', 'none', 'boot', 'track'],
                                 cwd=directory, capture_output=True, text=True, timeout=120)
            assert run.returncode == 0, run.stderr[-1000:]
            return (directory / 'm68k.cpp').read_text()

        digest = media(directory)
        original = generate()

        def key(address, opcode):
            return str(((1 << 20 | address) << 16) | opcode) + 'ull,'

        assert digest in original
        assert all(key(0x31406, op) in original for op in (0x7001, 0x7002))
        assert key(0x11406, 0x7001) not in original  # same offset, wrong bank
        assert key(0x31400, 0x1122) not in original  # data preceding the entry
        changed = media(directory, change=True)
        fresh = generate()
        assert changed in fresh and digest not in fresh
        assert key(0x31406, 0x7003) in fresh and key(0x31406, 0x7002) not in fresh
        for kwargs in ({'dest': 0x7ff00}, {'mode': 2}):
            media(directory, **kwargs)
            rejected = generate()
            assert key(kwargs.get('dest', 0x31400) + 6, 0x7001) not in rejected
            assert digest not in rejected
        media(directory)
        with (directory / 'track').open('r+b') as track:
            track.truncate(3 * 2352)
        assert key(0x31406, 0x7002) not in generate()
        main_key = str((0x3400 << 16) | 0x7002) + 'ull,'
        media(directory, handoff=0)
        assert main_key in generate()
        media(directory, handoff=4)  # split mode has no linear sub buffer at $80000
        assert main_key not in generate()
        if args.machine:
            # Exercise direct mounting without letting the CLI regenerate a module.
            (directory / 'bad.bin').write_bytes(b''.join(sector(i, b'') for i in range(300)))
            cue = directory / 'bad.cue'
            cue.write_text('FILE "bad.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
            out = directory / 'runs' / 'mismatch'
            out.mkdir(parents=True)
            bad = subprocess.run([args.machine, args.bios, out, '--disc', cue, '--frames', '1',
                                  '--headless', '--state-dir', out / 'state'],
                                 capture_output=True, text=True, timeout=90)
            assert bad.returncode and 'CDC sector mismatch' in bad.stderr, bad.stderr
            assert not (out / 'session-result.json').exists()
        print('CDC overlay, data prefix, bank, changed byte, bounds, mode and truncation passed')


if __name__ == '__main__':
    main()
