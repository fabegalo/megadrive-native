"""A release package used as a clean installation: outside the source tree, with its own
tools, a private data folder and only owned test inputs (no game, BIOS or firmware).

Verifies the package, prepares an owned SRAM cartridge with the packaged CLI (offline AOT
and native compilation), runs two headless sessions to check the save survives, prepares
again to check the native machine is reused, checks refusals of unsupported media and the
offline update logic, optionally drives the packaged launcher offscreen, and verifies the
package again to prove nothing was written inside it.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'tests'))
from verify_package import check_achievements, verify  # noqa: E402
from cartridge_save_smoke import cartridge, sram_program  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--work', type=Path, help='work folder (default: a new temporary folder)')
    parser.add_argument('--launcher', action='store_true', help='also drive the packaged launcher offscreen')
    args = parser.parse_args()
    package = args.package.resolve()
    if package.is_relative_to(ROOT):
        parser.error('use a package installed outside the source tree')
    manifest = verify(package)
    if args.work:
        args.work.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='mdn-package-', dir=args.work))
    data = work / 'data'
    python = package / 'tools/python/python.exe'
    python = [str(python)] if python.exists() else [sys.executable]
    env = dict(os.environ, MDN_DATA_DIR=str(data), PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    env['PATH'] = os.pathsep.join([str(package / 'tools/cmake/bin'), str(package / 'tools'), env.get('PATH', '')])
    cli = [*python, str(package / 'scripts/megadrive.py')]

    def run(*arguments, timeout=3600, code=0):
        result = subprocess.run([*cli, *arguments], cwd=work, env=env, capture_output=True, text=True, timeout=timeout)
        with (work / 'log.txt').open('a', encoding='utf-8') as log:
            log.write(result.stdout + result.stderr)
        if result.returncode != code:
            raise AssertionError(f'{arguments[0]} exited {result.returncode}, expected {code}: {result.stderr[-2000:]}')
        return result

    version = 'megadrive-native ' + manifest['version']
    assert run('--version').stdout.strip() == version
    content = work / 'content'
    content.mkdir()
    rom = content / 'Package SRAM Fixture (USA).md'
    rom.write_bytes(cartridge(1024 * 1024, sram_program(), sram=(0x200001, 0x203fff), title='MDN PACKAGE FIXTURE'))
    run('import', str(rom))
    prepared = Path(next(line for line in run('prepare', str(rom)).stdout.splitlines() if line.startswith('Prepared:')).split(':', 1)[1].strip())
    if os.name == 'nt':
        import bootstrap_llvm
        assert not bootstrap_llvm.cache_options(data / 'build', 'megadrive-native'), 'AOT used a different compiler'
    assert prepared.is_relative_to(data), 'preparation must live in the data folder'
    machine = data / 'build' / ('mdn-machine.exe' if os.name == 'nt' else 'mdn-machine')
    check_achievements(machine)
    native = subprocess.run([str(machine), '--version'], env=env, capture_output=True, text=True, timeout=60)
    assert native.stdout.strip() == version, native
    stamp = machine.stat().st_mtime_ns
    sessions = []
    for _ in range(2):
        run('run', str(rom), '--headless', '--frames', '120', timeout=900)
        sessions.append(json.loads((prepared / 'session-result.json').read_text(encoding='utf-8')))
    first, second = sessions
    assert first['version'] == manifest['version'] and not first['blocked'] and first['frames'] == 120, first
    assert first['m68k_native'] > 0 and first['save_kind'] == 'sram', first
    save = next((data / 'state/cartridge').glob('*/save.ram'))
    assert save.read_bytes()[:3] == bytes([0x01, 0x5a, 0xff]), 'the owned cartridge did not update its SRAM twice'
    assert second['backup_loaded_sha256'] == first['backup_sha256'], 'the save did not survive a second session'
    run('prepare', str(rom))
    assert machine.stat().st_mtime_ns == stamp, 'an unchanged preparation rebuilt the native machine'
    # Unsupported or mismatched media stop with an explanation and change nothing.
    blank = content / 'Blank.md'
    blank.write_bytes(bytes(1024))
    assert 'SEGA raw-cartridge header' in run('import', str(blank), code=1).stderr
    m32x = bytearray(rom.read_bytes())
    m32x[0x100:0x110] = b'SEGA 32X'.ljust(16)
    (content / 'Not A Mega Drive.32x').write_bytes(m32x)
    assert '32X cartridge requires' in run('import', str(content / 'Not A Mega Drive.32x'), code=1).stderr
    assert 'Mega-CD BIOS' in run('import', str(rom), '--profile', 'mega-cd-ntsc-u', code=1).stderr
    releases = work / 'releases.json'
    releases.write_text(json.dumps([{'tag_name': 'v9.0.0', 'html_url': 'https://example.invalid/v9'},
                                    {'tag_name': 'v9.1.0-alpha.1'}]), encoding='utf-8')
    for channel, expected in [('stable', '9.0.0'), ('alpha', '9.1.0-alpha.1')]:
        result = subprocess.run([*python, str(package / 'scripts/update.py'), '--channel', channel, '--releases-json', str(releases)],
                                env=env, capture_output=True, text=True, check=True)
        answer = json.loads(result.stdout)
        assert answer['latest']['version'] == expected and answer['update_available'], answer
    if args.launcher:
        executable = next(p for p in [package / 'megadrive-native.exe', package / 'megadrive-native',
                                      package / 'megadrive-native.app/Contents/MacOS/megadrive-native'] if p.exists())
        subprocess.run([sys.executable, str(ROOT / 'launcher/tests/make_fixtures.py'), str(work / 'launcher-test')], check=True)
        gui = dict(env, QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software', MDN_DATA_DIR=str(work / 'launcher-cli'))
        if sys.platform == 'win32':
            gui['QT_QPA_FONTDIR'] = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
        for imported in (True, False):
            command = [str(executable), '--automate', '--data-dir', str(work / 'launcher'), '--expect-entries', '9', '--expect-ready', '8']
            if imported:
                command += ['--import', str(work / 'launcher-test/content')]
            result = subprocess.run(command, env=gui, capture_output=True, text=True, timeout=300)
            output = result.stdout + result.stderr
            with (work / 'log.txt').open('a', encoding='utf-8') as log:
                log.write(output)
            assert result.returncode == 0 and 'automation: passed' in output and 'automation: FAIL' not in output, output[-3000:]
    verify(package)  # the package folder stayed read-only in use
    print(json.dumps(dict(package=str(package), version=manifest['version'], platform=manifest['platform'],
                          work=str(work), sessions=sessions), indent=1))
    shutil.rmtree(data / 'build', ignore_errors=True)  # keep the bounded logs, not the large build


if __name__ == '__main__':
    main()
