"""Controller ports 1 and 2 end to end, with a synthetic original program (no commercial code).

The cartridge drives TH on both ports and stores each port's TH-high and TH-low data bytes in
SRAM, so the persisted save shows what the original 68000 program read. Recorded inputs must
reach only their own port ("P2.<button>" for port 2), a three-button pad must identify itself on
port 2 (TH-low bits 2-3 clear), and --pad2 none must read as an empty port.
"""
import argparse, importlib.util, json, pathlib, shutil, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('saves', ROOT / 'tests/cartridge_save_smoke.py')
saves = importlib.util.module_from_spec(spec)
spec.loader.exec_module(saves)
pipeline = saves.pipeline


def program():
    a = saves.Asm(0x200)
    a.move_b_imm_abs(1, 0xa130f1)                  # SRAM enabled and writable
    a.move_b_imm_abs(0x40, 0xa10009)               # port 1 TH is an output
    a.move_b_imm_abs(0x40, 0xa1000b)               # port 2 TH is an output
    a.mark('loop')
    for level, slot in ((0x40, 0), (0x00, 4)):     # TH high: U D L R B C; TH low: U D 0 0 A Start
        a.move_b_imm_abs(level, 0xa10003)
        a.move_b_imm_abs(level, 0xa10005)
        a.move_b_abs_d(0xa10003, 0); a.move_b_d_abs(0, 0x200001 + slot)
        a.move_b_abs_d(0xa10005, 0); a.move_b_d_abs(0, 0x200003 + slot)
    a.bra('loop')
    return [(0x200, a.assemble())]


def session(machine, rom, prepared, state, recording, *extra):
    inputs = state.parent / (state.name + '.input')
    inputs.write_text(recording)
    r = subprocess.run([str(machine), str(rom), str(prepared), '--headless', '--frames', '120',
                        '--state-dir', str(state), '--input-script', str(inputs), *extra],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    data = (state / 'save.ram').read_bytes()
    # port 1 TH-high, port 2 TH-high, port 1 TH-low, port 2 TH-low (6 data lines each)
    return [data[0] & 0x3f, data[1] & 0x3f, data[2] & 0x3f, data[3] & 0x3f]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build', type=pathlib.Path, default=ROOT / 'build')
    a = p.parse_args()
    scratch = ROOT / '.local/validation'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='controller-ports-', dir=scratch) as tmp:
        tmp = pathlib.Path(tmp)
        rom = tmp / 'ports.md'
        rom.write_bytes(saves.cartridge(128 * 1024, program(), sram=(0x200001, 0x203fff),
                                        title='MDN CONTROLLER FIXTURE'))
        prepared, receipt, machine = pipeline.preparation(rom, a.build)
        idle = session(machine, rom, prepared, tmp / 'idle', '')
        p2 = session(machine, rom, prepared, tmp / 'p2', '0 1000 P2.B\n0 1000 P2.Start\n0 1000 P2.Left\n')
        p1 = session(machine, rom, prepared, tmp / 'p1', '0 1000 B\n0 1000 Start\n')
        empty = session(machine, rom, prepared, tmp / 'empty', '0 1000 P2.B\n', '--pad2', 'none')
        assert idle == [0x3f, 0x3f, 0x33, 0x33], idle               # two idle three-button pads
        assert p2 == [0x3f, 0x3f & ~0x10 & ~0x04, 0x33, 0x33 & ~0x20], p2  # B, Left; Start
        assert p1 == [0x3f & ~0x10, 0x3f, 0x33 & ~0x20, 0x33], p1
        assert empty[1] == 0x3f and empty[3] == 0x3f and empty[0] == 0x3f, empty  # no pad: lines float high
        bad = tmp / 'bad.input'
        bad.write_text('0 10 P2.Reset\n')
        r = subprocess.run([str(machine), str(rom), str(prepared), '--headless', '--frames', '1',
                            '--input-script', str(bad)], capture_output=True, text=True, timeout=60)
        assert r.returncode == 1 and 'Invalid recorded controller input' in r.stderr, r.stderr
        shutil.rmtree(prepared)
        d = ROOT / '.local/discovery' / receipt['content']['sha256']
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    print(json.dumps({'idle': idle, 'p2': p2, 'p1': p1, 'pad2_none': empty, 'p2_reset_refused': True}))


if __name__ == '__main__':
    main()
