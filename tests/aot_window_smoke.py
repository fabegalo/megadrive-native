"""Windows: a BIOS native module without RAM translations must hold its stopped window."""
import argparse, json, os, pathlib, subprocess, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('machine', type=pathlib.Path)
    p.add_argument('bios', type=pathlib.Path)
    args = p.parse_args()
    assert os.name == 'nt', 'Requires the real Windows host and an audio device'
    scratch = ROOT / '.local/validation'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aot-window-', dir=scratch) as temporary:
        out = pathlib.Path(temporary).resolve()
        assert out.parent == scratch.resolve()
        with (out/'stdout.log').open('w') as stdout, (out/'stderr.log').open('w') as stderr:
            process = subprocess.Popen([str(args.machine.resolve()), str(args.bios.resolve()), str(out),
                                        '--state-dir', str(out/'state'), '--frames', '60'],
                                       stdout=stdout, stderr=stderr, creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                deadline = time.monotonic() + 20
                result = out / 'session-result.json'
                while not result.exists() and process.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.05)
                assert result.exists(), (out/'stderr.log').read_text()
                stats = json.loads(result.read_text())
                assert stats['blocked'] and stats['m68k_native'] > 0 and stats['z80_native'] == 0, stats
                time.sleep(1)
                assert process.poll() is None, 'AOT stop closed the interactive process'
                assert 'AOT_WINDOW_HOLD' in (out/'stderr.log').read_text()
                assert json.loads(result.read_text()) == stats
                print(json.dumps({'held_open': True, 'stats': stats}))
            finally:
                if process.poll() is None:
                    process.terminate()
                process.wait(timeout=10)

if __name__ == '__main__':
    main()
