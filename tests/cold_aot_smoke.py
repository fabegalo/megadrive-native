"""Cold preparation regression: static analysis only, no captured session variants.

Prepares the user's original ROM/BIOS with --cold, runs it headless and requires no AOT stop.
Optional --frame/--audio pin the deterministic output hashes. User content is required."""
import os
import argparse, hashlib, json, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCAL = pathlib.Path(os.environ.get('MDN_DATA_DIR') or ROOT / '.local').resolve()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('content', type=pathlib.Path)
    p.add_argument('--profile', default='md-ntsc-u-no-tmss')
    p.add_argument('--frames', type=int, default=600)
    p.add_argument('--build', type=pathlib.Path, default=ROOT / 'build')
    p.add_argument('--frame', help='expected last-frame.ppm SHA-256')
    p.add_argument('--audio', help='expected last-audio.wav SHA-256')
    a = p.parse_args()
    if not 60 <= a.frames <= 3600:
        raise ValueError('Use 60..3600 frames')
    content = a.content.resolve()
    original = digest(content)
    cli = [sys.executable, str(ROOT / 'scripts/megadrive.py')]
    prepared = subprocess.run(cli + ['prepare', str(content), '--cold', '--profile', a.profile, '--build', str(a.build)],
                              capture_output=True, text=True, timeout=3600)
    assert prepared.returncode == 0, prepared.stdout[-4000:] + prepared.stderr[-4000:]
    directory = pathlib.Path(prepared.stdout.split('Prepared:')[-1].split('\n')[0].strip())
    receipt = json.loads((directory / 'receipt.json').read_text())
    assert receipt['key']['cold'] is True and receipt['key']['variants'] == {}, receipt['key']
    analysis = receipt['static_analysis']
    assert analysis['complete'] is False and analysis['m68k_candidates'] > 0, analysis
    machine = a.build / ('mdn-machine.exe' if sys.platform == 'win32' else 'mdn-machine')
    scratch = LOCAL / 'validation'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cold-aot-', dir=scratch) as tmp:
        out = pathlib.Path(tmp)
        discovery = LOCAL / 'discovery' / original
        before = sorted(discovery.glob('*.bin')) if discovery.is_dir() else []
        run = subprocess.run([str(machine), str(content), str(out), '--headless', '--frames', str(a.frames),
                              '--state-dir', str(out / 'state')], capture_output=True, text=True, timeout=900)
        assert run.returncode == 0, f'exit {run.returncode}: {run.stdout[-2000:]}{run.stderr[-2000:]}'
        stats = json.loads((out / 'session-result.json').read_text())
        assert stats['blocked'] is False and stats['frames'] == a.frames, stats
        after = sorted(discovery.glob('*.bin')) if discovery.is_dir() else []
        assert before == after, 'A cold run captured a new variant'
        frame, audio = digest(out / 'last-frame.ppm'), digest(out / 'last-audio.wav')
        assert not a.frame or frame == a.frame, ('frame', frame)
        assert not a.audio or audio == a.audio, ('audio', audio)
    assert digest(content) == original, 'Original input changed'
    print(json.dumps({'static_analysis': analysis, 'stats': stats, 'frame_sha256': frame, 'audio_sha256': audio}))


if __name__ == '__main__':
    main()
