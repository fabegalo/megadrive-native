"""Boot the user's Sonic CD USA through original BIOS, then compare idle/input gameplay."""
import os
import argparse, hashlib, importlib.util, json, pathlib, struct, subprocess, tempfile, wave

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCAL = pathlib.Path(os.environ.get('MDN_DATA_DIR') or ROOT / '.local').resolve()
BIOS_SHA256 = '807384678ef259494d943eddb6954dfc7069693d0dde0c424e2028488d88e81a'
DISC_SHA256 = 'cdf90242605bf60b3e25f530295980e4e7bb97d33f9c35b54e98704b6a57094e'
GAME_FRAMES = {
    'idle': '7e4742ffa801325fdd0fe3668e4d4a7e0b1e13d018aa260a25102b3edcaefd85',
    'right_jump': 'd1bd21407f3973f526530d4f4bf6533836ea40462abdd1755afac9eac7d43784',
}
spec = importlib.util.spec_from_file_location('pipeline', ROOT / 'scripts/megadrive.py')
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('machine', type=pathlib.Path)
    parser.add_argument('bios', type=pathlib.Path)
    parser.add_argument('disc', type=pathlib.Path)
    args = parser.parse_args()
    machine, bios, disc = args.machine.resolve(), args.bios.resolve(), args.disc.resolve()
    original_disc = pipeline.inspect_disc(disc)
    assert digest(bios) == BIOS_SHA256, 'Requires the qualified original USA 1.10 BIOS'
    assert original_disc['sha256'] == DISC_SHA256, 'Requires the supplied original Sonic CD USA revision'
    scratch = LOCAL / 'validation'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sonic-smoke-', dir=scratch) as temporary:
        out = pathlib.Path(temporary).resolve()
        assert out.parent == scratch.resolve()
        state = out / 'state'
        results = {}
        def run(name, frames, recording, mounted=True, audio_start=0):
            inputs = out / 'buttons.input'
            inputs.write_text(recording)
            # Reference frames were recorded with controller port 2 empty.
            command = [str(machine), str(bios), str(out), '--headless', '--frames', str(frames), '--pad2', 'none',
                       '--state-dir', str(state), '--input-script', str(inputs),
                       '--audio-start-frame', str(audio_start)]
            if mounted: command += ['--disc', str(disc)]
            process = subprocess.run(command, capture_output=True, text=True, timeout=180)
            assert process.returncode == 0, process.stdout + process.stderr
            stats = json.loads((out / 'session-result.json').read_text())
            assert not stats['blocked'] and stats['frames'] == frames, stats
            assert stats['m68k_native'] > 0 and stats['z80_native'] > 0, stats
            if frames > 100: assert stats['sub68k_native'] > 0, stats
            audio = out / 'last-audio.wav'
            with wave.open(str(audio)) as wav:
                assert wav.getnchannels() == 2 and wav.getframerate() == 48000
                assert wav.getnframes() == stats['captured_audio_frames']
                samples = wav.readframes(wav.getnframes())
            peak = max((abs(x[0]) for x in struct.iter_unpack('<h', samples)), default=0)
            results[name] = {'stats': stats, 'frame_sha256': digest(out / 'last-frame.ppm'),
                             'audio_sha256': digest(audio), 'audio_peak': peak}
            if name in GAME_FRAMES: assert results[name]['frame_sha256'] == GAME_FRAMES[name], results[name]
            return stats
        # Formatting is performed by the original BIOS in private erased memory.
        run('format', 1150, '500 505 Start\n600 605 Down\n650 655 A\n750 755 A\n800 805 Up\n850 855 A\n900 905 Left\n950 955 A\n', mounted=False)
        backup = state / 'backup.ram'
        record = state / 'backup.ram.meta'
        initial_backup, initial_record = backup.read_bytes(), record.read_bytes()
        def restore():  # the data and its integrity record are one save
            backup.write_bytes(initial_backup); record.write_bytes(initial_record)
        assert len(initial_backup) == 8192 and b'SEGA_CD_ROM' in initial_backup
        title = run('title', 2000, '500 505 Start\n', audio_start=1500)
        assert title['cdda_nonzero'] > 10000 and results['title']['audio_peak'] > 100
        start = '500 505 Start\n1800 1805 Start\n1900 1905 Start\n'
        restore()
        idle = run('idle', 3600, start, audio_start=3000)
        restore()
        moved = run('right_jump', 3600, start + '3200 3280 Right\n3260 3265 A\n', audio_start=3000)
        for name in ['idle', 'right_jump']:
            assert results[name]['stats']['cdda_nonzero'] > 10000
            assert results[name]['stats']['captured_audio_frames'] > 400000
            assert results[name]['audio_peak'] > 100
        assert results['idle']['frame_sha256'] != results['right_jump']['frame_sha256'], 'Controller input did not change original video'
        assert results['idle']['audio_sha256'] != results['right_jump']['audio_sha256'], 'Controller input did not change original audio'
        assert results['title']['frame_sha256'] != results['idle']['frame_sha256']
        silent_capture = run('deferred_capture', 60, '', mounted=False, audio_start=61)
        assert silent_capture['audio_samples'] > 0 and silent_capture['captured_audio_frames'] == 0
        assert digest(bios) == BIOS_SHA256 and pipeline.inspect_disc(disc) == original_disc
        print(json.dumps(results))

if __name__ == '__main__':
    main()
