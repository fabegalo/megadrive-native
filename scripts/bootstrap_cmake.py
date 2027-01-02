"""Use the bundled Kitware tools or install the same verified build in a checkout."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

from bootstrap_llvm import digest

ROOT = Path(__file__).resolve().parents[1]


def host():
    system = {'Windows': 'windows', 'Linux': 'linux', 'Darwin': 'macos'}[platform.system()]
    cpu = {'amd64': 'x64', 'x86_64': 'x64', 'aarch64': 'arm64', 'arm64': 'arm64'}[platform.machine().lower()]
    return f'{system}-{cpu}'


def ensure_cmake(root=ROOT, cache=None):
    target = host()
    pin = json.loads((root / 'deps.lock.json').read_bytes())['release_tools'][target]['cmake']
    version = pin['version']
    suffix = '.exe' if os.name == 'nt' else ''
    manifest = root / 'package-manifest.json'
    exe = Path('bin') / ('cmake' + suffix)
    if manifest.is_file():
        # A packaged installation is read-only. Never replace a missing tool from PATH.
        folder = root / 'tools/cmake'
        data = json.loads(manifest.read_bytes())
        if (data['platform'] != target or data['bundled_tools']['cmake'] != version or
                data['files'].get((folder / exe).relative_to(root).as_posix()) != digest(folder / exe)):
            raise ValueError('Invalid packaged CMake')
    else:
        from package import stage_cmake
        folder = root / '.local/toolchains' / f'cmake-{version}-{target}'
        tools = [exe, Path('bin') / ('ctest' + suffix)]
        if not folder.exists():
            folder.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
                stage_cmake(Path(tmp), pin, cache or root / '.local/release-cache', development=True)
                staged = Path(tmp) / 'tools/cmake'
                proof = [pin['sha256'], *(digest(staged / tool) for tool in tools)]
                (staged / 'receipt.json').write_text(json.dumps(proof), encoding='ascii')
                try:
                    staged.rename(folder)
                except OSError:
                    if not folder.is_dir():
                        raise
        if json.loads((folder / 'receipt.json').read_bytes()) != [pin['sha256'], *(digest(folder / tool) for tool in tools)]:
            raise ValueError('Invalid cached CMake or CTest')
    module = folder / 'share' / ('cmake-' + version.rsplit('.', 1)[0]) / 'Modules/CMake.cmake'
    if not module.is_file():
        raise ValueError(f'Missing CMake module: {module}')
    banner = subprocess.check_output([folder / exe, '--version'], text=True, timeout=15)
    if banner.splitlines()[0] != 'cmake version ' + version:
        raise ValueError(f'Expected CMake {version} in {folder}')
    return folder / exe


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--github-path', action='store_true')
    args = parser.parse_args()
    directory = ensure_cmake(cache=args.cache).parent
    if args.github_path:
        with open(os.environ['GITHUB_PATH'], 'a', encoding='utf-8') as stream:
            print(directory, file=stream)
    print(directory)
