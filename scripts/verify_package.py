"""Verify a staged or extracted release package against its package-manifest.json.

Checks the exact file set and SHA-256 of every file, confined links, executable
architectures, the version, the exported ares subset, and that no game, BIOS,
firmware, save, cache or generated translation is present. Python bytecode caches
are ignored.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import sys

MACHINES = {'windows-x64': ('pe', 0x8664), 'windows-arm64': ('pe', 0xaa64),
            'linux-x64': ('elf', 62), 'linux-arm64': ('elf', 183),
            'macos-x64': ('macho', 0x01000007), 'macos-arm64': ('macho', 0x0100000c)}
# Cartridge, disc, firmware and save formats, and folders that only hold local user data.
# '.md' is also Markdown: such a file is refused when it holds binary data (a cartridge dump).
FORBIDDEN_SUFFIXES = {'.gen', '.smd', '.bin', '.32x', '.cue', '.iso', '.chd', '.rom', '.ram', '.eeprom',
                      '.srm', '.sav', '.ppm', '.wav', '.zst', '.profdata', '.profraw'}
FORBIDDEN_PARTS = {'.local', 'content', '.git', 'aot', 'discovery', 'state', 'catalog', 'cold-empty',
                   'playable', 'pgo', 'validation', 'bios', 'roms', 'discs'}
REQUIRED = ['VERSION', 'LICENSE', 'THIRD_PARTY_NOTICES.md', 'README.md', 'README.pt-BR.md', 'CMakeLists.txt',
            'deps.lock.json', 'scripts/megadrive.py', 'scripts/update.py', 'scripts/bootstrap_cmake.py', 'scripts/bootstrap_llvm.py', 'scripts/windows_llvm.cmake',
            'scripts/prepare_windows.py', 'scripts/adapt.py', 'launcher/probe.py',
            'external/ares/LICENSE', 'external/ares-source.json']


def blob(data):
    """Git's blob id of a file's bytes."""
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def verify_ares_export(ares, revision):
    """An exported ares subset holds exactly the pinned revision's files, byte for byte."""
    ares = Path(ares)
    manifest = json.loads((ares.parent / 'ares-source.json').read_text(encoding='utf-8'))
    if manifest['revision'] != revision:
        raise ValueError('ares revision mismatch')
    present = {p.relative_to(ares).as_posix() for p in ares.rglob('*')
               if p.is_file() and '__pycache__' not in p.relative_to(ares).parts}
    if present != set(manifest['files']):
        raise ValueError('ares export contains added or missing files')
    for name, identity in manifest['files'].items():
        if blob((ares / name).read_bytes()) != identity:
            raise ValueError('ares file differs from the pinned revision: ' + name)


# Whitelist the Release install. Never ship a developer cache or its build tree.
def achievement_files(target):
    archive = 'lib/NativeAchievements.lib' if target.startswith('windows-') else 'lib/libNativeAchievements.a'
    return (
        'LICENSE-native-achievements.txt', 'LICENSE-rcheevos.txt', 'native_achievements.hpp',
        'native_achievements_qt.hpp', archive, 'NativeAchievementsConfig.cmake',
        'cmake/NativeAchievementsTargets.cmake', 'cmake/NativeAchievementsTargets-release.cmake',
    )


def check_achievements(executable):
    # Check the launcher and the prepared session.
    binary = executable.read_bytes()
    if executable.suffix == '.exe':
        linked = b'CredReadW' in binary and b'WinHttpOpen' in binary
    else:
        linked = b'RetroAchievements - sync failed' in binary
    if not linked:
        raise ValueError('RetroAchievements adapter missing from ' + executable.name)


def check_binary(path, name, target):
    kind, machine = MACHINES[target]
    with path.open('rb') as stream:
        header = stream.read(64)
        if header[:2] == b'MZ' and len(header) == 64:
            stream.seek(struct.unpack_from('<I', header, 60)[0])
            pe = stream.read(6)
            if kind != 'pe' or pe[:4] != b'PE\0\0' or struct.unpack_from('<H', pe, 4)[0] != machine:
                raise ValueError('Windows binary for another architecture: ' + name)
        elif header[:4] == b'\x7fELF':
            if kind != 'elf' or struct.unpack_from('<H', header, 18)[0] != machine:
                raise ValueError('ELF binary for another platform: ' + name)
        elif header[:4] == b'\xcf\xfa\xed\xfe':
            if kind != 'macho' or struct.unpack_from('<I', header, 4)[0] != machine:
                raise ValueError('Mach-O binary for another platform: ' + name)
        elif header[:4] == b'\xca\xfe\xba\xbe' and kind == 'macho':
            count = struct.unpack_from('>I', header, 4)[0]
            stream.seek(8)
            entries = stream.read(min(count, 16) * 20)
            if machine not in {struct.unpack_from('>I', entries, i * 20)[0] for i in range(len(entries) // 20)}:
                raise ValueError('Universal Mach-O without this platform: ' + name)
        elif kind == 'pe' and path.suffix.lower() in {'.exe', '.dll', '.pyd'}:
            raise ValueError('Invalid Windows binary: ' + name)


def verify(root):
    root = Path(root).resolve()
    manifest = json.loads((root / 'package-manifest.json').read_text(encoding='utf-8'))
    if manifest.get('format') != 1 or manifest.get('platform') not in MACHINES:
        raise ValueError('unsupported package format or platform')
    if (root / 'VERSION').read_text(encoding='utf-8').strip() != manifest['version']:
        raise ValueError('VERSION differs from the package manifest')
    links = manifest.get('links', {})
    expected = set(manifest['files']) | set(links)
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*')
              if (p.is_file() or p.is_symlink()) and '__pycache__' not in p.relative_to(root).parts}
    actual.discard('package-manifest.json')
    if actual != expected:
        raise ValueError('package files differ from the manifest: ' + ', '.join(sorted(actual ^ expected)[:10]))
    for name in REQUIRED:
        if name not in expected:
            raise ValueError('required package file missing: ' + name)
    if manifest['platform'].startswith('windows-'):
        for name in ('Qt6Network.dll', 'tls/qschannelbackend.dll'):
            if name not in manifest['files'] or name in links or not (root / name).stat().st_size:
                raise ValueError('missing cover download dependency: ' + name)
    for file in achievement_files(manifest['platform']):
        name = 'tools/achievements/' + file
        if name not in manifest['files'] or name in links or not (root / name).stat().st_size:
            raise ValueError('required package file missing: ' + name)
    tools = json.loads((root / 'deps.lock.json').read_bytes())['release_tools']
    qt_version = json.loads((root / 'scripts/qt.lock.json').read_bytes())['version']
    if manifest.get('qt_version') != qt_version:
        raise ValueError('Qt version differs from the lock')
    sources = (root / 'licenses/Qt/SOURCES.txt').read_text(encoding='utf-8')
    for module, entry in tools['qt_sources'].items():
        if (not entry['url'].endswith(f'/{module}-everywhere-src-{qt_version}.tar.xz')
                or f"{entry['url']}\n  sha256 {entry['sha256']}" not in sources
                or not (root / 'licenses/Qt' / module / 'LGPL-3.0-only.txt').is_file()):
            raise ValueError('missing or mismatched Qt source notice or license: ' + module)
    version = tools[manifest['platform']]['cmake']['version']
    if manifest.get('bundled_tools', {}).get('cmake') != version:
        raise ValueError('CMake version differs from the lock')
    exe = 'cmake.exe' if manifest['platform'].startswith('windows-') else 'cmake'
    for name in ('tools/cmake/bin/' + exe, 'licenses/CMake/LICENSE.rst',
                 'licenses/CMake/cmcppdap/NOTICE', 'licenses/CMake/cmrapidhash/LICENSE',
                 'tools/cmake/share/cmake-' + version.rsplit('.', 1)[0] + '/Modules/CMake.cmake'):
        if name not in manifest['files'] or not (root / name).stat().st_size:
            raise ValueError('required package file missing: ' + name)
    for name in sorted(expected):
        relative = PurePosixPath(name)
        path = root / name
        if relative.is_absolute() or '..' in relative.parts or not path.resolve().is_relative_to(root):
            raise ValueError('unsafe package path: ' + name)
        lowered = {part.lower() for part in relative.parts}
        # The ares export is pinned upstream source, checked by Git blob id below.
        if relative.parts[:2] != ('external', 'ares') and (relative.suffix.lower() in FORBIDDEN_SUFFIXES or lowered & FORBIDDEN_PARTS):
            raise ValueError('user content or local data in the package: ' + name)
        if relative.suffix.lower() == '.md' and not path.is_symlink() and b'\0' in path.read_bytes()[:65536]:
            raise ValueError('user content or local data in the package: ' + name)
        if name in links:
            if Path(links[name]).is_absolute() or not path.is_symlink() or str(path.readlink()) != links[name]:
                raise ValueError('package link missing or changed: ' + name)
            continue
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != manifest['files'][name]:
                raise ValueError('package file changed: ' + name)
        check_binary(path, name, manifest['platform'])
    if 'ares_revision' in manifest:
        verify_ares_export(root / 'external/ares', manifest['ares_revision'])
    if manifest['platform'].startswith('windows-'):
        launcher = 'megadrive-native.exe'
    elif manifest['platform'].startswith('macos-'):
        launcher = 'megadrive-native.app/Contents/MacOS/megadrive-native'
    else:
        launcher = 'megadrive-native'
    check_achievements(root / launcher)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    try:
        result = verify(parser.parse_args().package)
    except (OSError, ValueError, KeyError) as error:
        print('verify-package: ' + str(error), file=sys.stderr)
        sys.exit(1)
    print(f"verified {len(result['files'])} files: megadrive-native {result['version']} ({result['platform']})")
