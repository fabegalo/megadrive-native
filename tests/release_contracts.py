"""Release contracts without games, firmware or network: the single version source,
version/channel ordering, the exported ares pin check and the package verifier's refusals."""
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
from verify_package import blob, verify, verify_ares_export  # noqa: E402


def expect_error(function, text):
    try:
        function()
    except ValueError as error:
        assert text in str(error), error
    else:
        raise AssertionError('expected refusal: ' + text)


def versions():
    version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    assert update.parse(version), 'VERSION must be MAJOR.MINOR.PATCH[-alpha|beta|rc.N]'
    # The release title is the first line of the English notes, in the sibling projects' form.
    notes = ROOT / f'docs/releases/{version}.md'
    assert (ROOT / f'docs/releases/{version}.pt-BR.md').is_file(), 'missing Portuguese release notes'
    channel = {'alpha': 'Alpha Release', 'beta': 'Beta Release', 'rc': 'Release Candidate'}.get(version.partition('-')[2].split('.')[0], 'Stable Release')
    assert notes.read_text(encoding='utf-8').splitlines()[0] == f'# megadrive-native v{version} — {channel}', notes
    # Every consumer reads VERSION; none keeps its own number.
    assert 'file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/VERSION" MDN_VERSION' in (ROOT / 'CMakeLists.txt').read_text(encoding='utf-8')
    assert 'LAUNCHER_VERSION="${MDN_VERSION}"' in (ROOT / 'launcher/CMakeLists.txt').read_text(encoding='utf-8')
    assert "VERSION=(ROOT/'VERSION')" in (ROOT / 'scripts/megadrive.py').read_text(encoding='utf-8')
    assert not re.search(r'project\([^)]*VERSION [0-9]', (ROOT / 'CMakeLists.txt').read_text(encoding='utf-8'))
    order = ['0.1.0-alpha.1', '0.1.0-alpha.2', '0.1.0-beta.1', '0.1.0-rc.1', '0.1.0', '0.1.1-alpha.1', '0.2.0']
    assert sorted(order, key=update.parse) == order
    assert [update.channel(v) for v in ('1.0.0-alpha.3', '1.0.0-beta.1', '1.0.0-rc.2', '1.0.0')] == ['alpha', 'beta', 'beta', 'stable']
    assert update.parse('v1.2') is None and update.parse('1.0.0-dev.1') is None
    releases = [dict(tag_name='v0.1.0-alpha.3', html_url='a'), dict(tag_name='v0.1.0-beta.1', html_url='b'),
                dict(tag_name='v0.2.0', draft=True), dict(tag_name='nightly'), dict(tag_name='v0.0.9', html_url='s')]
    assert update.newest(releases, '0.1.0-alpha.1', 'alpha')[0]['version'] == '0.1.0-beta.1'
    assert update.newest(releases, '0.1.0-alpha.1', 'beta') == (dict(version='0.1.0-beta.1', channel='beta', url='b', published_at=''), True)
    latest, available = update.newest(releases, '0.1.0-alpha.1', 'stable')
    assert latest['version'] == '0.0.9' and not available, 'an older stable is not an update'
    assert update.newest([], '0.1.0', 'stable') == (None, False)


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


def package_verifier():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        files = {'VERSION': version + '\n', 'LICENSE': 'BSD', 'THIRD_PARTY_NOTICES.md': '', 'README.md': '',
                 'README.pt-BR.md': '', 'CMakeLists.txt': '', 'deps.lock.json': '{}', 'scripts/megadrive.py': '',
                 'scripts/update.py': '', 'scripts/adapt.py': '', 'launcher/probe.py': '',
                 'external/ares/LICENSE': 'ISC', 'external/ares-source.json': '{}'}
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding='utf-8', newline='\n')

        def seal():
            manifest = dict(format=1, version=version, platform='linux-x64',
                            files={p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in root.rglob('*') if p.is_file() and p.name != 'package-manifest.json'
                                   and '__pycache__' not in p.parts})
            (root / 'package-manifest.json').write_text(json.dumps(manifest))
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
    ares_pin()
    package_verifier()
    adaptation_is_stable()
    archive_times()
    print('PASS: single version, channels, exported ares pin, package verification, stable adaptation and archive times')
