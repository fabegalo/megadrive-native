"""Synthetic launcher test content: header-only cartridges, a one-track disc and
stand-ins shaped like boot ROMs. None of it is console software; it only
exercises identification."""
import json
import locale
import shutil
import sys
from pathlib import Path


def header(size, system, title, region, reset_pc=0x200):
    data = bytearray(size)
    data[0:4] = (0xFFFE00).to_bytes(4, 'big')
    data[4:8] = reset_pc.to_bytes(4, 'big')
    data[0x100:0x110] = system.ljust(16).encode('ascii')
    data[0x120:0x150] = title.ljust(48).encode('ascii')
    data[0x150:0x180] = title.ljust(48).encode('ascii')
    data[0x1F0:0x200] = region.ljust(16).encode('ascii')
    return data


def cartridge(size, system, title):
    data = header(size, system, title, 'U')
    data[0x200:0x202] = b'\x60\xfe'  # BRA.S to itself
    checksum = sum(int.from_bytes(data[i:i + 2], 'big') for i in range(512, size, 2)) & 0xFFFF
    data[0x18E:0x190] = checksum.to_bytes(2, 'big')
    return bytes(data)


def boot_rom(size):
    data = bytearray((i * 7 + 3) & 0xFF for i in range(size))
    if size > 256:
        data[0:4] = (0x100).to_bytes(4, 'big')
    return bytes(data)


# A saved language other than the system's shows whether the window applies it at start.
def settings(root):
    language = 'en' if (locale.getlocale()[0] or '').lower().startswith(('pt', 'portuguese')) else 'pt-BR'
    (root / 'data').mkdir(parents=True)
    (root / 'data/settings.json').write_text(json.dumps({'schema': 1, 'language': language}), encoding='utf-8')


if __name__ == '__main__':
    root = Path(sys.argv[1])
    shutil.rmtree(root, ignore_errors=True)
    settings(root)
    content = root / 'content'
    roms, bios, disc = content / 'roms', content / 'bios' / '32x', content / 'discs' / 'Launcher Disc Test'
    for folder in (roms, bios, disc, content / 'bios' / 'mega-cd'):
        folder.mkdir(parents=True)
    (roms / 'Launcher Test (USA).md').write_bytes(cartridge(1024, 'SEGA MEGA DRIVE', 'LAUNCHER TEST'))
    sram = bytearray(cartridge(1024, 'SEGA MEGA DRIVE', 'LAUNCHER SRAM TEST'))
    sram[0x1B0:0x1BC] = b'RA' + bytes([0xF8, 0x20]) + (0x200001).to_bytes(4, 'big') + (0x203FFF).to_bytes(4, 'big')
    (roms / 'Launcher SRAM Test (USA).md').write_bytes(bytes(sram))
    (roms / 'Launcher 32X Test (USA).32x').write_bytes(cartridge(1024, 'SEGA 32X', 'LAUNCHER 32X TEST'))
    (roms / 'Broken (USA).bin').write_bytes(bytes(777))
    (roms / 'notes.txt').write_text('ignored by folder scans\n')
    for name, size in (('vector.bin', 256), ('master.bin', 2048), ('slave.bin', 1024)):
        (bios / name).write_bytes(boot_rom(size))
    rom = header(128 * 1024, 'SEGA', 'LAUNCHER BOOT ROM', 'E')
    rom[0x120:0x130] = b'LAUNCHER BOOT ROM'[:16]
    (content / 'bios' / 'mega-cd' / 'Launcher BIOS (Europe).bin').write_bytes(bytes(rom))
    sector = bytearray(2352)
    sector[0:12] = b'\x00' + b'\xff' * 10 + b'\x00'
    sector[16:16 + 512] = header(512, 'SEGADISCSYSTEM', 'LAUNCHER DISC TEST', 'U')
    sector[16:32] = b'SEGADISCSYSTEM  '
    (disc / 'track01.bin').write_bytes(bytes(sector))
    (disc / 'Launcher Disc Test (USA).cue').write_text('FILE "track01.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
    print('fixtures:', content)
