"""probe.py reports the importers' view of each file and never modifies it."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

content = Path(sys.argv[1])
probe = Path(__file__).resolve().parents[1] / 'probe.py'
files = sorted(p for p in content.rglob('*') if p.is_file())
before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
output = subprocess.run([sys.executable, str(probe)] + [str(p) for p in files] + [str(content / 'missing.md')],
                        check=True, capture_output=True, text=True, encoding='utf-8').stdout
records = {Path(r['path']).name: r for r in map(json.loads, output.splitlines())}

cart = records['Launcher Test (USA).md']
assert cart['ok'] and cart['kind'] == 'game' and cart['system'] == 'megadrive' and cart['status'] == 'ready', cart
assert cart['title'] == 'Launcher Test' and cart['headerTitle'] == 'LAUNCHER TEST' and cart['region'] == 'NTSC-U', cart
assert {'label': 'Header checksum', 'value': 'Matches'} in cart['details'], cart
assert {'label': 'Save memory', 'value': 'None'} in cart['details'], cart
sram = records['Launcher SRAM Test (USA).md']
assert sram['ok'] and 'Save RAM' in sram['badges'], sram
for row in ({'label': 'Save memory', 'value': 'Battery-backed SRAM'}, {'label': 'SRAM lanes', 'value': 'Odd bytes'},
            {'label': 'Save capacity', 'value': '8 KiB'}, {'label': 'Board identified by', 'value': 'SEGA header'}):
    assert row in sram['details'], (row, sram)
x32 = records['Launcher 32X Test (USA).32x']
assert x32['ok'] and x32['system'] == '32x' and x32['badges'][0] == '32X', x32
disc = records['Launcher Disc Test (USA).cue']
assert disc['ok'] and disc['system'] == 'mega-cd' and disc['headerTitle'] == 'LAUNCHER DISC TEST', disc
assert records['track01.bin'] == {'path': str(content / 'discs' / 'Launcher Disc Test' / 'track01.bin'),
                                  'skip': True, 'ok': True}, records['track01.bin']
roles = {records[n]['role'] for n in ('vector.bin', 'master.bin', 'slave.bin') if records[n]['status'] == 'ready'}
assert roles == {'32x-vector', '32x-master', '32x-slave'}, roles
bios = records['Launcher BIOS (Europe).bin']
assert bios['ok'] and bios['role'] == 'mega-cd-bios' and bios['status'] == 'ready' and bios['region'] == 'PAL', bios
assert not records['Broken (USA).bin']['ok'] and not records['notes.txt']['ok'] and not records['missing.md']['ok']
assert before == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}, 'probe modified its input'
print('probe: passed')
