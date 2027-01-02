# megadrive-native

[Português (Brasil)](README.pt-BR.md) · [Setup guide](https://fabegalo.github.io/native-projects/tutorials/#megadrive-native) · [Downloads](https://github.com/fabegalo/megadrive-native/releases)

Prepare a Mega Drive (Genesis) or 32X cartridge or a Mega-CD disc offline, then run its code natively on your computer.

<p align="center">
  <img src="docs/assets/golden-axe.png" width="320" height="240" alt="A warrior with a sword on the forest path in Golden Axe" />
  <img src="docs/launcher-library.png" width="380" alt="Launcher library with covers for Golden Axe, Mortal Kombat II and Sonic CD" /><br />
  <sub>Golden Axe · In-game scene and the Windows launcher library before preparation.</sub>
</p>

## Download and install

1. Get the [Windows package](https://github.com/fabegalo/megadrive-native/releases), compare its SHA-256 with the published digest and extract it to a folder you own. The binaries are unsigned.
2. Open megadrive-native.exe. Python, CMake and Ninja are included. The first preparation downloads and verifies LLVM 23.1.7 on Windows. When preparing the first game, approve setup of missing Microsoft components. Interactive play needs audio output.
3. In **Library**, add your raw `.md`, `.gen`, `.bin` or `.32x` cartridge, or a `.cue` file with its `BINARY` tracks. For Mega-CD and 32X, add your own boot images in **BIOS**. Games and firmware are not included.
4. Choose **Prepare**, then **Play**. The first build can take several minutes. Select a three- or six-button pad in **Settings → Controls**. Close the session window to write the save.

The launcher looks up missing covers on Libretro and caches them for offline use. Local images take priority. Disable downloads in **Settings**. For Mega-CD, use the regional catalog name for the CUE file.

**RetroAchievements** is optional in launcher builds for Windows, Linux and macOS. Sign in under **Settings → RetroAchievements → Account** for casual mode on supported cartridges. Preparation uses the bundled library.

## Compatibility by system

| System | What you need | Windows x64 results |
| --- | --- | --- |
| Mega Drive / Genesis | No BIOS for standard cartridges | *Golden Axe* (World, Rev A) ran on the NTSC-U profile. |
| Mega-CD / Sega CD | Original 128 KiB Model 1 BIOS for the disc region | USA 1.10, Japan 1.00p and Europe 1.00 booted. *Sonic CD* still stops during a fresh run. |
| 32X | 68000 vector ROM (256 bytes) and both SH-2 boot ROMs (2 KiB master, 1 KiB slave) in one folder | *Mortal Kombat II* reached combat and responded to input. The portable package ran below 60 fps. |

Full campaigns and physical controllers remain unverified. Windows ARM64, Linux and macOS lack equivalent interactive validation. See [profiles](docs/architecture.md#profiles-and-expansion-plan) and [test evidence](docs/architecture.md#validation-and-provenance).

<details>
<summary>Preparation stops, saves and updates</summary>

- **AOT_MISS** means the session reached code it had not prepared. Choose **Prepare** again and retry. Some games need multiple passes. There is no live compilation.
- For *Sonic CD*, start the BIOS without a disc and initialize **new** backup RAM in its menu. Formatting existing backup RAM erases its saves.
- Use **Save data** to export or import SRAM, EEPROM or backup RAM. Imports must match the previous size and keep a `.bak` copy. The Windows package stores data under `%LOCALAPPDATA%\megadrive-native` unless you set `MDN_DATA_DIR`. Check **About** for updates and extract new versions separately.

</details>

## Build from source

<details>
<summary>Windows x64 · toolchain and commands</summary>

Use an x64 developer shell with Git, Python 3.10+, Ninja, the Windows SDK and MSVC libraries. The bootstrap script verifies CMake 4.5.2 and CTest. CMake downloads and verifies LLVM 23.1.7 automatically. The desktop launcher is optional.

```powershell
git clone --recurse-submodules https://github.com/fabegalo/megadrive-native.git
cd megadrive-native
$tools = python scripts/bootstrap_cmake.py
if ($LASTEXITCODE) { throw "CMake bootstrap failed" }
& "$tools/cmake" -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
& "$tools/cmake" --build build --parallel 3
& "$tools/ctest" --test-dir build --output-on-failure
python scripts/megadrive.py import "game.md"
python scripts/megadrive.py play "game.md"
```

Use your own file path. Run `python scripts/megadrive.py --help` for additional profiles and options.

To build with RetroAchievements, install the [optional SDK](https://github.com/fabegalo/native-achievements/tree/42862c413ccb1176c8495c46a29fd45ae7f65c5a), configure CMake with `-DNativeAchievements_DIR=<SDK folder>` and sign in under Settings. Casual mode supports compatible cartridges. It excludes Mega-CD, 32X and SRAM.

</details>

## Credits and license

[Architecture](docs/architecture.md) · Hardware based on [ares](https://github.com/ares-emulator/ares) · [BSD-3-Clause](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

Independent project, unaffiliated with SEGA.
