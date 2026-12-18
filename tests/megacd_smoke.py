"""Original Mega-CD BIOS UI, format and persistent memory; user firmware required."""
import os
import argparse, hashlib, json, pathlib, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCAL = pathlib.Path(os.environ.get('MDN_DATA_DIR') or ROOT / '.local').resolve()
USA_110 = '807384678ef259494d943eddb6954dfc7069693d0dde0c424e2028488d88e81a'
# Qualified original revisions; each reaches the BIOS's own menus through recorded controller events.
QUALIFIED = {
    USA_110: dict(
        name='USA Model 1 1.10', boot=900, player=(900, '500 505 Start\n'),
        memory='500 505 Start\n600 605 Down\n650 655 A\n', reload=900,
        format=(1150, '750 755 A\n800 805 Up\n850 855 A\n900 905 Left\n950 955 A\n'),
        frames={
            'boot': '727b48cbd50bb11369f43d3d63283447ea65f142d78dc6b37ccfe9c292342c48',
            'player': '2cd9acbaedf9fffc363c1d3f4775bffb99ca951eaa743dadb0da2cde8e036ca5',
            'format': 'c9ba400578e34f58222fba328a7b73683a81e0bdd49b61ca0ba200ba24e7e4d1',
            'reload': '51e428b0fd9b7f579902353a8346c69ce615ece383ba9a40012b473f277c3a5b',
        }),
    '923eb9da740f98ab1572085e3d351e2c0982df0906b0b99efb68a9997c94cf8f': dict(
        name='Japan Model 1 1.00p', boot=900, player=(900, '500 505 Start\n'),
        memory='500 505 Start\n600 605 Down\n650 655 A\n', reload=1050,
        format=(1000, '750 755 A\n800 805 A\n850 855 Left\n900 905 A\n'),
        frames={
            'boot': '0d0b694e6381ad94cd2c922179fe0737c74ab9dab236dbd8bab30178f8a575e9',
            'player': 'a149c8ead5aa893dcb4c06c551e34ccc058fed82371fef4a83162c1e1133a95b',
            'format': '8837d2bdd7779979b32c0df14463d0c44c32f618eb578e66aa16d049c225e5cb',
            'reload': 'fd214ae9e69ab5c67ee9742b395b07965c2e6f58151073bd20d241cc9b8ece78',
        }),
    '16735df92fcc1d0fc6a1eced244867e95281c5006340926082b74e363e073dc4': dict(
        name='Europe Model 1 1.00 (50 Hz)', boot=750, player=(750, '400 405 Start\n'),
        memory='400 405 Start\n500 505 Down\n550 555 A\n', reload=900,
        format=(1050, '650 655 A\n700 705 Up\n750 755 A\n800 805 Left\n850 855 A\n'),
        frames={
            'boot': 'b1bae7ff03e6bc60803aadcfda4b35892739476f3ab1370445e28da96b814493',
            'player': '36f793585a63a3807070e3b3284e7b94f07d8107ee643cff0b573fd36e1863a8',
            'format': '173ef5d3090352fbc4a81388ed2ee595149c228a8a266aa2886fcade2bcf7b7e',
            'reload': '026234600eb2d04281b58c9d3d5da3b95b49d439f9193af93baef371aaa49b08',
        }),
    # Model 2: with an empty tray its CD Player shows NO DISC and ignores the pad, so the memory
    # screens are reached with the user's disc mounted (cursor Down to MEMORY).
    'b1c2036b79467514eaaa69c76e5ba83801621e821059caa53cb921a0b21e3af4': dict(
        name='USA Model 2 2.00w', boot=900, player=(900, '500 505 Start\n'), menu_disc=True,
        memory='500 505 A\n700 760 Down\n800 805 A\n', reload=1000,
        format=(1400, '900 905 A\n950 955 Up\n965 970 Up\n980 985 Up\n995 1000 Up\n1010 1015 Up\n'
                      '1025 1030 Up\n1060 1065 A\n1120 1125 Left\n1150 1155 A\n'),
        frames={
            'boot': '672db17225bcfee8df19ce94e50a628a960599e26f4821c706c1f57ac8fbc4f5',
            'player': '36812e17143290ce4cfff24f06ab2c95e4f55e95b6ca50815d00f4ea87902c86',
            'format': '9100b81c1bd6193e4a546ba831c7d074931eb44e8361076adef4f5beaa90e160',
            'reload': '3b75b442cf551f99a56939bc561899ce575c097f6d31059fb10e542037855ed8',
        }),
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
    bios_sha256 = digest(bios)
    assert bios_sha256 in QUALIFIED, 'This UI regression requires a qualified original BIOS revision'
    spec = QUALIFIED[bios_sha256]
    FRAMES = spec['frames']
    assert not args.disc or bios_sha256 == USA_110 or spec.get('menu_disc'), 'CD-DA validation uses the USA 1.10 BIOS with Sonic CD USA'
    assert args.disc or not spec.get('menu_disc'), 'This revision reaches its memory screens with a disc: pass --disc'
    menu_disc = args.disc if spec.get('menu_disc') else None
    scratch = LOCAL / 'validation'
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
            # Reference frames were recorded with controller port 2 empty.
            command = [str(machine), str(bios), str(out), '--headless', '--frames', str(frames), '--pad2', 'none',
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
        boot = run('boot', spec['boot'])
        erased = hashlib.sha256(bytes([255]) * 8192).hexdigest()
        assert boot['backup_loaded_sha256'] == boot['backup_sha256'] == erased
        run('player', *spec['player'])
        memory = spec['memory']
        formatted = run('format', spec['format'][0], memory + spec['format'][1], menu_disc)
        backup = state / 'backup.ram'
        assert backup.stat().st_size == 8192
        assert b'SEGA_CD_ROM' in backup.read_bytes(), 'Original BIOS did not initialize memory'
        assert formatted['backup_sha256'] != erased and digest(backup) == formatted['backup_sha256']
        reloaded = run('reload', spec['reload'], memory, menu_disc)
        assert reloaded['backup_loaded_sha256'] == reloaded['backup_sha256'] == formatted['backup_sha256']
        if args.disc and bios_sha256 == USA_110:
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
        assert digest(bios) == bios_sha256, 'Original firmware changed'
        unpinned = {n: results[n]['frame_sha256'] for n in ('boot', 'player', 'format', 'reload') if n not in FRAMES}
        assert not unpinned, f"Unpinned frame hashes for {spec['name']}: {unpinned}"
        print(json.dumps(results))

if __name__ == '__main__':
    main()
