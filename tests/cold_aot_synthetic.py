"""Cold static preparation, end to end, with synthetic original programs (no commercial code).

1. A cartridge copies a 68000 routine from ROM to main RAM, uploads a Z80 program behind the
   bus-request acknowledgement poll and runs both. The Z80 program writes its own idle loop
   into RAM before jumping to it. Prepared with --cold, it must run with no AOT stop.
2. Negative control: the same cartridge jumps to main RAM no constant path wrote; it must stop
   with AOT_MISS (exit 3), proving unknown code is never filled in.
"""
import os
import argparse, importlib.util, json, pathlib, shutil, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCAL = pathlib.Path(os.environ.get('MDN_DATA_DIR') or ROOT / '.local').resolve()
spec = importlib.util.spec_from_file_location('saves', ROOT / 'tests/cartridge_save_smoke.py')
saves = importlib.util.module_from_spec(spec)
spec.loader.exec_module(saves)
pipeline = saves.pipeline

# ld a,$18; ld ($0010),a; ld a,$fe; ld ($0011),a; jp $0010  -> writes and runs "jr $" at $0010
Z80 = bytes.fromhex('3e18321000' '3efe321100' 'c31000')
# addq.w #1,$ff8000; bra.s -8
ROUTINE = bytes.fromhex('527900ff8000' '60f8')


def program(target):
    a = saves.Asm(0x200)
    a.emit(0x207c); a.long(0x400)                      # movea.l #routine,a0
    a.emit(0x227c); a.long(0xff0000)                   # movea.l #$ff0000,a1
    a.emit(0x303c, len(ROUTINE) // 2 - 1)              # move.w #words-1,d0
    a.mark('copy'); a.emit(0x32d8); a.dbra(0, 'copy')  # move.w (a0)+,(a1)+
    a.emit(0x33fc, 0x100); a.long(0xa11100)            # request the Z80 bus
    a.emit(0x33fc, 0x100); a.long(0xa11200)            # release Z80 reset
    a.mark('poll'); a.emit(0x0839, 0); a.long(0xa11100); a.emit(0x6600 | 0xf6)  # btst #0; bne.s poll
    a.emit(0x207c); a.long(0x500)
    a.emit(0x227c); a.long(0xa00000)
    a.emit(0x303c, len(Z80) - 1)
    a.mark('upload'); a.emit(0x12d8); a.dbra(0, 'upload')  # move.b (a0)+,(a1)+
    a.emit(0x33fc, 0); a.long(0xa11200)                # reset the Z80
    a.emit(0x33fc, 0x100); a.long(0xa11200)            # start it
    a.emit(0x33fc, 0); a.long(0xa11100)                # release its bus
    a.jmp(target)
    return [(0x200, a.assemble()), (0x400, ROUTINE), (0x500, Z80)]


def run(machine, rom, out, frames=120):
    r = subprocess.run([str(machine), str(rom), str(out), '--headless', '--frames', str(frames)],
                       capture_output=True, text=True, timeout=120)
    result = out / 'session-result.json'
    return r, json.loads(result.read_text()) if result.exists() else None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build', type=pathlib.Path, default=ROOT / 'build')
    a = p.parse_args()
    scratch = LOCAL / 'validation'
    scratch.mkdir(parents=True, exist_ok=True)
    report = {}
    with tempfile.TemporaryDirectory(prefix='cold-aot-', dir=scratch) as tmp:
        tmp = pathlib.Path(tmp)
        for name, target, expected in [('ram-and-z80', 0xff0000, 0), ('unwritten-ram', 0xff0100, 3)]:
            rom = tmp / (name + '.md')
            rom.write_bytes(saves.cartridge(128 * 1024, program(target), title='MDN COLD AOT FIXTURE'))
            prepared, receipt, machine = pipeline.preparation(rom, a.build, cold=True)
            analysis = receipt['static_analysis']
            assert receipt['key']['cold'] and analysis['complete'] is False, receipt['key']
            out = tmp / (name + '-out')
            out.mkdir()
            r, stats = run(machine, rom, out)
            assert r.returncode == expected, (name, r.returncode, r.stdout[-1500:], r.stderr[-1500:])
            if expected == 0:
                assert stats['m68k_native'] > 0 and stats['z80_native'] > 0 and stats['m68k_pc'] >= 0xfefff8, stats  # reported pc lags a taken branch
            else:
                assert 'AOT' in r.stdout + r.stderr or stats is None or stats['blocked'], r.stderr
            report[name] = {'exit': r.returncode, 'static_analysis': analysis,
                            'm68k_native': stats and stats['m68k_native'], 'z80_native': stats and stats['z80_native']}
            shutil.rmtree(prepared)
            discovery = LOCAL / 'discovery' / receipt['content']['sha256']
            if discovery.is_dir():
                shutil.rmtree(discovery)  # fixture-only captures from the negative control
    print(json.dumps(report))


if __name__ == '__main__':
    main()
