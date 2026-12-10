"""Read-only identification for the desktop launcher.

Each path goes through the project's own importers (scripts/megadrive.py:
inspect, inspect_disc); one JSON object is printed per line. Nothing is written
and nothing is executed: metadata describes the file, it is not compatibility
evidence.
"""
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from megadrive import inspect, inspect_disc  # noqa: E402  (the importers the CLI uses)

BIOS_BYTES = 128 * 1024
BOOT_ROMS = {256: ('32x-vector', '32X vector ROM'), 2048: ('32x-master', '32X master SH-2 ROM'),
             1024: ('32x-slave', '32X slave SH-2 ROM')}
REGIONS = (('U', 4, 'NTSC-U', 'USA'), ('J', 1, 'NTSC-J', 'Japan'), ('E', 8, 'PAL', 'Europe'))
MEGA_CD_PROFILES = {'NTSC-U': 'mega-cd-ntsc-u', 'NTSC-J': 'mega-cd-ntsc-j', 'PAL': 'mega-cd-pal'}


def size_text(n):
    if n >= 1024 * 1024 and n % (1024 * 1024) == 0:
        return f'{n // (1024 * 1024)} MiB'
    if n >= 1024 * 1024:
        return f'{n / (1024 * 1024):.1f} MiB'
    if n >= 1024:
        return f'{n / 1024:.1f}'.rstrip('0').rstrip('.') + ' KiB'
    return f'{n} bytes'


def display_title(path):
    """File name without dump tags: 'Game (USA) (Rev A)' -> 'Game'."""
    title = re.sub(r'\s*[\(\[][^\)\]]*[\)\]]', '', path.stem).strip()
    return title or path.stem


def text(data, start, end):
    """Header text; Japanese headers use full-width Shift JIS."""
    return ' '.join(unicodedata.normalize('NFKC', data[start:end].decode('shift_jis', 'replace')).split())


def regions(chars):
    """Header region field: letters (JUE) or one hexadecimal bit mask."""
    chars = chars.strip()
    if len(chars) == 1 and chars in '0123456789ABCDF':
        found = [r for r in REGIONS if int(chars, 16) & r[1]]
    else:
        found = [r for r in REGIONS if r[0] in chars]
    return found


def region_fields(chars):
    found = regions(chars)
    return (found[0][2] if found else ''), (' · '.join(r[3] for r in found) or chars or '—')


def disc_track(path):
    """A .bin listed by a CUE sheet next to it belongs to that disc."""
    if path.suffix.lower() != '.bin':
        return False
    for cue in path.parent.glob('*.cue'):
        try:
            if cue.stat().st_size > 1024 * 1024:
                continue
            names = re.findall(r'^\s*FILE\s+"([^"]+)"', cue.read_text(encoding='utf-8-sig', errors='replace'), re.M | re.I)
        except OSError:
            continue
        if any(name.lower() == path.name.lower() for name in names):
            return True
    return False


def boot_rom(path, data):
    role, title = BOOT_ROMS[len(data)]
    if len(set(data)) < 2:
        raise ValueError('Invalid blank 32X boot ROM')
    if role != '32x-vector':
        pc = int.from_bytes(data[:4], 'big')
        if pc % 2 or pc < 8 or pc >= len(data):
            raise ValueError('Invalid 32X boot ROM reset vector or byte order')
    digest = hashlib.sha256(data).hexdigest()
    return dict(kind='firmware', role=role, system='32x', title=title, status='ready', sha256=digest,
                details=[dict(label='Size', value=size_text(len(data))),
                         dict(label='Folder', value=str(path.parent)),
                         dict(label='SHA-256', value=digest, mono=True)])


def mega_cd_bios(path, data):
    region, region_names = region_fields(text(data, 496, 512))
    digest = hashlib.sha256(data).hexdigest()
    record = dict(kind='firmware', role='mega-cd-bios', system='mega-cd', title='Mega-CD BIOS',
                  headerTitle=text(data, 288, 336), region=region, sha256=digest, status='ready',
                  details=[dict(label='Firmware header', value=text(data, 288, 384) or '—'),
                           dict(label='Region', value=region_names),
                           dict(label='Size', value=size_text(len(data))),
                           dict(label='SHA-256', value=digest, mono=True)])
    try:
        profile = MEGA_CD_PROFILES.get(region, 'mega-cd-ntsc-u')
        if text(data, 496, 512).endswith('2'):  # Model 2 header region ("U 2"): its own profile
            profile = profile.replace('mega-cd-', 'mega-cd2-')
        inspect(path, profile)
    except ValueError as error:
        if ('header region' in str(error) or 'revision' in str(error)) and region in MEGA_CD_PROFILES:  # e.g. CDX
            record.update(status='unsupported', reason=dict(code='bios-revision', arg=text(data, 288, 320)))
        elif 'header region' in str(error):
            record.update(status='unsupported', reason=dict(code='bios-region', arg=region_names))
        else:  # another system ROM (Wondermega, X'Eye...) the CLI does not accept as a Mega-CD BIOS
            record.update(status='unsupported', reason=dict(code='bios-model', arg=text(data, 288, 320)))
    return record


def cartridge(path, data):
    is_32x = b'32X' in data[256:272]
    info = inspect(path, '32x-ntsc-u' if is_32x else 'md-ntsc-u-no-tmss')
    system, label = ('32x', '32X') if is_32x else ('megadrive', 'Mega Drive')
    region, region_names = region_fields(info['region_header'])
    title = text(data, 336, 384) or text(data, 288, 336)
    save = info['board']['save']
    badges = [label] + ([{'sram': 'Save RAM', 'eeprom': 'EEPROM'}[save['type']]] if save else [])
    details = [
        dict(label='Header title', value=title or '—'),
        dict(label='Domestic title', value=text(data, 288, 336) or '—'),
        dict(label='System', value=info['header_system'] or '—'),
        dict(label='Region', value=f"{region_names} (header {info['region_header']})" if info['region_header'] else '—'),
        dict(label='Product code', value=text(data, 384, 398) or '—'),
        dict(label='ROM size', value=size_text(info['size'])),
        *save_rows(info['board']),
        dict(label='RESET vector', value=f"${info['reset_pc']:06X}", mono=True),
        dict(label='Header checksum', value='Matches' if info['checksum_matches']
             else 'Differs from the ROM (the file is left unchanged)'),
        dict(label='ROM SHA-256', value=info['sha256'], mono=True),
    ]
    return dict(kind='game', system=system, title=display_title(path), headerTitle=title, region=region,
                status='ready', sha256=info['sha256'], badges=badges, details=details)


def save_rows(board):
    """Board save memory as identified by the CLI (SEGA header or provider board catalogue)."""
    save = board['save']
    if not save:
        return [dict(label='Save memory', value='None')]
    if save['type'] == 'eeprom':
        rows = [dict(label='Save memory', value='Serial EEPROM'), dict(label='EEPROM chip', value=save['chip'], mono=True)]
    else:
        lanes = {'upper': 'Even bytes', 'lower': 'Odd bytes', 'word': '16-bit words'}[save['mode']]
        rows = [dict(label='Save memory', value='Battery-backed SRAM'), dict(label='SRAM lanes', value=lanes),
                dict(label='SRAM address', value=f"${save['address']:06X}", mono=True)]
    return rows + [dict(label='Save capacity', value=size_text(save['size'])),
                   dict(label='Board identified by', value='SEGA header' if board['source'] == 'header' else 'Provider board catalogue')]


def disc(path):
    info = inspect_disc(path)
    tracks = info['tracks']
    with open(tracks[0]['path'], 'rb') as f:
        first = f.read(2352)
    data = first[16:] if first[:12] == b'\x00' + b'\xff' * 10 + b'\x00' else first
    header = data[:16].startswith(b'SEGADISCSYSTEM')
    title = (text(data, 336, 384) or text(data, 288, 336)) if header else ''
    region, region_names = region_fields(text(data, 496, 512)) if header else ('', '—')
    total = sum(t['size'] for t in tracks)
    details = [
        dict(label='Header title', value=title or '—'),
        dict(label='Region', value=region_names),
        dict(label='Tracks', value=f"{len(tracks)} raw BINARY track(s), {size_text(total)}"),
        dict(label='Disc identity', value=info['sha256'], mono=True),
        dict(label='CUE SHA-256', value=info['cue_sha256'], mono=True),
    ]
    return dict(kind='game', system='mega-cd', title=display_title(path), headerTitle=title, region=region,
                status='ready', sha256=info['sha256'], badges=['Mega-CD', f"{len(tracks)} track{'s' if len(tracks) > 1 else ''}"], details=details)


def probe(name):
    path = Path(name)
    record = dict(path=name)
    try:
        path = path.resolve(strict=True)
        if not path.is_file():
            raise ValueError('not a file')
        if path.suffix.lower() == '.cue':
            record.update(disc(path))
        elif disc_track(path):
            record.update(skip=True)
        else:
            size = path.stat().st_size
            data = path.read_bytes() if size <= 8 * 1024 * 1024 else b''
            if size in BOOT_ROMS and path.suffix.lower() not in ('.md', '.gen', '.32x'):
                record.update(boot_rom(path, data))
            elif size == BIOS_BYTES and data[256:260] == b'SEGA' and re.search(rb'BOOT ?ROM|BOOTLEG', data[288:384]):
                record.update(mega_cd_bios(path, data))
            else:
                record.update(cartridge(path, data))
        record['ok'] = True
    except (OSError, ValueError, KeyError, IndexError, UnicodeDecodeError) as error:
        record.update(ok=False, error=str(error))
    return record


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for argument in sys.argv[1:]:
        print(json.dumps(probe(argument), ensure_ascii=False), flush=True)
