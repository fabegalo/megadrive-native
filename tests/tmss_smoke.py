"""TMSS boot path with a synthetic boot ROM written for this test (no Sega code).

The 2 KiB fixture unlocks the VDP ('SEGA' at $A14000), copies a stub to main RAM and runs it;
the stub maps the cartridge in ($A14101) and jumps to the cartridge's reset vector. The first
session stops at the unprepared RAM stub; after offline preparation of that captured program,
the cartridge routine must run natively. Negative controls: a TMSS profile without the ROM is
refused, and a machine started with another TMSS ROM stops before execution.
"""
import argparse, importlib.util, json, pathlib, shutil, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('saves', ROOT / 'tests/cartridge_save_smoke.py')
saves = importlib.util.module_from_spec(spec)
spec.loader.exec_module(saves)
pipeline = saves.pipeline


def boot_rom():
    rom = bytearray(2048)
    rom[0:8] = (0x00fffe00).to_bytes(4, 'big') + (0x100).to_bytes(4, 'big')
    stub = bytes.fromhex('13fc000100a14101' '207900000004' '4ed0')  # map cartridge, jmp ($4)
    code = bytes.fromhex('23fc5345474100a14000'                    # move.l #'SEGA',$a14000
                         '207c00000200' '227c00ff0000'             # movea.l #stub,a0 / #$ff0000,a1
                         f'303c{len(stub) // 2 - 1:04x}'           # move.w #words-1,d0
                         '32d8' '51c8fffc'                         # copy: move.w (a0)+,(a1)+ / dbf
                         '4ef900ff0000')                           # jmp $ff0000
    rom[0x100:0x100 + len(code)] = code
    rom[0x200:0x200 + len(stub)] = stub
    return bytes(rom)


def run(machine, rom, prepared, tmss, frames=120):
    r = subprocess.run([str(machine), str(rom), str(prepared), '--headless', '--frames', str(frames),
                        '--firmware-tmss', str(tmss)], capture_output=True, text=True, timeout=120)
    result = prepared / 'session-result.json'
    return r, (json.loads(result.read_text()) if result.exists() else None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build', type=pathlib.Path, default=ROOT / 'build')
    a = p.parse_args()
    scratch = ROOT / '.local/validation'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='tmss-', dir=scratch) as tmp:
        tmp = pathlib.Path(tmp)
        tmss = tmp / 'tmss-fixture.bin'
        tmss.write_bytes(boot_rom())
        rom = tmp / 'tmss-cartridge.md'
        rom.write_bytes(saves.cartridge(128 * 1024, [(0x200, bytes.fromhex('527900ff8000' '60f8'))],
                                        title='MDN TMSS FIXTURE'))
        try:
            pipeline.preparation(rom, a.build, 'md-ntsc-u-tmss')
            raise AssertionError('A TMSS profile prepared without its boot ROM')
        except ValueError as error:
            assert 'TMSS' in str(error), error
        firmware = pipeline.inspect_tmss(tmss)
        discovery = ROOT / '.local/discovery' / pipeline.sha(rom.read_bytes())
        try:
            prepared, receipt, machine = pipeline.preparation(rom, a.build, 'md-ntsc-u-tmss', tmss=firmware)
            r, first = run(machine, rom, prepared, tmss)
            assert r.returncode == 3 and 'AOT_MISS cpu=68000 pc=0xff0000' in r.stdout + r.stderr, r.stderr[-1500:]
            prepared, receipt, machine = pipeline.preparation(rom, a.build, 'md-ntsc-u-tmss', tmss=firmware)
            assert receipt['key']['tmss']['sha256'] == firmware['sha256']
            r, stats = run(machine, rom, prepared, tmss)
            assert r.returncode == 0 and not stats['blocked'], r.stdout[-1500:] + r.stderr[-1500:]
            assert 0x1fe <= stats['m68k_pc'] < 0x208 and stats['m68k_native'] > 0, stats  # cartridge routine
            other = tmp / 'other-tmss.bin'
            other.write_bytes(boot_rom()[:-1] + b'\x01')
            r, _ = run(machine, rom, prepared, other, 1)
            assert r.returncode == 1 and 'TMSS ROM hash differs' in r.stderr, r.stderr
            assert tmss.read_bytes() == boot_rom(), 'TMSS fixture changed'
            print(json.dumps({'m68k_pc': stats['m68k_pc'], 'm68k_native': stats['m68k_native'],
                              'tmss_sha256': firmware['sha256']}))
        finally:
            if discovery.is_dir():
                shutil.rmtree(discovery)  # fixture-only captures


if __name__ == '__main__':
    main()
