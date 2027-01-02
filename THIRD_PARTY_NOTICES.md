# Third-party notices

Original megadrive-native code is BSD-3-Clause (LICENSE). Third-party source
keeps its original copyright and license. The pinned dependency and build-local
adaptations are recorded in deps.lock.json and build/adapted/adaptation.json.

| Component | License | Included role |
| --- | --- | --- |
| ares, Near et al / ares team | ISC | Mega Drive-family hardware, buses, timing, nodes and CPU semantic helpers |
| nall, supplied with ares | ISC / original per-file notices | Provider support library |
| libco, supplied with ares | ISC / original per-file notices | Cooperative hardware scheduler |
| qon and qoi2, Roger Sanders; QOI by Dominic Szablewski | MIT | Provider image helper dependency |
| SLJIT, Zoltan Herczeg | BSD-2-Clause | Provider type/link dependency; SH-2 JIT is disabled, including the cartridge-32X AOT profile |
| xxHash, Yann Collet | BSD-2-Clause | Provider support dependency |
| sse2neon, SSE2NEON Contributors | MIT | Provider header for ARM64 builds |

Complete aggregate notices accompany the source in external/ares/LICENSE.
Per-file notices in the fixed submodule remain applicable. Release packages carry an
exported subset of the pinned ares sources for offline preparation (listed with Git
blob ids in `external/ares-source.json`), with `external/ares/LICENSE` and every
per-file notice unchanged.

The original 68000, Z80 and SH-2 opcode executors are excluded from the machine's
execution path. Static translations use their ISC-licensed instruction semantics,
with the same canonical registers, prefetch and bus/device callbacks.

Technical references only, not integrated source: notaz/picodrive,
ekeeke/Genesis-Plus-GX, libretro/Genesis-Plus-GX,
mstan/segagenesisrecomp, sp00nznet/genrecomp and kstenerud/Musashi.
The SH-2 performance investigation also consulted callumjenkins/saturn-recomp
(MIT), the Hitachi SH7604 hardware manual and PicoDrive issue 171; none was
copied or added as a dependency.
The MIT name on a repository does not override a restricted dependency or file.
No PolyForm Noncommercial, old MAME noncommercial or Genesis Plus GX code is
incorporated by megadrive-native.

Generated translations and stopped RAM images derive from the user's content;
the project license grants no rights to distribute those originals or derivatives.

## Desktop launcher

The optional launcher in launcher/ uses Qt 6 (Core, Gui, Network, OpenGL, Qml,
Quick, Quick Controls, Quick Dialogs, Quick Effects, Quick Layouts, Quick Shapes,
Labs FolderListModel and Svg, plus the image-format plugins), The Qt Company and
contributors, under the LGPL-3.0. It links Qt dynamically and is not built when Qt
is absent; Qt is not vendored in the repository. The launcher's own code and
artwork are BSD-3-Clause.

## Binary packages

Release packages are built by [GitHub Actions](.github/workflows/ci.yml) from a tagged
commit and contain, besides own code and the ares subset above:

| Component | License | Notices in the package |
| --- | --- | --- |
| Qt 6.12.1 libraries and plugins | LGPL-3.0, with third-party code under the licenses in its `LICENSES/` | `licenses/Qt/<module>/` (license texts and `ATTRIBUTIONS.txt` from Qt's `qt_attribution.json`); `licenses/Qt/SOURCES.txt` lists the exact source archives and SHA-256 |
| Python 3.15.3 embeddable distribution (Windows) | PSF License 2.0 and the licenses of its bundled libraries | `licenses/Python/LICENSE.txt` |
| CMake 4.5.2 (all platforms) | BSD-3-Clause and its bundled libraries (curl, libarchive, liblzma, librhash, cppdap, rapidhash, libuv, nghttp2, zlib, zstd, KWSys) | `licenses/CMake/` |
| Ninja 1.13.2 (Windows) | Apache-2.0 | `licenses/Ninja/LICENSE.txt` |
| Microsoft Visual C++ runtime DLLs (Windows) | Visual Studio redistribution terms | `licenses/Microsoft/Redist.txt` |
| SDL 3.4.22 headers, shared library and CMake package (Linux, macOS) | Zlib, Copyright (C) 1997-2026 Sam Lantinga | `licenses/SDL3/LICENSE.txt` |

Tool archives are downloaded from their official releases and checked against the SHA-256
pins in [deps.lock.json](deps.lock.json); SDL 3 is built in CI from its pinned source archive. The Qt libraries are separate DLLs/shared objects
beside the launcher and can be replaced by a compatible Qt build; Qt sources are obtainable
from the URLs in `SOURCES.txt`. Packages do not contain the Microsoft C++ Build Tools,
Windows SDK or LLVM. Packages never contain games,
BIOS, firmware, saves, captured RAM, compiler profiles or generated translations;
`scripts/verify_package.py` refuses them.

## RetroAchievements

The launcher and prepared sessions use [NativeAchievements](https://github.com/fabegalo/native-achievements/tree/42862c413ccb1176c8495c46a29fd45ae7f65c5a)
(BSD-3-Clause) and [rcheevos v12.5.0](https://github.com/RetroAchievements/rcheevos/tree/1433173220a7eaede6a9ed7a18e94117be1821e0)
(MIT). Desktop packages include both notices in
`tools/achievements/LICENSE-native-achievements.txt` and `tools/achievements/LICENSE-rcheevos.txt`.

## Cartridge cover index

The launcher embeds a separate [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
index derived from [No-Intro and libretro-database contributors](https://github.com/libretro/libretro-database/blob/ebd053693daaf0b355afad39ef9a0d4d0c892f2f/metadat/no-intro/Sega%20-%20Mega%20Drive%20-%20Genesis.dat).
It pairs cartridge checksums with matching regional filenames in
[Libretro Thumbnails](https://github.com/libretro-thumbnails/Sega_-_Mega_Drive_-_Genesis).
Cover images are optional downloads and remain the property of their respective owners.

The same index includes [32X records](https://github.com/libretro/libretro-database/blob/ebd053693daaf0b355afad39ef9a0d4d0c892f2f/metadat/no-intro/Sega%20-%2032X.dat)
matched to [32X](https://github.com/libretro-thumbnails/Sega_-_32X) box art, and regional names from
[Mega-CD](https://github.com/libretro-thumbnails/Sega_-_Mega-CD_-_Sega_CD).

## Windows compiler

Windows builds and first preparation use [LLVM 23.1.7](https://github.com/llvm/llvm-project/releases/tag/llvmorg-23.1.7) under Apache-2.0 with LLVM exceptions. The bootstrap verifies the official archive against the SHA-256 in [deps.lock.json](deps.lock.json) before extracting its tools and headers.
