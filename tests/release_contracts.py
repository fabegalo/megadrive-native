"""Release contracts without games, firmware or network: the version computed from Conventional
Commits, version/channel ordering, the exported ares pin check and the package verifier's refusals."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import update  # noqa: E402
from verify_package import achievement_files, blob, verify, verify_ares_export  # noqa: E402


def expect_error(function, text):
    try:
        function()
    except ValueError as error:
        assert text in str(error), error
    else:
        raise AssertionError('expected refusal: ' + text)


def versions():
    # Every consumer computes the version or reads the VERSION that CI or a package wrote; none keeps a number.
    tracked = subprocess.run(['git', '-C', str(ROOT), 'ls-files', 'VERSION'], capture_output=True, text=True, check=True)
    assert not tracked.stdout, 'VERSION is written by CI and packages, never tracked'
    for cmake in ('CMakeLists.txt', 'launcher/CMakeLists.txt'):
        assert 'scripts/compute_version.py" --current' in (ROOT / cmake).read_text(encoding='utf-8'), cmake
    assert 'LAUNCHER_VERSION="${MDN_VERSION}"' in (ROOT / 'launcher/CMakeLists.txt').read_text(encoding='utf-8')
    assert 'VERSION=current_version()' in (ROOT / 'scripts/megadrive.py').read_text(encoding='utf-8')
    assert not re.search(r'project\([^)]*VERSION [0-9]', (ROOT / 'CMakeLists.txt').read_text(encoding='utf-8'))
    # Each release title is the first line of its English notes, in the sibling projects' form.
    for notes in sorted((ROOT / 'docs/releases').glob('*.md')):
        version = notes.name.removesuffix('.md')
        if version.endswith('.pt-BR'):
            continue
        assert update.parse(version) and update.parse(version)[3] >= 0, f'{notes.name} names no release version'
        assert notes.with_name(version + '.pt-BR.md').is_file(), 'missing Portuguese release notes: ' + version
        channel = {'alpha': 'Alpha Release', 'beta': 'Beta Release', 'rc': 'Release Candidate'}.get(version.partition('-')[2].split('.')[0], 'Stable Release')
        assert notes.read_text(encoding='utf-8').splitlines()[0] == f'# megadrive-native v{version} — {channel}', notes
    order = ['0.1.0-alpha.1', '0.1.0-alpha.2', '0.1.0-beta.1', '0.1.0-rc.1', '0.1.0', '0.1.1-alpha.1', '0.2.0']
    assert sorted(order, key=update.parse) == order
    assert [update.channel(v) for v in ('1.0.0-alpha.3', '1.0.0-beta.1', '1.0.0-rc.2', '1.0.0')] == ['alpha', 'beta', 'beta', 'stable']
    assert update.parse('v1.2') is None and update.parse('1.0.0-dev.1') is None
    assert update.parse('0.2.0-ci.7') < update.parse('0.2.0-alpha.1') and update.parse('0.2.0-dev') < update.parse('0.2.0')
    assert update.channel('0.2.0-dev') == update.channel('0.2.0-ci.7') == 'alpha'
    releases = [dict(tag_name='v0.1.0-alpha.3', html_url='a'), dict(tag_name='v0.1.0-beta.1', html_url='b'),
                dict(tag_name='v0.2.0', draft=True), dict(tag_name='nightly'), dict(tag_name='v0.0.9', html_url='s')]
    assert update.newest(releases, '0.1.0-alpha.1', 'alpha')[0]['version'] == '0.1.0-beta.1'
    assert update.newest(releases, '0.1.0-alpha.1', 'beta') == (dict(version='0.1.0-beta.1', channel='beta', url='b', published_at=''), True)
    latest, available = update.newest(releases, '0.1.0-alpha.1', 'stable')
    assert latest['version'] == '0.0.9' and not available, 'an older stable is not an update'
    assert update.newest([], '0.1.0', 'stable') == (None, False)


def computed_version():
    """x360-native's rules on a synthetic history, the baseline that continues the published
    numbering, and the version a checkout or a package builds."""
    import compute_version
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)

        def git(*args):
            return subprocess.run(['git', '-C', str(repo), '-c', 'user.name=test', '-c', 'user.email=test@example.invalid',
                                   '-c', 'commit.gpgsign=false', *args], check=True, capture_output=True, text=True).stdout.strip()

        def commit(message, expected, baseline=None):
            git('commit', '-q', '--allow-empty', '-m', message)
            version = compute_version.compute(repo, baseline=baseline)
            assert version == expected, f'after {message.splitlines()[0]!r}: expected {expected}, got {version}'

        git('init', '-q')
        for message, expected in [
                ('chore: initial layout', '0.0.0'), ('feat(core): first feature', '0.1.0'), ('fix: repair', '0.1.1'),
                ('perf(launch): faster', '0.1.2'), ('docs: notes', '0.1.2'), ('Update readme', '0.1.2'),
                ('fix:missing space is not conventional', '0.1.2'), ('Feat: wrong case is not conventional', '0.1.2'),
                ('feat: second feature', '0.2.0'), ('fix(ui): after feature', '0.2.1'),
                ('feat(api)!: breaking while major is zero', '0.3.0'),
                ('refactor: footer breaking\n\nBREAKING CHANGE: changed contract', '0.4.0'),
                ('chore: stabilize\n\nRelease-As: 1.0.0', '1.0.0'), ('fix: after stable', '1.0.1'),
                ('feat!: breaking after stable', '2.0.0'), ('test: footer mention\n\nmentions BREAKING CHANGE: inline only', '2.0.0')]:
            commit(message, expected)
        git('checkout', '-q', '-b', 'side')
        commit('feat: on side branch', '2.1.0')
        git('checkout', '-q', '-')
        commit('fix: on main', '2.0.1')
        git('merge', '-q', '--no-ff', 'side', '-m', "Merge branch 'side'")
        assert compute_version.compute(repo, baseline=None) in ('2.1.1', '2.1.0'), 'a merge replays both parents once'
        # A release published before the computation is the baseline: its commit keeps that version.
        baseline = (git('rev-parse', 'HEAD'), (0, 1, 0))
        assert compute_version.compute(repo, baseline=baseline) == '0.1.0'
        commit('fix: after the published release', '0.1.1', baseline)
        commit('feat: next feature', '0.2.0', baseline)
        expect_error(lambda: compute_version.compute(repo, 'HEAD~3', baseline), 'does not descend from the baseline')
        git('commit', '-q', '--allow-empty', '-m', 'chore: go back\n\nRelease-As: 0.1.5')
        expect_error(lambda: compute_version.compute(repo, baseline=baseline), 'does not advance')
        # A checkout builds the computed version marked -dev (0.0.0-dev without this project's history,
        # as x360-native does); CI and packages build the VERSION they wrote.
        assert compute_version.current(repo) == '0.0.0-dev'
        (repo / 'VERSION').write_text('9.9.9-ci.1\n', encoding='utf-8')
        assert compute_version.current(repo) == '9.9.9-ci.1'
    # The baseline is the published v0.1.0-alpha.2, which thus reads as the computed 0.1.0 plus its channel.
    published, version = compute_version.BASELINE
    tag = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--verify', '-q', 'v0.1.0-alpha.2^{commit}'], capture_output=True, text=True)
    assert tag.stdout.strip() == published and version == (0, 1, 0), 'the baseline must be the published v0.1.0-alpha.2'
    assert compute_version.compute(ROOT, published) == '0.1.0' and update.parse(compute_version.compute(ROOT))


def ares_pin():
    with tempfile.TemporaryDirectory() as directory:
        ares = Path(directory) / 'external/ares'
        (ares / 'nall').mkdir(parents=True)
        (ares / 'nall/a.hpp').write_bytes(b'int a;\n')
        revision = '0' * 40
        (ares.parent / 'ares-source.json').write_text(json.dumps(dict(revision=revision, files={'nall/a.hpp': blob(b'int a;\n')})))
        assert hashlib.sha1(b'blob 7\0int a;\n').hexdigest() == blob(b'int a;\n')
        verify_ares_export(ares, revision)
        expect_error(lambda: verify_ares_export(ares, '1' * 40), 'revision mismatch')
        (ares / 'nall/a.hpp').write_bytes(b'int b;\n')
        expect_error(lambda: verify_ares_export(ares, revision), 'differs from the pinned revision')
        (ares / 'nall/a.hpp').write_bytes(b'int a;\n')
        (ares / 'nall/b.hpp').write_bytes(b'')
        expect_error(lambda: verify_ares_export(ares, revision), 'added or missing')


def cmake_bootstrap():
    from bootstrap_cmake import ensure_cmake, host
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        lock = ROOT / 'deps.lock.json'
        (root / lock.name).write_bytes(lock.read_bytes())
        pin = json.loads(lock.read_bytes())['release_tools'][host()]['cmake']
        (root / pin['url'].rsplit('/', 1)[1]).write_bytes(b'invalid')
        expect_error(lambda: ensure_cmake(root, root), 'hash mismatch')
        assert not list((root / '.local/toolchains').glob('cmake-*'))


def qt_bootstrap():
    with tempfile.TemporaryDirectory() as directory:
        cache = Path(directory)
        kit = json.loads((ROOT / 'scripts/qt.lock.json').read_bytes())['kits']['windows-x64']
        # Keep the negative control offline on every host, including those with no extractor.
        archive = cache / next(iter(kit.values()))['url'].rsplit('/', 1)[1]
        archive.write_bytes(b'invalid')
        run = subprocess.run([sys.executable, str(ROOT / 'scripts/bootstrap_qt.py'), 'windows-x64',
                              '--root', str(cache / 'qt'), '--cache', str(cache), '--offline'],
                             capture_output=True, text=True)
        assert run.returncode and 'SHA-256 mismatch' in run.stderr, run
        assert not (cache / 'qt/windows-x64').exists()


def package_verifier():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        version = '0.1.0-alpha.2'
        files = {'VERSION': version + '\n', 'LICENSE': 'BSD', 'THIRD_PARTY_NOTICES.md': '', 'README.md': '',
                 'README.pt-BR.md': '', 'CMakeLists.txt': '', 'deps.lock.json': (ROOT / 'deps.lock.json').read_text(),
                 'scripts/bootstrap_cmake.py': '', 'scripts/megadrive.py': '',
                 'scripts/update.py': '',
                 'scripts/bootstrap_llvm.py': '', 'scripts/windows_llvm.cmake': '', 'scripts/prepare_windows.py': '',
                 'scripts/adapt.py': '', 'launcher/probe.py': '',
                 'external/ares/LICENSE': 'ISC', 'external/ares-source.json': '{}'}
        files['scripts/qt.lock.json'] = (ROOT / 'scripts/qt.lock.json').read_text()
        qt_version = json.loads(files['scripts/qt.lock.json'])['version']
        sources = json.loads(files['deps.lock.json'])['release_tools']['qt_sources']
        files['licenses/Qt/SOURCES.txt'] = ''.join(f"{p['url']}\n  sha256 {p['sha256']}\n" for p in sources.values())
        for module in sources:
            files[f'licenses/Qt/{module}/LGPL-3.0-only.txt'] = 'license'
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding='utf-8', newline='\n')

        pin = json.loads(files['deps.lock.json'])['release_tools']['linux-x64']['cmake']['version']

        def seal(qt=qt_version):
            manifest = dict(format=1, version=version, qt_version=qt, platform='linux-x64', bundled_tools={'cmake': pin},
                            files={p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in root.rglob('*') if p.is_file() and p.name != 'package-manifest.json'
                                   and '__pycache__' not in p.parts})
            (root / 'package-manifest.json').write_text(json.dumps(manifest))
        seal()
        # An internally consistent package still needs the target SDK and a linked launcher.
        expect_error(lambda: verify(root), 'tools/achievements/LICENSE-native-achievements.txt')
        assert 'lib/NativeAchievements.lib' in achievement_files('windows-arm64')
        assert 'lib/libNativeAchievements.a' in achievement_files('macos-x64')
        for name in achievement_files('linux-x64'):
            path = root / 'tools/achievements' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'sdk')
        seal('0.0.0')
        expect_error(lambda: verify(root), 'Qt version differs from the lock')
        seal()
        expect_error(lambda: verify(root), 'tools/cmake/bin/cmake')
        for name in ('tools/cmake/bin/cmake', 'licenses/CMake/LICENSE.rst',
                     'licenses/CMake/cmcppdap/NOTICE', 'licenses/CMake/cmrapidhash/LICENSE',
                     'tools/cmake/share/cmake-' + pin.rsplit('.', 1)[0] + '/Modules/CMake.cmake'):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(b'tool')
        launcher = root / 'megadrive-native'
        launcher.write_bytes(b'no adapter')
        seal()
        expect_error(lambda: verify(root), 'RetroAchievements adapter missing')
        launcher.write_bytes(b'RetroAchievements - sync failed')
        seal()
        verify(root)
        (root / 'scripts/__pycache__').mkdir()
        (root / 'scripts/__pycache__/megadrive.pyc').write_bytes(b'')
        verify(root)  # bytecode caches are not package content
        (root / 'LICENSE').write_text('changed')
        expect_error(lambda: verify(root), 'package file changed')
        (root / 'LICENSE').write_text('BSD')
        for name in ('Game (USA).md', 'Game (USA).32x', 'Sega CD (U).bin', 'Disc (USA).cue', 'save.ram', 'save.eeprom',
                     'content/bios/notes.txt', 'aot/0/m68k.cpp', 'state/cartridge/x.txt', 'discovery/x.txt'):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(b'SEGA\0' if name.endswith('.md') else b'')
            seal()
            expect_error(lambda: verify(root), 'user content')
            (root / name).unlink()
        seal()
        (root / 'extra.txt').write_text('')
        expect_error(lambda: verify(root), 'differ from the manifest')


def adaptation_is_stable():
    # An unchanged configure must not rewrite any adapted file, or every preparation recompiles.
    with tempfile.TemporaryDirectory() as directory:
        out = Path(directory)
        subprocess.run([sys.executable, str(ROOT / 'scripts/adapt.py'), str(out)], check=True)
        stamps = {p: p.stat().st_mtime_ns for p in out.rglob('*') if p.is_file()}
        subprocess.run([sys.executable, str(ROOT / 'scripts/adapt.py'), str(out)], check=True)
        changed = [str(p.relative_to(out)) for p, stamp in stamps.items() if p.stat().st_mtime_ns != stamp and p.name != 'adaptation.json']
        assert not changed, 'adapt.py rewrote unchanged files: ' + ', '.join(changed)


def archive_times():
    # ZIP times are zone-less: they must be in the past for a user 14 hours west of the builder.
    import package
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'out/sub').mkdir(parents=True)
        (root / 'out/sub/file.txt').write_text('x')
        package.archive(root / 'out', root / 'p-windows-x64.zip')
        with zipfile.ZipFile(root / 'p-windows-x64.zip') as files:
            latest = max(time.mktime((*info.date_time, 0, 0, -1)) for info in files.infolist())
        assert latest < time.time() - 14 * 3600, 'archive entries would extract in the future'


if __name__ == '__main__':
    versions()
    computed_version()
    ares_pin()
    cmake_bootstrap()
    qt_bootstrap()
    package_verifier()
    adaptation_is_stable()
    archive_times()
    print('PASS: computed version, channels, exported ares pin, pinned CMake and Qt, package verification, stable adaptation and archive times')
