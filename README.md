<div align="center">

<img src="docs/assets/megadrive-native-banner.png" alt="megadrive-native — 16-bit code, native future" width="100%" />

# megadrive-native

**16-bit code. Native future.**

[![Experimental](https://img.shields.io/badge/status-experimental-orange)](#current-scope)
[![Windows x64](https://img.shields.io/badge/evidence-Windows%20x64-2b74b8)](#current-scope)
[![BSD-3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-blue)](LICENSE)

[English](README.md) · [Português (Brasil)](README.pt-BR.md) · [Architecture](docs/architecture.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

</div>

> **Experimental research, not general game compatibility.** Golden Axe, the original USA 1.10 Sega CD BIOS, Sonic CD USA's first stage and Mortal Kombat II 32X's first fight have run through offline AOT on Windows x64. Full campaigns, other titles and physical hardware fidelity remain unqualified. No game, BIOS or firmware is distributed.

Static ahead-of-time recompilation and an integrated hardware runtime for the
classic Sega Mega Drive / Genesis family. Original code: BSD-3-Clause.
**Experimental native execution: Golden Axe, the USA Sega CD 1.10 BIOS and Sonic CD USA boot.
This is not a general compatibility or full-fidelity certification.**

A C++20/CMake native machine runs offline-translated original cartridge code with
one shared hardware state. The management CLI imports and prepares content; it
does not imitate a console dashboard. No proprietary game, BIOS, firmware,
generated translation or captured RAM is distributed.

## Download and install

Packages are published on [GitHub Releases](https://github.com/fabegalo/megadrive-native/releases).
`v0.1.0-alpha.2` is an **alpha pre-release**: expect missing features and failures.
No clone, IDE or programming knowledge is needed to install and use it.

| Package | Status in v0.1.0-alpha.2 |
| --- | --- |
| `megadrive-native-<version>-windows-x64.zip` | Built and tested by CI. Launcher, preparation and sessions validated with original software from the extracted package on the maintainer's Windows x64 PC ([validated with this package](#validated-with-this-package)) |
| `megadrive-native-<version>-windows-arm64.zip` | Built and tested by CI (owned synthetic cartridge, headless). Never run on ARM64 hardware: unvalidated |
| `…-linux-x64.tar.gz`, `…-linux-arm64.tar.gz`, `…-macos-x64.zip`, `…-macos-arm64.zip` | Built and tested by CI as candidates, **not published**: the SDL 3 window/audio/input adapter they carry has not been run interactively, so they are not qualified |

A release is published only when every target's native build, tests, package content
verification and clean-install smoke (prepare and run an owned synthetic SRAM cartridge
twice) pass in CI. The release page lists only the two Windows archives; GitHub shows the
SHA-256 digest of each one.

1. Download the Windows zip and check it, in PowerShell:
   `(Get-FileHash .\megadrive-native-0.1.0-alpha.2-windows-x64.zip -Algorithm SHA256).Hash`
   must equal the `sha256:` digest shown next to the file on the release page.
2. Extract it to a short path you own, for example `C:\Games\megadrive-native`. The package
   folder is only read; a newer version can replace it at any time.
3. Run `megadrive-native.exe`. The binaries are not code-signed: Windows SmartScreen may ask
   you to confirm (*More info → Run anyway*).

### Requirements

- Windows 10 or 11, x64 (ARM64 unvalidated). An audio output device for interactive sessions.
- To **prepare** games (once per game, BIOS profile and version): the free
  [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
  2022 or newer with *Desktop development with C++* and its *C++ Clang tools for Windows*
  component. Microsoft's headers and libraries cannot be redistributed, so they are not in the
  package. An LLVM in `C:\Program Files\LLVM` is also detected, still with the Build Tools.
  Python 3.15, CMake 3.31 and Ninja come with the package. **Settings → Preparation tools**
  shows what is found and what is missing; the launcher loads the Build Tools' environment itself.
- Disk: a 47 MB download, about 120 MB extracted, plus the data folder: about 150 MB for the
  shared build folder and 30–80 MB per preparation (game, BIOS profile and version).
  The first preparation compiles the shared hardware once and takes several minutes.

### First steps

1. **BIOS** (only for Mega-CD and 32X; Mega Drive cartridges need none): add the original
   images from your own hardware on the **BIOS** page, or put them in the suggested folders
   (`content/bios/mega-cd/…`, `content/bios/32x/`) inside the data folder. Mega-CD: an
   unmodified 128 KiB Model 1 BIOS (USA 1.10, Japan 1.00p or Europe 1.00 are the qualified
   revisions); its region selects the console profile. 32X: the 256-byte 68000 vector ROM and
   the 2 KiB master and 1 KiB slave SH-2 boot ROMs, together in one folder. Nothing is bundled.
2. **Library**: *Add files*, *Add folder* or drag and drop raw `.md` / `.gen` / `.bin` / `.32x`
   cartridges or `.cue` discs (with their `BINARY` tracks) you own. Files are referenced in place
   and only read; each is identified by the same importer the CLI uses.
3. **Prepare** translates the game (or BIOS + disc) offline and compiles its native machine.
   *Prepare* uses cold static analysis plus any RAM programs recorded by earlier stops.
4. **Play** opens the session window. Keys and the three- or six-button pad are set in
   **Settings → Controls**; closing the window (X or Alt+F4) ends the session and writes the save.
5. **Save data** in the game panel shows, exports or imports cartridge SRAM/EEPROM or Mega-CD
   backup RAM. An import must have the same size; the previous save is kept as a `.bak` file.

Your data never lives in the package folder. It is in `%LOCALAPPDATA%\megadrive-native`
(Linux `~/.local/share/megadrive-native`, macOS `~/Library/Application Support/megadrive-native`;
`MDN_DATA_DIR` overrides it): `launcher/` (library, settings, controls), `content/` (suggested
ROM, disc and BIOS folders), `state/` (saves and backup RAM), `aot/` (prepared translations and
the last frame/audio diagnostics), `build/` (the compiled native machine), `discovery/`
(RAM programs recorded at AOT stops) and `catalog/`.

### Updates

**About → Check for updates** asks GitHub Releases for a newer version in the chosen channel
(*Stable*, *Beta* or *Alpha*; *Automatic* follows the installed version). Nothing is downloaded
or installed automatically. To update, extract the new package to a new folder (or replace the
old one) and start it: library, settings, controls, BIOS references, saves, backup RAM and
recorded RAM programs stay in the data folder. Prepared machines are rebuilt once, because the
version is part of their preparation key.

### Compatibility by system

Only what was measured is claimed. "Validated" means run with original software; everything
else is experimental or refused with a reason.

| System / profile | Status |
| --- | --- |
| Mega Drive / Genesis NTSC-U, NTSC-J, PAL (`md-*-no-tmss`) | Golden Axe (World) Rev A validated (NTSC-U). The cartridge's first header region selects the profile; NTSC-J and PAL use the same hardware with their clocks, without a validated commercial game |
| TMSS boot (`md-*-tmss`, your console's 2 KiB TMSS ROM, CLI only) | Exercised only with a synthetic boot ROM; the original TMSS screen is not qualified |
| Cartridge boards | Sega standard board with header SRAM, provider-catalogued SRAM, serial EEPROM (X24C01, X24C02, M24C01–M24C65) and the Realtec mapper: implemented and tested with owned synthetic programs only; no commercial save/mapper cartridge was available |
| Mega-CD / Sega CD Model 1 (`mega-cd-ntsc-u`, `-ntsc-j`, `-pal`) | USA 1.10: BIOS screens, CD Player, backup RAM, CD-DA and Sonic CD USA's first stage validated. Japan 1.00p and Europe 1.00: BIOS menus and backup RAM headless only |
| Mega-CD Model 2 (`mega-cd2-*`) | **Experimental**: original `CD2 BOOT ROM` images boot to their title screens; only USA 2.00w menus were reached headless. Not presented as working |
| 32X cartridges (`32x-ntsc-u`) | Mortal Kombat II (Japan, USA) first fight validated, **below original speed** from the package (see below). Other 32X cartridges unqualified; no Japanese/PAL 32X profile |
| Controllers | Three- and six-button pads on **ports 1 and 2**, keyboard (configurable per port) and XInput controllers 1 and 2 (fixed layout). Physical pads are not certified |

Refused with an explanation (not implemented): SVP / Virtua Racing, **Mega-CD + 32X** together,
CDX/Multi-Mega, Wondermega/X'Eye, LaserActive and modified or byte-swapped BIOS images, J-Cart,
Game Genie, copy-protection hardware, dumps that need board-specific ROM wiring, SMD and archive
formats, Master System mode, Pico, Mega-Tech/Mega Play. Not connected:
Team Player/4 Way Play multitaps, mouse, light guns (Menacer, Justifier), the Mega-CD backup RAM
cartridge and CD+G.

### Validated with this package

Measured on 2026-12-10 with a locally built `windows-x64` zip of this source, extracted outside the source tree, an empty
data folder, the bundled Python/CMake/Ninja and the maintainer's own originals, on a Ryzen 7
5700X3D PC (Windows 11, Clang 22 from the Build Tools). "Headless" is the automated regression
without a window; "windowed" opened the session window for 1,800 frames. Audible sound and
physical controllers were **not** checked in this run.

| Original | Profile | Result from the clean install |
| --- | --- | --- |
| Owned synthetic SRAM cartridge (CI fixture) | `md-ntsc-u-no-tmss` | Prepared, two sessions kept and reloaded the SRAM with its integrity record; an unchanged *Prepare* reused the machine without recompiling; blank ROM, 32X header on a Mega Drive profile and a Mega-CD profile without BIOS refused; launcher import/save backup/controls automation passed |
| Golden Axe (World) Rev A | `md-ntsc-u-no-tmss` | Cold preparation 240 s (includes the first compile of the shared hardware); unchanged preparation reused (28 s, no recompilation); 600-frame regression with expected frame and audio, changed ROM refused, original unchanged; windowed 1,800 frames in 30.04 s (**59.94 fps**), clean exit |
| Sega CD (U) Model 1 1.10 | `mega-cd-ntsc-u` | Cold preparation 43 s; BIOS regression (boot, menus, CD Player with the Sonic CD disc, backup RAM format and reload in a new process) passed headless at 66–90 fps |
| Mega CD (J) Model 1 1.00p | `mega-cd-ntsc-j` | Cold preparation 46 s; BIOS regression passed headless at 74–91 fps |
| Mega CD (E) Model 1 1.00 | `mega-cd-pal` | Cold preparation 38 s; BIOS regression passed headless at 66–67 fps (PAL runs at 50) |
| Sonic CD (USA) on USA 1.10 | `mega-cd-ntsc-u` | **Cold preparation alone stops** with AOT_MISS at frame 585 (disc-loaded program at 0xFF0000). After formatting the backup RAM through the BIOS menu, 7 play-then-prepare rounds over the title, idle and first-stage routes recorded 13 RAM programs; the regression then passed: title CD-DA, first-stage frames identical to the reference, input changed video and audio. With unformatted backup RAM the game takes another route (9 more rounds observed) |
| Mortal Kombat II (Japan, USA) | `32x-ntsc-u` | Cold preparation 108 s; 3,000-frame idle and move/attack regression passed with the reference hashes, no AOT stop; **35–55 fps headless and 35 fps windowed: below the original 60 fps** with the package's portable preparation |

### Known limitations

- Interactive sessions are qualified only on Windows. Linux and macOS packages carry an SDL 3 adapter that CI
  builds and runs headless only; they are not published until a session is validated there.
- Preparing a game needs the Microsoft C++ Build Tools with Clang (not redistributable).
- Cold static preparation is not complete for every program. Disc-loaded and device-computed
  code (Sonic CD gameplay overlays, for example) still stops with **AOT_MISS** (exit 3) instead
  of being interpreted; the stop records that RAM program in `discovery/` and *Prepare* again
  includes it. Each such round recompiles the native machine. Nothing is compiled while a game runs.
- 32X runs below original speed with the package's portable preparation (Mortal Kombat II:
  35–55 fps on a Ryzen 7 5700X3D). The near-60-fps result described under *Build from source*
  used x86-64-v3, znver3 tuning and a locally trained PGO profile, which the package does not use.
- Sonic CD: format the Mega-CD backup RAM once in the BIOS menu (start the BIOS without a disc)
  before playing; expect several *AOT_MISS → Prepare* rounds on a new install.
- Two controller ports, no multitap. XInput controllers have a fixed layout and the launcher binds keys for port 1 only
  (port 2 keys through the CLI's `--keymap P2.…`); physical controllers are not certified.
- No game is certified complete, and physical-console pixel/audio/timing fidelity is not claimed.
- Unsigned binaries; no installer and no automatic self-update.

### Troubleshooting

| Symptom | What to do |
| --- | --- |
| *C++ build tools are missing* / *Missing preparation tools: clang-cl* | Install the Build Tools with the components above, then *Settings → Preparation tools → Check again* |
| The first *Prepare* takes many minutes | Expected: the shared hardware and the translated game are compiled; unchanged preparations are reused |
| *Add a Mega-CD BIOS on the BIOS page first* / *requires a Model 1 BIOS with header region* | Add an original Model 1 BIOS of the disc's region (USA, Japan or Europe) and select it on the BIOS page |
| *32X needs exactly one … boot ROM* | Keep exactly the three original 32X boot ROMs together in one folder |
| *This hardware profile is not implemented* or a board refusal | The cartridge needs hardware listed above as not implemented; it cannot run yet |
| *AOT_MISS* or exit code 3 | The session reached code that was not prepared. *Prepare* again, then play. Please report the game and the log |
| A save is refused (*integrity*, *belongs to other content*) | The save does not match its record. Restore a `.bak` copy with *Save data → Import*, or report it |
| *No working waveOut audio device* | Connect or enable an audio output and start again |
| Build errors mentioning long paths | Extract the package to a short path such as `C:\Games\megadrive-native` |
| Antivirus removes `mdn-machine.exe` | It is the machine compiled on your computer under `build\`; allow the data folder |

The launcher's job log shows the CLI output; the last frame (`last-frame.ppm`), the first ten
seconds of audio (`last-audio.wav`) and counters (`session-result.json`) are in the prepared
game's folder under `aot\`. They are derived from your games: do not publish them.

### Licenses and attributions

Own code and the launcher: BSD-3-Clause ([LICENSE](LICENSE)). The package also contains ares
(ISC, with its bundled notices), Qt 6.8 (LGPL-3.0, linked dynamically and replaceable; the exact
sources are listed in `licenses/Qt/SOURCES.txt`), Python (PSF), CMake (BSD-3-Clause and its bundled
libraries), Ninja (Apache-2.0) and the Microsoft C++ runtime (Visual Studio redistribution terms).
See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the package's `licenses/` folder.
No ROM, BIOS, firmware, save, captured RAM or translation of proprietary software is distributed.
Sega, Mega Drive, Genesis, Mega-CD, Sega CD and 32X are trademarks of Sega; this project is not
affiliated with Sega.

## Current scope

The exposed profiles are base NTSC-U/NTSC-J/PAL cartridges, experimental NTSC-U/NTSC-J/PAL Mega-CD
(Model 1 and Model 2 BIOS) and cartridge 32X, without TMSS unless you supply your console's TMSS
ROM, on Windows x64. Software VDP, FM/PSG, buses, controllers and timing use pinned ISC-licensed
[ares](https://github.com/ares-emulator/ares) hardware. The 68000 and Z80 session
hooks, including the Mega-CD's second 68000 and both 32X SH-2 contexts, use prepared native operations. A missing translation stops explicitly;
there is no instruction-interpreter or JIT fallback for these CPUs.

Validation on Windows x64 with the user's **Golden Axe (World) (Rev A)**,
SHA-256 e9f5340ecf8151253eb6fcda136c4d4d8940e373340ce2eeb2bf24f9f6c1004d:

- 600 headless frames completed without an AOT miss: 6,844,428 native 68000
  instructions, 3,297,455 native Z80 instructions and 479,730 stereo PCM frames.
- The original title/menu and first-stage graphics were observed in the native window.
  The maintainer confirmed keyboard controls and audible sound working.
- A bounded interactive session completed 7,200 frames in about 120 seconds,
  with 84,797,404 native 68000 and 42,442,338 native Z80 instructions; normal exit 0.
- Startup required three observed Z80 RAM images and one observed 68000 RAM image,
  all prepared offline after explicit stops. No title-specific code or function
  addresses are embedded in the project.

Mega-CD validation with the user's original USA 1.10 BIOS,
SHA-256 807384678ef259494d943eddb6954dfc7069693d0dde0c424e2028488d88e81a:

- Original startup animation and PCM music, CD Player, and memory manager rendered
  by the BIOS, using the same VDP, controller, memory, clocks and machine session.
- 900 startup frames: 9,275,901 main 68000, 9,423,962 sub-68000 and 4,942,337 Z80
  native instructions, without a missing translation.
- The BIOS formatted an initially erased 8 KiB backup RAM. A new process loaded
  the saved bytes and the original memory screen reported 125 free blocks.
- The original CD Player recognized the user's 35-track Sonic CD USA CUE/BIN and
  produced CD-DA samples through the CDD, DAC and host mixer. This does not certify
  Sonic CD gameplay, every transport command or CD+G.
- Four Z80 images, one main-RAM image and three program-RAM pages/variants were
  prepared offline after explicit stops. The Z80 RAM mirror is address-guarded too.

Two more original Model 1 BIOS revisions run headless through their own region profiles:

- **Japan 1.00p** (`mega-cd-ntsc-j`), SHA-256
  923eb9da740f98ab1572085e3d351e2c0982df0906b0b99efb68a9997c94cf8f: original title,
  CD Player and backup RAM tool; 900 frames retired 7,357,795 main 68000,
  12,722,558 sub-68000 and 4,896,918 Z80 native instructions.
- **Europe 1.00** (`mega-cd-pal`, 50 Hz), SHA-256
  16735df92fcc1d0fc6a1eced244867e95281c5006340926082b74e363e073dc4: original title,
  CD Player and data storage screen; 750 frames (15 s at 50 Hz, 723,189 stereo samples)
  retired 9,423,319 main 68000, 10,065,722 sub-68000 and 5,085,615 Z80 native instructions.
- Each BIOS formatted erased backup RAM through its own menus; a new process reported
  SEGA_CD_ROM with 125 free blocks. Each needed three Z80 images, one main-RAM image and
  three program-RAM pages, prepared offline after explicit stops.
- This is headless evidence only: interactive window, audible sound, physical input
  and discs are not qualified for these regions.

Model 2 BIOS images have their own profiles (`mega-cd2-ntsc-u`, `mega-cd2-ntsc-j`,
`mega-cd2-pal`), accepting only an original `CD2 BOOT ROM` with a `U 2`/`J 2`/`E 2` header:

- USA 2.00w (SHA-256 `b1c2036b79467514eaaa69c76e5ba83801621e821059caa53cb921a0b21e3af4`), cold
  prepared: original title, CD Player, DATA STORAGE format and a new process reloading
  SEGA_CD_ROM with 125 free blocks (900/900/1,400/1,000 frames, pinned frame hashes). Its CD
  Player booted Sonic CD USA into the opening movie with CD-DA output (3,600 frames; disc
  programs captured and prepared offline). With an empty tray the CD Player showed NO DISC and
  ignored the pad, so the memory screens are reached with a disc mounted.
- USA 2.11x, Europe 2.00 and 2.00w (50 Hz) and Japan 2.00 boot cold-prepared to their original
  title screens without an AOT stop; menus are not qualified for them.
- CDX/Multi-Mega, Wondermega/X'Eye, LaserActive and modified images are refused. The provider
  models one Mega-CD unit: Model 2 profiles differ by BIOS and backup-RAM storage only.

**Cold preparation** (`prepare --cold`/`run --cold`) prepares RAM programs by offline static
analysis of the hashed ROM/BIOS, ignoring every captured variant, so no earlier session is needed
(see [architecture](docs/architecture.md#cold-preparation-static-ram-program-analysis)). With it,
headless runs completed without a translation miss and with the same results as the
capture-prepared modules:

- Golden Axe: 600 frames, identical frame/audio hashes and native 68000/Z80 counts;
  about 17 s of analysis (23,145 paths, 50,420 RAM candidates, 30 Z80 images).
- USA 1.10, Japan 1.00p and Europe 1.00 BIOS: 900/900/750 frames with the same boot-frame hashes
  and main/sub-68000/Z80 counts as above, including program RAM, Word RAM and Z80 programs.
- Mortal Kombat II 32X: 3,000 frames (32,336,835 main-68000, 22,797,474 Z80,
  1,076,954,112 master and 935,502,112 slave SH-2 native instructions), with its SH-2 SDRAM
  program seeded from the cartridge's 32X header.

Analysis is bounded and records `complete: false`. A Mega-CD disc's boot programs (IP and SP,
read from its header) are derived; files loaded through the CDC and device-computed code still
stop with AOT_MISS (Sonic CD now runs cold to its license screen, but its gameplay still needs
captured variants).

A full campaign, other commercial titles/BIOS revisions, physical XInput pads and physical-hardware
pixel/audio/timing conformance are not certified. Cartridge SRAM/EEPROM persistence and
banked-ROM dispatch are implemented (see [Cartridge boards and saves](#cartridge-boards-and-saves)),
but no commercial SRAM, EEPROM or mapper cartridge was available locally, so they are
qualified only with synthetic original programs. Compilation alone does not
establish those properties. Linux x64 and macOS Apple Silicon are goals; their
SDL 3 adapter (`src/host_sdl.cpp`) has not run an interactive session yet.

Sonic CD USA was booted by that same original BIOS, through its CDD/CDC loader,
into its original title, opening movie and Palmtree Panic. The first-stage
regression completed 3,600 frames without a translation miss: 35,436,101 main
68000, 59,115,582 sub-68000 and 18,302,389 Z80 native instructions. Recorded right
and jump inputs changed both original video and audio. The maintainer confirmed
audible music and working controls in the native window. No Sonic-specific
runtime branches, entry-point patches or replacements are used.

Disc identity (CUE plus ordered track hashes):
`cdf90242605bf60b3e25f530295980e4e7bb97d33f9c35b54e98704b6a57094e`.
This is first-stage evidence, not full-game certification. Further interactive
play encountered further Word/main RAM programs; they were captured and prepared offline.
Unvisited overlays, stages and time periods can still require more preparation.
The subsequent interactive session completed 7,399 frames in 124.7 seconds with
80,354,953 main 68000, 130,565,086 sub-68000 and 39,012,818 Z80 native instructions,
no AOT miss, and normal window-close shutdown. The maintainer confirmed it ran
without further problems.

## Build from source

The experimental `32x-ntsc-u` profile booted the user's original Mortal Kombat II
Japan/USA cartridge through all three original 32X boot ROMs into its first fight,
using the same 68000, Z80, two SH-2s, VDPs, YM/PSG and PWM machine. Cartridge
SHA-256: `2cb563914f6187f0f97588c46ccb112c7de2194b346a33992f5c69ca7611a65b`.
The 3,000-frame idle/input regression completed without fallback: the idle case
retired 32,745,908 main-68000, 22,755,428 Z80, 975,357,848 master-SH-2 and
935,817,532 slave-SH-2 instructions. Recorded movement and attacks changed both
the original first-fight video and captured audio, including the six-button path.
Mutated firmware was rejected before execution; original inputs remained intact.

On the Ryzen 7 5700X3D development PC, the optimized native build completed the
two 3,000-frame cases in 39.3–39.6 seconds, with recent combat rates of 68–70 fps
headless. A 3,600-frame run retained 63.5 fps in its final combat interval and
the same CPU/device, image and audio hashes. The Windows window showed 60.2 fps;
the maintainer confirmed near-60-fps combat, audible sound and working controls.
The interactive session has no automatic frame or time limit.

This measured build uses Clang 22 Release, x86-64-v3, znver3 tuning, disabled
floating-point contraction and locally trained IR PGO. Instrumentation used
`-fprofile-generate` on already translated native code; `llvm-profdata` merged
the resulting data for a later offline build with `-fprofile-use=...`.
No profile is distributed. Compiler/profile identities are hashed into the AOT
receipt and force dependent objects to rebuild when changed. Full campaigns,
physical gamepads and hardware conformance remain unqualified.

~~~powershell
python tests/mortal_kombat_ii_smoke.py build/mdn-machine.exe "content/roms/32x/Mortal Kombat II (Japan, USA) (En).32x"
~~~

Requirements: Git, CMake 3.24+, Clang with C++20 support, Python 3.10+,
and the Windows SDK/MSVC libraries on Windows. Visual Studio 2022 Build Tools with
"Desktop development with C++" and "C++ Clang tools for Windows" provides all of them except Python and Git. Use an x64 C++ developer shell with
Clang, CMake and Ninja on PATH. This project does not install tools automatically.

~~~powershell
git clone --recurse-submodules https://github.com/fabegalo/megadrive-native.git
cd megadrive-native
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl
cmake --build build --target mdn-codegen mdn-code-memory-tests mdn-sh2-aot-tests --parallel 4
ctest --test-dir build --output-on-failure
python scripts/megadrive.py import "content/roms/mega-drive/your-game.md"
python scripts/megadrive.py play "content/roms/mega-drive/your-game.md"
~~~

### Desktop launcher

**megadrive-native** is an optional Qt 6 desktop front end over `scripts/megadrive.py`:
a sidebar with Home, Library, BIOS, Settings and About, in English or Brazilian
Portuguese. It links no hardware or AOT code and does not imitate a console menu.

- **Library** references your cartridges (`.md`, `.gen`, `.bin`, `.32x`) and CUE discs
  in place; originals are only read. Each file is identified by the CLI's own importers,
  and CUE track files are grouped under their disc. A PNG/JPEG/WebP with the same
  basename, beside the file or in a `covers/` folder, replaces the generated case art.
- **BIOS** lists Mega-CD BIOS images and the three 32X boot ROMs. Images the CLI does
  not accept are shown as unsupported; the US Sega CD Model 1 BIOS is preferred unless
  you select another. The selected BIOS (USA, Japan or Europe) chooses the Mega-CD region
  profile, and a Model 2 `CD2 BOOT ROM` its `mega-cd2-*` profile; a disc whose header names
  another region is refused before launch.
- **Prepare / Play** run `megadrive.py prepare|play` with the selected BIOS or 32X folder
  and the configured build directory (Settings), showing the CLI's stages and output.
  A cartridge's first header region (USA, Japan, Europe) selects its console profile.
  An unprepared-code stop or an unsupported board is reported as such. Play needs Windows x64.
- **Save data** in a game's details shows the cartridge SRAM/EEPROM or Mega-CD backup RAM
  the machine wrote, and exports or imports it. Imports must match the memory's size,
  rewrite the integrity record, keep the previous save as a timestamped `.bak` and are
  refused while a session runs.
- **Settings → Controls** chooses the three- or six-button pad (or automatic) and the
  keyboard key for each original button; they are passed to the session as `--pad`/`--keymap`.
- The library and settings live in `.local/launcher/` in a checkout, or in the data folder's
  `launcher/` when run from a package. Removing an entry never deletes files.

With Qt 6.4+ on `CMAKE_PREFIX_PATH`, the project build includes it (`MDN_LAUNCHER=AUTO`,
the default, skips it without Qt; `ON` requires Qt, `OFF` omits it). It can also be
built alone; on Windows, windeployqt copies the Qt runtime next to the executable:

~~~sh
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=<Qt>/msvc2022_64
cmake --build build/launcher
ctest --test-dir build/launcher --output-on-failure
~~~

The tests import synthetic files only and drive the real window offscreen.

Place your own raw .md, .gen or .bin base cartridge dumps in
**content/roms/mega-drive/**, creating that directory after cloning.
Keep 32X cartridges in **content/roms/32x/**, CD images in
**content/discs/mega-cd/<disc name>/** with their CUE and all referenced tracks
together, and BIOS files in **content/bios/mega-cd/** grouped by region or model.
These storage folders do not imply support for the corresponding hardware.
The cartridge importer accepts even-sized 512-byte to
8-MiB raw images with a SEGA header (32X: at most 4 MiB). Archives and SMD are not exposed.
32X and Mega-CD require their own explicit profiles. Originals are read-only; catalog and AOT
outputs are stored under ignored .local/ directories.

Use prepare to compile without starting, or play/run with --headless --frames 600
for a bounded run without host devices. Omitting --frames in interactive mode
runs until the window closes (X or Alt+F4). Escape no longer closes the session.
Keyboard: arrows, Z/X/C =
A/B/C, Enter = Start; with the six-button pad, A/S/D = X/Y/Z and Shift = Mode.
`--keymap Up=87,A=74` rebinds keys (Windows virtual-key codes) and `--pad 3|6` overrides
the controller, which is otherwise six-button for 32X and for cartridges whose header
device field lists `6`. Controller port 2 holds the same kind of pad unless `--pad2 3|6|none`
says otherwise; its keys are I/J/K/L = Up/Left/Down/Right, B/N/M = A/B/C, P = Start, T/Y/U =
X/Y/Z and O = Mode, rebound with `--keymap P2.Start=80,...`. Input recordings press port 2 with
`P2.<button>`. `--profile md-ntsc-j-no-tmss` or `md-pal-no-tmss` selects a
Japanese or 50 Hz European console. `--profile md-ntsc-u-tmss` (or `md-ntsc-j-tmss`,
`md-pal-tmss`) with `--tmss path/to/tmss.bin` boots through the console's own 2 KiB TMSS ROM,
which is hashed into the preparation key and checked again at launch. Its code runs from the
prepared 68000 table; the routine it copies to RAM is a captured program like any other. The
path is exercised by `tests/tmss_smoke.py` with a synthetic boot ROM written for the test; no
original TMSS ROM was available, so the original boot screen is not qualified. XInput controllers 1 and 2 feed ports 1 and 2 in the Windows adapter (SDL: the first two gamepads);
physical-device behavior requires separate validation.

### Cartridge boards and saves

The importer identifies each cartridge's board with the same contract the pinned
provider uses: the SEGA header's `RA` backup declaration (odd, even or 16-bit SRAM and
its range) plus the provider's own catalogue of boards whose wiring a ROM cannot
declare: serial EEPROM chips (X24C01, X24C02, M24C02…M24C65) with their SDA/SCL lines,
SRAM size corrections and the Realtec mapper. That catalogue is read from the pinned
`external/ares/mia/medium/mega-drive.cpp`/`mega-32x.cpp`; its ROM patches and
re-wirings are never applied. The X24C02 (NBA Jam) uses the standard 24C02 protocol and runs
on the provider's M24C02 model; neither models page-write buffering. Realtec cartridges use the
provider's mapper ($400000/$402000/$404000 bank, size and enable registers; the boot window
repeats ROM $7E000-$7FFFF until enabled). Boards the machine does not model are refused at
import with the reason: J-Cart, SVP (Virtua Racing), Game Genie, copy-protection hardware and
dumps that need board-specific ROM address wiring.
The board contract is part of the AOT key and compiled into the native module.

The Sega standard board decodes `$A130F1` (save enable and write protect) and the
`$A130F3–$A130FF` 512 KiB bank registers. Native 68000 dispatch asks the live board
which immutable ROM byte an address currently shows, so code in a remapped bank window
runs its prepared entry, and an address showing SRAM, EEPROM or open bus stops explicitly.

Saves are raw bytes, laid out like the provider's `.ram`/`.eeprom`, in
**.local/state/cartridge/<ROM SHA-256>/save.ram** or **save.eeprom** (`--state-dir`
selects another folder). Fresh memory starts as `$FF`, like the provider. A sidecar
`.meta` names the owner (ROM hash, or the Mega-CD profile for backup RAM) and the current
and previous SHA-256; it is replaced before the data, both by flushed atomic
replacement, so an interrupted save still verifies. A wrong size, another owner or
contents matching neither hash stop the session before execution, preserving the file.
To replace a save by hand, use the launcher's import or delete its `.meta` as well;
a save without a record (including ones written before this format) is accepted.
The machine writes changed memory about once per second, at shutdown and at AOT stops.

`tests/cartridge_save_smoke.py` builds synthetic cartridges from original 68000 code:
one declares 8 KiB odd-byte SRAM, increments a counter in it, runs a routine through a
remapped bank window and checks that a write-protected store is ignored; two drive an
X24C01 and an X24C02 EEPROM bit by bit (7-bit address versus device select, word address
and repeated start). Each is prepared, run headless and run again: the program
reads back and updates what the previous session stored. A Realtec fixture boots through
the mirrored window, enables a 512 KiB bank and must run its routine from the real ROM offset. Corrupt, short and foreign
saves are refused untouched; an interrupted-save record is accepted.

~~~sh
python tests/cartridge_save_smoke.py --build build
~~~

For cartridge 32X, place your original boot ROMs in **content/bios/32x/**:
one 256-byte 68000 ROM, one 2,048-byte master SH-2 ROM and one 1,024-byte
slave SH-2 ROM. Original filenames are retained; ambiguous, blank or invalid
images are rejected. Their hashes participate in preparation identity and are
checked by the native machine. No bundled replacement boot ROM is used.

~~~powershell
python scripts/megadrive.py import "content/roms/32x/your-game.32x" --profile 32x-ntsc-u
python scripts/megadrive.py play "content/roms/32x/your-game.32x" --profile 32x-ntsc-u
~~~

The initial 32X importer exposes power-of-two raw cartridges, at most 4 MiB,
with the SEGA 32X header. `--firmware-dir` selects a different local BIOS folder.
The original six-button pad is connected: arrows, Z/X/C = A/B/C,
A/S/D = X/Y/Z, Shift = Mode, Enter = Start. The extra VDP and PWM share the
base machine's buses, clocks, state and output. CD+32X is still unexposed.

For the original Mega-CD BIOS, use an unmodified, big-endian 128 KiB NTSC-U dump:

~~~powershell
python scripts/megadrive.py import "content/bios/mega-cd/usa/your-bios.bin" --profile mega-cd-ntsc-u
python scripts/megadrive.py play "content/bios/mega-cd/usa/your-bios.bin" --profile mega-cd-ntsc-u
# Optional: mount your complete original CUE/BINARY disc, without copying its tracks.
python scripts/megadrive.py play "content/bios/mega-cd/usa/your-bios.bin" --profile mega-cd-ntsc-u --disc "content/discs/mega-cd/your-disc/your-disc.cue"
~~~

The qualified UI revision is USA 1.10. Japan 1.00p (`--profile mega-cd-ntsc-j`)
and Europe 1.00 (`--profile mega-cd-pal`) are qualified headless only. Each profile
accepts only Model 1 BIOS images whose header region matches (U, J or E); Model 2 images use
the `mega-cd2-*` profiles; CDX, Wondermega/X'Eye and LaserActive images are rejected. Other revisions require
their own native preparation and behavioral qualification; region selection is explicit. Byte-swapped
BIOS images are rejected, and originals are never rewritten. The BIOS's original
controls apply: Z/X/C opens the 1.10 CD Player (Enter also works with an empty
tray); select OPTION for memory
management. F1 drives the console's Reset input. No backup-memory cartridge is
fabricated. Internal backup RAM lives in **.local/state/<profile>/backup.ram**,
outside disposable AOT caches. New storage starts erased; the BIOS performs
formatting. Saves with a wrong length, owner or integrity hash are rejected untouched, and
saves use the atomic `.meta` protocol described in [Cartridge boards and saves](#cartridge-boards-and-saves).
Use one session per state directory; --state-dir selects an isolated console's storage.

Reproduce original BIOS boot, CD Player frames, formatting, persistence and negative
controls using a qualified firmware (USA 1.10, Japan 1.00p or Europe 1.00) and a machine
prepared with its matching profile:

~~~powershell
python tests/megacd_smoke.py build/mdn-machine.exe "content/bios/mega-cd/usa/your-bios.bin"
# Also validate original CD-DA using the supplied Sonic CD USA CUE/BIN:
python tests/megacd_smoke.py build/mdn-machine.exe "content/bios/mega-cd/usa/your-bios.bin" --disc "content/discs/mega-cd/Sonic CD (USA)/Sonic CD (USA).cue"
~~~

The regression uses private temporary backup RAM. Native --input-script recordings
contain one `first-frame end-frame Button` interval per line, with the end exclusive;
they enter through the same original input nodes. They are reproducible controller
events, not menu implementations. The supervisor passes this option through.

For Sonic CD, use the Mega-CD command above with the original Sonic CD USA CUE.
At its title, Enter opens the original game menu; choose New Game or Continue
and confirm with Enter. Arrows move, and Z/X/C are the original jump buttons.
The original [Sega manual](https://www.sega.jp/genesismini2/assets/manual/pdf/US_Sonic-The-Hedgehog-CD.pdf)
describes the menu and controls. To reproduce BIOS formatting, title, first-stage
idle/input comparisons and post-boot audio using private temporary save memory:

~~~powershell
python tests/sonic_cd_smoke.py build/mdn-machine.exe "content/bios/mega-cd/usa/your-bios.bin" "content/discs/mega-cd/Sonic CD (USA)/Sonic CD (USA).cue"
~~~

The optional --audio-start-frame N diagnostic records up to ten seconds starting
at frame N; actual host audio is always generated from the start. Disc identity
is recorded in the import catalog and AOT preparation key, independent of its
parent folder.

An AOT_MISS returns exit code 3. A stopped base 68000/Z80 RAM image is stored in
.local/discovery/<ROM or BIOS SHA-256>/ and can feed a later offline preparation.
Mega-CD program RAM is captured as bounded 64 KiB physical pages with address and
hash identity. Linear Word RAM execution respects 2M ownership and 1M bank wiring;
cell-/dot-mapped executable views and unprepared variants remain explicit stops.
Rerun preparation and then launch again; the running
session never invokes a compiler to cover a missing instruction. last-frame.ppm
is a local diagnostic frame. last-audio.wav contains at most the first ten
seconds of generated 48 kHz stereo PCM; session-result.json records actual
retirement/output counters. These diagnostics are not distributed content.
Unknown banks, unprepared variants and unsupported hardware remain explicit
blockers; repeated preparation does not guarantee their resolution. In an
interactive AOT stop the machine freezes, saves diagnostics/backup RAM, and keeps
the last frame with a reason in the window title until you close it. It cannot
resume with the old native module. Headless runs still return code 3 immediately.

For an end-to-end regression after preparation (using your own matching ROM):

~~~powershell
python tests/native_smoke.py build/mdn-machine.exe "content/roms/mega-drive/your-game.md"
~~~

It checks actual native retirement, frames and PCM, rejects a changed ROM and
verifies that the original stayed intact. Its disposable files are bounded and
removed from .local/validation/. It does not establish hardware fidelity.

## Architecture, expansion and licensing

The [architecture](docs/architecture.md) preserves the seven logical boundaries
of x360-native, ps2-native, ps3-native and xone-native. [AGENTS.md](AGENTS.md) defines
maintenance rules; [deps.lock.json](deps.lock.json) fixes the hardware revision.

SVP, CD+32X, further 32X cartridges/revisions, additional regional/model revisions, portable/integrated variants
and Mega-Tech/Mega Play are planned and unqualified. Other CD games, full Sonic CD
campaigns, cell-/dot-mapped code and other banks still need validation. The provider's
CDD command model, seek timing, PCM/filter behavior and other hardware approximations
need conformance work; running the original BIOS does not certify drive-MCU firmware
execution or physical-console fidelity. No invented firmware, dashboard or hardware
is part of the design.

[Third-party notices](THIRD_PARTY_NOTICES.md) retain dependency terms. PicoDrive,
Genesis Plus GX and noncommercial parts of segagenesisrecomp are research
references only; none of their restricted source is integrated. Musashi is a
CPU reference, not the executor. No affiliation with Sega or related companies.
