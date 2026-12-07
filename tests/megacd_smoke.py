"""Original USA 1.10 BIOS UI, format and persistent memory; user firmware required."""
import argparse, hashlib, json, pathlib, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIOS_SHA256 = '807384678ef259494d943eddb6954dfc7069693d0dde0c424e2028488d88e81a'
FRAMES = {
    'boot': '727b48cbd50bb11369f43d3d63283447ea65f142d78dc6b37ccfe9c292342c48',
    'player': '2cd9acbaedf9fffc363c1d3f4775bffb99ca951eaa743dadb0da2cde8e036ca5',
    'format': 'c9ba400578e34f58222fba328a7b73683a81e0bdd49b61ca0ba200ba24e7e4d1',
    'reload': '51e428b0fd9b7f579902353a8346c69ce615ece383ba9a40012b473f277c3a5b',
}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('machine', type=pathlib.Path)
    parser.add_argument('bios', type=pathlib.Path)
    parser.add_argument('--disc', type=pathlib.Path, help='Optional original Sonic CD USA CUE for CD-DA validation')
    args = parser.parse_args()
    machine, bios = args.machine.resolve(), args.bios.resolve()
    assert digest(bios) == BIOS_SHA256, 'This UI regression requires the original USA 1.10 revision'
    scratch = ROOT / '.local/validation'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='megacd-smoke-', dir=scratch) as temporary:
        directory = pathlib.Path(temporary).resolve()
        assert directory.parent == scratch.resolve()
        state = directory / 'state'
        results = {}
        def run(name, frames, recording='', disc=None):
            out = directory / name
            out.mkdir()
            inputs = out / 'buttons.input'
            inputs.write_text(recording)
            command = [str(machine), str(bios), str(out), '--headless', '--frames', str(frames),
                       '--state-dir', str(state), '--input-script', str(inputs)]
            if disc: command += ['--disc', str(disc.resolve())]
            process = subprocess.run(command,
                                     capture_output=True, text=True, timeout=120)
            assert process.returncode == 0, process.stdout + process.stderr
            stats = json.loads((out / 'session-result.json').read_text())
            assert not stats['blocked'] and stats['frames'] == frames, stats
            assert all(stats[key] > 0 for key in ['m68k_native', 'sub68k_native', 'z80_native']), stats
            if not disc: assert stats['pcm_nonzero'] > 0, stats
            results[name] = {'stats': stats, 'frame_sha256': digest(out / 'last-frame.ppm')}
            if name in FRAMES: assert results[name]['frame_sha256'] == FRAMES[name], results[name]
            return stats
        boot = run('boot', 900)
        erased = hashlib.sha256(bytes([255]) * 8192).hexdigest()
        assert boot['backup_loaded_sha256'] == boot['backup_sha256'] == erased
        run('player', 900, '500 505 Start\n')
        memory = '500 505 Start\n600 605 Down\n650 655 A\n'
        formatted = run('format', 1150, memory + '750 755 A\n800 805 Up\n850 855 A\n900 905 Left\n950 955 A\n')
        backup = state / 'backup.ram'
        assert backup.stat().st_size == 8192
        assert b'SEGA_CD_ROM' in backup.read_bytes(), 'Original BIOS did not initialize memory'
        assert formatted['backup_sha256'] != erased and digest(backup) == formatted['backup_sha256']
        reloaded = run('reload', 900, memory)
        assert reloaded['backup_loaded_sha256'] == reloaded['backup_sha256'] == formatted['backup_sha256']
        if args.disc:
            import importlib.util
            spec = importlib.util.spec_from_file_location('pipeline', ROOT / 'scripts/megadrive.py')
            pipeline = importlib.util.module_from_spec(spec); spec.loader.exec_module(pipeline)
            original_disc = pipeline.inspect_disc(args.disc)
            audio = run('cdda', 600, '150 155 A\n200 205 Up\n220 225 Left\n240 245 Left\n260 265 Left\n280 285 Left\n300 305 A\n350 355 Right\n370 375 Right\n390 395 Right\n410 415 Right\n430 435 A\n', args.disc)
            assert audio['cdda_nonzero'] > 10000, audio
            assert pipeline.inspect_disc(args.disc) == original_disc, 'Original disc changed'
        changed = directory / 'changed.bin'
        data = bytearray(bios.read_bytes()); data[-1] ^= 1; changed.write_bytes(data)
        negative = subprocess.run([str(machine), str(changed), str(directory), '--headless', '--frames', '1'],
                                  capture_output=True, text=True, timeout=10)
        assert negative.returncode == 1 and 'ROM hash differs' in negative.stderr
        malformed = directory / 'malformed.input'
        malformed.write_text('500 505')
        negative = subprocess.run([str(machine), str(bios), str(directory), '--headless', '--frames', '1',
                                   '--input-script', str(malformed)], capture_output=True, text=True, timeout=10)
        assert negative.returncode == 1 and 'Malformed controller input' in negative.stderr
        corrupt = directory / 'corrupt-state'; corrupt.mkdir()
        invalid = corrupt / 'backup.ram'; invalid.write_bytes(bytes(8191)); original = digest(invalid)
        negative = subprocess.run([str(machine), str(bios), str(directory), '--headless', '--frames', '1',
                                   '--state-dir', str(corrupt)], capture_output=True, text=True, timeout=10)
        assert negative.returncode == 1 and 'exactly 8192 bytes' in negative.stderr and digest(invalid) == original
        assert digest(bios) == BIOS_SHA256, 'Original firmware changed'
        print(json.dumps(results))

if __name__ == '__main__':
    main()
