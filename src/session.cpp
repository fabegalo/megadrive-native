#if __has_include(<native_achievements.hpp>)
#include <native_achievements.hpp>
#endif
#include <algorithm>
#include <array>
#include <chrono>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <sstream>
#include <set>
#include <thread>
#include <vector>
#include "host.hpp"
#include "aot.hpp"
#include "code_memory.hpp"
#include "disc_sectors.hpp"
#include <md/md.hpp>
#undef register
using namespace ares;
namespace mdn {
std::uint64_t m68k_retired = 0, sub68k_retired = 0, z80_retired = 0;
std::uint64_t shm_retired = 0, shs_retired = 0;
std::uint64_t fused_poll_instructions = 0;
bool blocked = false;
const char *missingCPU = "";
unsigned missingPC = 0;
std::filesystem::path prepared, discovery;
void capture(const std::string &prefix, const std::vector<unsigned char> &bytes) {
  auto file = discovery / (prefix + std::string(Hash::SHA256(bytes).digest().data()) + ".bin");
  if (std::filesystem::exists(file))
    return;
  std::uintmax_t size = 0;
  unsigned count = 0;
  for (auto &entry : std::filesystem::directory_iterator(discovery))
    if (entry.is_regular_file()) {
      size += entry.file_size();
      ++count;
    }
  if (count >= 200 || size + bytes.size() > 1024ull * 1024 * 1024) {
    std::cerr << "Discovery storage limit reached; capture omitted\n";
    return;
  }
  std::ofstream f(file, std::ios::binary);
  f.write((const char *)bytes.data(), bytes.size());
  if (!f)
    throw std::runtime_error("RAM capture write failed");
}
template <class Memory> void capturePage(const char *kind, unsigned address, const Memory &memory) {
  unsigned base = address & ~65535u;
  std::vector<unsigned char> bytes(65536);
  for (unsigned i = 0; i < 32768; ++i) {
    unsigned v = memory[(base >> 1) + i];
    bytes[i * 2] = v >> 8;
    bytes[i * 2 + 1] = v;
  }
  std::ostringstream prefix;
  prefix << kind << '-' << std::hex << std::setw(6) << std::setfill('0') << base << '-';
  capture(prefix.str(), bytes);
}
[[noreturn]] void missing(const char *name, std::uint32_t pc) {
  blocked = true;
  missingCPU = name;
  missingPC = pc;
  std::cerr << "AOT_MISS cpu=" << name << " pc=0x" << std::hex << pc << std::dec
            << "; no fallback executed\n";
  try {
    if (!std::strcmp(name, "z80")) {
      std::vector<unsigned char> bytes(8192);
      for (unsigned i = 0; i < 8192; i++)
        bytes[i] = MegaDrive::apu.ram[i];
      capture("z80-", bytes);
    } else if (!std::strcmp(name, "sh2-master") || !std::strcmp(name, "sh2-slave")) {
      auto address = pc & 0x1fffffff;
      if (pc >> 29 <= 1 && address >= 0x06000000 && address < 0x06040000)
        capturePage("sdram", address & 0x3ffff, MegaDrive::m32x.sdram);
      else if (pc >> 29 == ares::SH2::Area::Data) {
        auto &cpu = !std::strcmp(name, "sh2-master") ? MegaDrive::m32x.shm : MegaDrive::m32x.shs;
        std::vector<unsigned char> bytes(4096);
        for (unsigned i = 0; i < 4096; ++i)
          bytes[i] = cpu.cache.lines[i / 16].bytes[i % 16];
        capture("shcache-", bytes);
      }
    } else if (!std::strcmp(name, "sub68000")) {
      auto &m = MegaDrive::mcd;
      if (pc < 0x80000)
        capturePage("pram", pc, m.pram);
      else {
        auto offset = subWordCode(pc, m.io.wramMode, m.io.wramSwitch, m.io.wramSelect);
        if (offset != unmappedCode)
          capturePage("wram", offset, m.wram);
      }
    } else if (!std::strcmp(name, "68000")) {
      if (pc >= 0xe00000) {
        std::vector<unsigned char> bytes(65536);
        for (unsigned i = 0; i < 32768; i++) {
          auto v = MegaDrive::cpu.ram[i];
          bytes[i * 2] = v >> 8;
          bytes[i * 2 + 1] = v;
        }
        capture("m68k-", bytes);
      } else if (MegaDrive::MegaCD()) {
        auto address = pc & ~0x1c0000;
        if (address >= 0x020000 && address < 0x040000 && MegaDrive::mcd.io.request)
          capturePage("pram", (unsigned(MegaDrive::mcd.io.pramBank) << 17) | (address & 0x1ffff),
                      MegaDrive::mcd.pram);
        else {
          auto &m = MegaDrive::mcd;
          auto offset = mainWordCode(pc, m.io.wramMode, m.io.wramSwitch, m.io.wramSelect);
          if (offset != unmappedCode)
            capturePage("wram", offset, m.wram);
        }
      }
    }
  } catch (const std::exception &e) {
    std::cerr << "Capture failed: " << e.what() << '\n';
  }
  for (;;)
    MegaDrive::scheduler.exit(Event::Shutdown);
}
// Raw save bytes plus a sidecar naming their owner and the current/previous hashes. The sidecar
// is replaced first, so an interrupted save still leaves a pair that verifies.
struct SaveStore {
  std::filesystem::path path;
  std::string owner, onDisk, loadedHash;
  static std::string hash(std::span<const u8> bytes) { return Hash::SHA256(bytes).digest().data(); }
  std::filesystem::path meta() const { return std::filesystem::path(path).concat(".meta"); }
  std::vector<unsigned char> load(std::size_t size) {
    std::vector<unsigned char> bytes(size, 0xff);
    bool present = std::filesystem::exists(path);
    if (present) {
      if (std::filesystem::file_size(path) != size)
        throw std::runtime_error(path.filename().string() + " must have exactly " +
                                 std::to_string(size) + " bytes; original preserved");
      std::ifstream f(path, std::ios::binary);
      if (!f.read((char *)bytes.data(), size))
        throw std::runtime_error(path.filename().string() + " unreadable");
    }
    if (std::filesystem::exists(meta())) {
      std::ifstream f(meta());
      std::string tag, version, key, value, expected, previous, who;
      if (std::filesystem::file_size(meta()) > 1024 || !(f >> tag >> version) || tag != "mdn-save" ||
          version != "1")
        throw std::runtime_error("Unrecognized save integrity record " + meta().string());
      while (f >> key >> value)
        (key == "owner" ? who : key == "sha256" ? expected : key == "previous" ? previous : tag) = value;
      if (who != owner)
        throw std::runtime_error(path.filename().string() +
                                 " belongs to other content; original preserved");
      auto actual = hash(bytes);
      if (present ? actual != expected && actual != previous : previous != "-")
        throw std::runtime_error(path.filename().string() +
                                 " failed its integrity check; original preserved");
    }
    onDisk = present ? hash(bytes) : "";
    loadedHash = hash(bytes);
    return bytes;
  }
  // Returns the stored hash; identical contents are not rewritten.
  std::string store(std::span<const u8> bytes) {
    auto value = hash(bytes);
    if (value == onDisk)
      return value;
    std::filesystem::create_directories(path.parent_path());
    auto data = std::filesystem::path(path).concat(".pending");
    auto record = std::filesystem::path(meta()).concat(".pending");
    writeDurably(data, bytes.data(), bytes.size());
    auto text = "mdn-save 1\nowner " + owner + "\nsha256 " + value + "\nprevious " +
                (onDisk.empty() ? "-" : onDisk) + "\n";
    writeDurably(record, text.data(), text.size());
    replaceFile(record, meta());
    replaceFile(data, path);
    onDisk = value;
    return value;
  }
};
} // namespace mdn
struct Session : ares::Platform {
  mdn::Host host;
  std::vector<unsigned char> rom;
  std::vector<short> capturedAudio;
  unsigned audioStartFrame = 0;
  std::shared_ptr<vfs::directory> systemPak = std::make_shared<vfs::directory>();
  std::shared_ptr<vfs::directory> cartPak = std::make_shared<vfs::directory>();
  std::shared_ptr<vfs::directory> discPak = std::make_shared<vfs::directory>();
  Node::System node;
  std::vector<Node::Audio::Stream> streams;
  bool megaCD = false;
  bool mega32X = false;
  std::filesystem::path firmware[3], tmss;
  std::filesystem::path stateDirectory;
  std::string backupLoadedHash, backupHash;
  mdn::SaveStore save;
  std::string saveKind = "none", saveName;
  std::shared_ptr<vfs::directory> savePak;
  std::uint64_t cddaNonzero = 0, pcmNonzero = 0, pwmNonzero = 0;
  struct Press {
    unsigned first, last, port;
    std::string button;
  };
  std::vector<Press> recordedInput;
  std::string pad = "auto", pad2 = "auto";
  // Controller port of an input node: its peripheral hangs under "Controller Port 1/2";
  // the console's own Reset button reports as port 1, as before port 2 existed.
  std::map<const void *, unsigned> inputPorts;
  unsigned portOf(Node::Input::Input n) {
    auto known = inputPorts.find(n.get());
    if (known != inputPorts.end())
      return known->second;
    unsigned port = 1;
    for (auto p = n->parent().lock(); p; p = p->parent().lock())
      if (p->name() == "Controller Port 2")
        port = 2;
    return inputPorts[n.get()] = port;
  }
  explicit Session(bool h) : host(h) {}
  auto pak(Node::Object n) -> std::shared_ptr<vfs::directory> override {
    if (n->name() == "Mega CD Disc")
      return discPak;
    return n->name() == "Mega Drive Cartridge" ? cartPak : systemPak;
  }
  void attach(Node::Object n) override {
    if (auto s = n->cast<Node::Audio::Stream>()) {
      s->setResamplerFrequency(48000);
      streams.push_back(s);
    }
  }
  void video(Node::Video::Screen, const u32 *d, u32 p, u32 w, u32 h) override {
    host.video(d, p, w, h);
  }
  void input(Node::Input::Input n) override {
    if (auto b = n->cast<Node::Input::Button>()) {
      const unsigned port = portOf(n);
      bool value = host.button(n->name().data(), port);
      for (const auto &press : recordedInput)
        if (host.frames >= press.first && host.frames < press.last && press.port == port &&
            press.button == n->name().data())
          value = true;
      b->setValue(value);
    }
  }
  void loadInput(const std::filesystem::path &path) {
    std::ifstream f(path);
    if (!f)
      throw std::runtime_error("Input recording unreadable");
    const std::set<std::string> buttons = {"Up",    "Down",  "Left", "Right", "A", "B",   "C",
                                           "Start", "Reset", "X",    "Y",     "Z", "Mode"};
    std::string line;
    while (std::getline(f, line)) {
      if (line.find_first_not_of(" \t\r") == std::string::npos)
        continue;
      Press press;
      std::string extra;
      std::istringstream row(line);
      if (!(row >> press.first >> press.last >> press.button) || (row >> extra))
        throw std::runtime_error("Malformed controller input recording");
      // "P2.<button>" presses controller port 2; a bare name is port 1 (or console Reset).
      press.port = 1;
      if (press.button.starts_with("P2.")) {
        press.button.erase(0, 3);
        press.port = 2;
        if (press.button == "Reset")
          throw std::runtime_error("Invalid recorded controller input");
      }
      if (press.first >= press.last || press.last > 36000 || !buttons.contains(press.button) ||
          recordedInput.size() >= 10000)
        throw std::runtime_error("Invalid recorded controller input");
      recordedInput.push_back(press);
    }
    if (f.bad())
      throw std::runtime_error("Malformed controller input recording");
  }
  void audio(Node::Audio::Stream) override {
    if (streams.empty())
      return;
    for (;;) {
      for (auto &s : streams)
        if (!s->pending())
          return;
      double mix[2] = {};
      for (auto &s : streams) {
        double v[8] = {};
        unsigned c = s->read(v);
        if (std::abs(v[0]) >= 1.0 / 32767 || (c > 1 && std::abs(v[1]) >= 1.0 / 32767)) {
          if (s->name() == "CD-DA")
            ++cddaNonzero;
          if (s->name() == "PCM")
            ++pcmNonzero;
          if (s->name() == "PWM")
            ++pwmNonzero;
        }
        mix[0] += v[0];
        mix[1] += v[c > 1 ? 1 : 0];
      }
      short l = (short)std::clamp(mix[0] * 32767.0, -32768.0, 32767.0),
            r = (short)std::clamp(mix[1] * 32767.0, -32768.0, 32767.0);
      host.audio(l, r);
      if (host.frames >= audioStartFrame && capturedAudio.size() < 960000) {
        capturedAudio.push_back(l);
        capturedAudio.push_back(r);
      }
    }
  }
  void start(const std::filesystem::path &file, const std::filesystem::path &disc) {
    if (const char *value = std::getenv("MDN_POLL_ACCELERATION")) {
      if (std::strcmp(value, "0") && std::strcmp(value, "1"))
        throw std::runtime_error("MDN_POLL_ACCELERATION must be 0 or 1");
      mdn::poll_enabled = std::strcmp(value, "0") != 0;
    }
    std::ifstream f(file, std::ios::binary);
    if (!f)
      throw std::runtime_error("ROM unreadable");
    rom.assign(std::istreambuf_iterator<char>(f), {});
    if (Hash::SHA256(rom).digest() != mdn::rom_sha256())
      throw std::runtime_error("ROM hash differs from prepared module");
    const std::string profile = mdn::machine_profile();
    megaCD = profile.starts_with("mega-cd");
    mega32X = profile == "32x-ntsc-u";
    if (mega32X) {
      const char *names[] = {"vector.rom", "sh2.boot.mrom", "sh2.boot.srom"};
      const unsigned sizes[] = {256, 2048, 1024};
      for (unsigned role = 0; role < 3; ++role) {
        if (firmware[role].empty() || std::filesystem::file_size(firmware[role]) != sizes[role])
          throw std::runtime_error("32X requires three original boot ROMs of 256/2048/1024 bytes");
        std::ifstream input(firmware[role], std::ios::binary);
        std::vector<unsigned char> data(std::istreambuf_iterator<char>(input), {});
        if (data.size() != sizes[role] || Hash::SHA256(data).digest() != mdn::firmware_sha256(role))
          throw std::runtime_error("32X boot ROM hash differs from prepared module");
        systemPak->append(names[role], std::span<const u8>(data));
      }
    } else if (!firmware[0].empty() || !firmware[1].empty() || !firmware[2].empty())
      throw std::runtime_error("32X boot ROMs require a 32X native module");
    const bool tmssProfile = profile == "md-ntsc-u-tmss" || profile == "md-ntsc-j-tmss" ||
                             profile == "md-pal-tmss";
    if (tmssProfile) {
      if (tmss.empty() || std::filesystem::file_size(tmss) != 2048)
        throw std::runtime_error("TMSS profile requires the console's original 2048-byte TMSS ROM");
      std::ifstream input(tmss, std::ios::binary);
      std::vector<unsigned char> data(std::istreambuf_iterator<char>(input), {});
      if (data.size() != 2048 || Hash::SHA256(data).digest() != mdn::tmss_sha256())
        throw std::runtime_error("TMSS ROM hash differs from prepared module");
      systemPak->append("tmss.rom", std::span<const u8>(data));
    } else if (!tmss.empty())
      throw std::runtime_error("A TMSS ROM requires a TMSS native module");
    if (!disc.empty() && !megaCD)
      throw std::runtime_error("Disc requires a Mega-CD native module");
    if (megaCD) {
      systemPak->append("bios.rom", std::span<const u8>(rom));
      if (stateDirectory.empty())
        stateDirectory =
            mdn::prepared.parent_path().parent_path() / "state" / mdn::machine_profile();
      std::filesystem::create_directories(stateDirectory);
      save.path = stateDirectory / "backup.ram";
      save.owner = profile;
      auto bytes = save.load(8192);
      backupLoadedHash = save.loadedHash;
      saveKind = "mega-cd-backup-ram";
      saveName = "backup.ram";
      savePak = systemPak;
      systemPak->append("backup.ram", std::span<const u8>(bytes));
    } else {
      cartPak->setAttribute("title", "Original cartridge");
      cartPak->setAttribute("region", profile.starts_with("md-ntsc-j") ? "NTSC-J"
                                      : profile.starts_with("md-pal")  ? "PAL"
                                                                       : "NTSC-U");
      cartPak->setAttribute("bootable", "true");
      if (mega32X)
        cartPak->setAttribute("mega32x", "true");
      cartPak->append("program.rom", std::span<const u8>(rom));
      loadCartridgeSave();
    }
    ares::platform = this;
    // The provider models one Mega-CD unit; Model 1 and Model 2 differ here by their own BIOS.
    const char *system = megaCD && profile.ends_with("-ntsc-j") ? "[Sega] Mega CD (NTSC-J)"
                         : megaCD && profile.ends_with("-pal")  ? "[Sega] Mega CD (PAL)"
                         : megaCD                    ? "[Sega] Mega CD (NTSC-U)"
                         : mega32X                   ? "[Sega] Mega 32X (NTSC-U)"
                         : profile.starts_with("md-ntsc-j") ? "[Sega] Mega Drive (NTSC-J)"
                         : profile.starts_with("md-pal")    ? "[Sega] Mega Drive (PAL)"
                                                          : "[Sega] Mega Drive (NTSC-U)";
    if (!MegaDrive::load(node, system))
      throw std::runtime_error("machine load failed");
    MegaDrive::option("TMSS", tmssProfile ? "true" : "false");
    if (!disc.empty()) {
      auto image = vfs::cdrom::open(std::filesystem::absolute(disc).generic_string().c_str());
      if (!image)
        throw std::runtime_error("Cannot load CUE/BINARY disc");
      (void)image->data();
      // Verify the mounted bytes, including direct launches outside the CLI.
      auto saved = image->offset();
      for (auto sector = mdn::disc_sectors(); sector->sha256; ++sector) {
        auto offset = 2448ull * (CD::LeadInSectors + CD::LBAtoABA(sector->lba));
        if (offset + 2352 > image->size())
          throw std::runtime_error("Prepared CDC sector outside mounted disc");
        image->seek(offset, vfs::absolute);
        std::array<unsigned char, 2352> bytes;
        for (auto &byte : bytes)
          byte = image->read();
        if (Hash::SHA256(bytes).digest() != sector->sha256)
          throw std::runtime_error("Prepared CDC sector mismatch at LBA " + std::to_string(sector->lba));
      }
      image->seek(saved, vfs::absolute);
      discPak->setAttribute("title", disc.stem().string().c_str());
      discPak->append("cd.rom", image);
      MegaDrive::mcd.tray->allocate();
      MegaDrive::mcd.tray->connect();
      if (!MegaDrive::mcd.fd)
        throw std::runtime_error("Disc tray connection failed");
    }
    if (!megaCD) {
      MegaDrive::cartridgeSlot.port->allocate();
      MegaDrive::cartridgeSlot.port->connect();
    }
    // The six-button Fighting Pad by choice, or when the cartridge header lists device '6'.
    const bool headerSix = mega32X || (!megaCD && rom.size() >= 0x1a0 &&
                                       std::find(rom.begin() + 0x190, rom.begin() + 0x1a0, '6') !=
                                           rom.begin() + 0x1a0);
    bool six = pad == "6" || (pad == "auto" && headerSix);
    MegaDrive::controllerPort1.port->allocate(six ? "Fighting Pad" : "Control Pad");
    MegaDrive::controllerPort1.port->connect();
    // Port 2 holds a second pad unless explicitly left empty (an unconnected port reads $7F).
    if (pad2 != "none") {
      bool six2 = pad2 == "6" || (pad2 == "auto" && headerSix);
      MegaDrive::controllerPort2.port->allocate(six2 ? "Fighting Pad" : "Control Pad");
      MegaDrive::controllerPort2.port->connect();
    }
    node->power(false);
    if (six)
      host.status(std::string(mega32X ? "Original 32X" : "Original") + " | six-button pad");
  }
  // Board wiring comes from the prepared module, never from the command line.
  void loadCartridgeSave() {
    std::vector<std::string> f;
    std::istringstream in(mdn::cartridge_board());
    for (std::string part; std::getline(in, part, ':');)
      f.push_back(part);
    if (f.size() == 1 && f[0] == "none")
      return;
    if (f.size() == 1 && f[0] == "realtec" && !mega32X) {
      cartPak->setAttribute("board", "REALTEC");  // provider mapper; it has no save memory
      return;
    }
    bool sram = !f.empty() && f[0] == "sram";
    auto number = [&](unsigned i, unsigned limit) {
      std::size_t used = 0;
      auto v = std::stoul(f[i], &used);
      if (used != f[i].size() || v > limit)
        throw std::runtime_error("Invalid cartridge board descriptor");
      return (unsigned)v;
    };
    if (sram ? f.size() != 5 || (f[1] != "upper" && f[1] != "lower" && f[1] != "word") ||
                   (f[4] != "0" && f[4] != "1")
             : f.size() != 7 || f[0] != "eeprom")
      throw std::runtime_error("Invalid cartridge board descriptor");
    unsigned address = number(2, 0x3fffff), size = number(3, 65536);
    if (!size)
      throw std::runtime_error("Invalid cartridge board descriptor");
    if (stateDirectory.empty())
      stateDirectory = mdn::prepared.parent_path().parent_path() / "state" / "cartridge" /
                       mdn::rom_sha256();
    saveKind = sram ? "sram" : "eeprom";
    saveName = sram ? "save.ram" : "save.eeprom";
    save.path = stateDirectory / saveName;
    save.owner = mdn::rom_sha256();
    auto bytes = save.load(size);
    backupLoadedHash = save.loadedHash;
    savePak = cartPak;
    cartPak->append(saveName.c_str(), std::span<const u8>(bytes));
    auto file = cartPak->read(saveName.c_str());
    file->setAttribute("mode", f[1].c_str());
    file->setAttribute("address", address);
    if (sram)
      file->setAttribute("enable", f[4] == "1");
    else
      for (unsigned i = 4; i < 7; ++i)
        file->setAttribute(i == 4 ? "rsda" : i == 5 ? "wsda" : "wscl", number(i, 15));
  }
  // Battery memory persists at normal shutdown, AOT stops and periodically while running.
  void saveState() {
    if (!savePak)
      return;
    node->save();
    auto bytes = savePak->read(saveName.c_str());
    backupHash = save.store(std::span<const u8>(bytes->data(), bytes->size()));
  }
  void saveAudio() {
    std::ofstream f(mdn::prepared / "last-audio.wav", std::ios::binary);
    auto le = [&](unsigned v, unsigned n) {
      for (unsigned i = 0; i < n; i++)
        f.put((char)(v >> (8 * i)));
    };
    f.write("RIFF", 4);
    le(36 + capturedAudio.size() * 2, 4);
    f.write("WAVEfmt ", 8);
    le(16, 4);
    le(1, 2);
    le(2, 2);
    le(48000, 4);
    le(192000, 4);
    le(4, 2);
    le(16, 2);
    f.write("data", 4);
    le(capturedAudio.size() * 2, 4);
    for (auto v : capturedAudio)
      le((unsigned short)v, 2);
  }
  void saveFrame() {
    if (host.pixels.empty())
      return;
    std::ofstream f(mdn::prepared / "last-frame.ppm", std::ios::binary);
    f << "P6\n" << host.width << ' ' << host.height << "\n255\n";
    for (auto p : host.pixels) {
      char rgb[3] = {(char)(p >> 16), (char)(p >> 8), (char)p};
      f.write(rgb, 3);
    }
  }
  std::string sh2StateHash() {
    if (!mega32X)
      return "";
    serializer state;
    for (auto *c : {&MegaDrive::m32x.shm, &MegaDrive::m32x.shs}) {
      c->SH2::serialize(state);
      auto clock = c->clock();
      state(clock);
      state(c->cyclesUntilSh2Sync);
      state(c->cyclesUntilM68kSync);
      state(c->irq.pwm.active);
      state(c->irq.pwm.enable);
      state(c->irq.cmd.active);
      state(c->irq.cmd.enable);
      state(c->irq.hint.active);
      state(c->irq.hint.enable);
      state(c->irq.vint.active);
      state(c->irq.vint.enable);
      state(c->irq.vres.active);
      state(c->irq.vres.enable);
    }
    state(MegaDrive::m32x.sdram);
    state(MegaDrive::m32x.communication);
    state(MegaDrive::m32x.vdp.framebufferWait);
    return Hash::SHA256(std::span<const u8>(state.data(), state.size())).digest().data();
  }
};
int main(int argc, char **argv) {
  try {
    if (argc == 2 && std::string(argv[1]) == "--version") {
      std::cout << "megadrive-native " << MDN_VERSION << '\n';
      return 0;
    }
    if (argc < 3)
      throw std::runtime_error("usage: mdn-machine ROM prepared-directory "
                               "[--headless] [--frames N] [--state-dir PATH]");
    bool headless = false;
    unsigned limit = 0;
    std::filesystem::path stateDirectory;
    std::filesystem::path inputRecording;
    std::string pad = "auto", pad2 = "auto", keymap;
    std::filesystem::path disc;
    std::filesystem::path firmware[3], tmss;
    unsigned audioStartFrame = 0;
    for (int i = 3; i < argc; i++) {
      if (std::string(argv[i]) == "--headless")
        headless = true;
      else if (std::string(argv[i]) == "--frames" && i + 1 < argc) {
        std::string value = argv[++i];
        std::size_t consumed;
        auto frames = std::stoul(value, &consumed);
        if (consumed != value.size() || frames > 36000)
          throw std::runtime_error("Frame limit must be 0..36000");
        limit = (unsigned)frames;
      } else if (std::string(argv[i]) == "--state-dir" && i + 1 < argc)
        stateDirectory = std::filesystem::u8path(argv[++i]);
      else if (std::string(argv[i]) == "--pad" && i + 1 < argc) {
        pad = argv[++i];
        if (pad != "auto" && pad != "3" && pad != "6")
          throw std::runtime_error("--pad must be auto, 3 or 6");
      } else if (std::string(argv[i]) == "--pad2" && i + 1 < argc) {
        pad2 = argv[++i];
        if (pad2 != "auto" && pad2 != "3" && pad2 != "6" && pad2 != "none")
          throw std::runtime_error("--pad2 must be auto, 3, 6 or none");
      } else if (std::string(argv[i]) == "--keymap" && i + 1 < argc) {
        keymap = argv[++i];
      } else if (std::string(argv[i]) == "--input-script" && i + 1 < argc)
        inputRecording = std::filesystem::u8path(argv[++i]);
      else if (std::string(argv[i]) == "--disc" && i + 1 < argc)
        disc = std::filesystem::u8path(argv[++i]);
      else if (std::string(argv[i]) == "--firmware-vector" && i + 1 < argc)
        firmware[0] = std::filesystem::u8path(argv[++i]);
      else if (std::string(argv[i]) == "--firmware-master" && i + 1 < argc)
        firmware[1] = std::filesystem::u8path(argv[++i]);
      else if (std::string(argv[i]) == "--firmware-tmss" && i + 1 < argc)
        tmss = std::filesystem::u8path(argv[++i]);
      else if (std::string(argv[i]) == "--firmware-slave" && i + 1 < argc)
        firmware[2] = std::filesystem::u8path(argv[++i]);
      else if (std::string(argv[i]) == "--audio-start-frame" && i + 1 < argc) {
        std::string value = argv[++i];
        std::size_t consumed;
        auto frame = std::stoul(value, &consumed);
        if (consumed != value.size() || frame > 36000)
          throw std::runtime_error("Audio capture frame must be 0..36000");
        audioStartFrame = (unsigned)frame;
      } else
        throw std::runtime_error("unknown session argument");
    }
    mdn::prepared = std::filesystem::u8path(argv[2]);
    mdn::discovery = mdn::prepared.parent_path().parent_path() / "discovery" / mdn::rom_sha256();
    std::filesystem::create_directories(mdn::discovery);
    Session session(headless);
    session.pad = pad;
    session.pad2 = pad2;
    // BUTTON=VK pairs separated by commas (P2.BUTTON for port 2); unknown buttons and codes are
    // rejected.
    std::istringstream bindings(keymap);
    for (std::string pair; std::getline(bindings, pair, ',');) {
      auto at = pair.find('=');
      std::size_t used = 0;
      int code = 0;
      if (at != std::string::npos && at + 1 < pair.size() && std::isdigit((unsigned char)pair[at + 1]))
        code = std::stoi(pair.substr(at + 1), &used);
      std::string button = at == std::string::npos ? pair : pair.substr(0, at);
      auto *map = &session.host.keys;
      if (button.starts_with("P2.")) {
        button.erase(0, 3);
        map = &session.host.keys2;
      }
      if (!code || !map->contains(button) || used != pair.size() - at - 1 || code > 254)
        throw std::runtime_error("Invalid --keymap entry: " + pair);
      (*map)[button] = code;
    }
    std::copy(std::begin(firmware), std::end(firmware), std::begin(session.firmware));
    session.tmss = tmss;
    session.stateDirectory = stateDirectory;
    session.audioStartFrame = audioStartFrame;
    if (!inputRecording.empty())
      session.loadInput(inputRecording);
    session.start(std::filesystem::u8path(argv[1]), disc);
#if __has_include(<native_achievements.hpp>)
    native_ra::Session achievements;
    if (!headless && !limit && inputRecording.empty() && !session.megaCD && !session.mega32X)
      achievements.start(native_ra::Console::MegaDrive, "cartridge.md", session.rom.data(), session.rom.size());
#endif
    auto start = std::chrono::steady_clock::now();
    while (!mdn::blocked && session.host.poll() && (!limit || session.host.frames < limit)) {
      session.node->run();
#if __has_include(<native_achievements.hpp>)
      // Genesis Plus GX exposes the native 16-bit work RAM layout on Windows.
      auto& ram = MegaDrive::cpu.ram;
      static_assert(sizeof(*ram.data()) == 2);
      if (!mdn::blocked && ram.size() == 32768)
        achievements.frame({reinterpret_cast<const std::uint8_t*>(ram.data()), 65536});
#endif
      if (session.host.frames % 60 == 0)
        session.saveState();
    }
    session.saveFrame();
    session.saveAudio();
    session.saveState();
    auto &h = session.host;
    std::ostringstream result;
    result << "{\"version\":\"" << MDN_VERSION << "\",\"blocked\":" << (mdn::blocked ? "true" : "false") << ",\"frames\":" << h.frames
           << ",\"recent_fps\":" << h.recent_fps << ",\"m68k_native\":" << mdn::m68k_retired
           << ",\"z80_native\":" << mdn::z80_retired << ",\"sub68k_native\":" << mdn::sub68k_retired
           << ",\"sh2_master_native\":" << mdn::shm_retired
           << ",\"sh2_slave_native\":" << mdn::shs_retired
           << ",\"sh2_poll_iterations\":" << mdn::poll_iterations
           << ",\"sh2_cached_poll_instructions\":" << mdn::cached_poll_instructions
           << ",\"sh2_fused_poll_instructions\":" << mdn::fused_poll_instructions
           << ",\"sh2_state_sha256\":\"" << session.sh2StateHash() << '"'
           << ",\"m68k_pc\":" << ((unsigned(MegaDrive::cpu.r.pc) - 4) & 0xffffff)
           << ",\"sh2_master_pc\":"
           << (session.mega32X ? unsigned(MegaDrive::m32x.shm.regs.PC) - 4 : 0)
           << ",\"sh2_slave_pc\":"
           << (session.mega32X ? unsigned(MegaDrive::m32x.shs.regs.PC) - 4 : 0)
           << ",\"m32x_video_mode\":" << (session.mega32X ? unsigned(MegaDrive::m32x.vdp.mode) : 0)
           << ",\"pwm_nonzero\":" << session.pwmNonzero
           << ",\"cdda_nonzero\":" << session.cddaNonzero
           << ",\"audio_capture_start_frame\":" << session.audioStartFrame
           << ",\"captured_audio_frames\":" << session.capturedAudio.size() / 2
           << ",\"pcm_nonzero\":" << session.pcmNonzero << ",\"save_kind\":\"" << session.saveKind
           << "\",\"backup_loaded_sha256\":\""
           << session.backupLoadedHash << "\",\"backup_sha256\":\"" << session.backupHash << '"'
           << ",\"audio_samples\":" << h.samples << ",\"nonzero_audio\":" << h.nonzero_audio
           << ",\"input_polls\":" << h.input_polls << ",\"elapsed_ms\":"
           << std::chrono::duration_cast<std::chrono::milliseconds>(
                  std::chrono::steady_clock::now() - start)
                  .count()
           << "}\n";
    std::cout << result.str() << std::flush;
    std::ofstream(mdn::prepared / "session-result.json") << result.str();
    if (mdn::blocked && !headless) {
      std::ostringstream title;
      title << "AOT STOP " << mdn::missingCPU << " @ 0x" << std::hex << mdn::missingPC
            << " | Offline preparation required; close to restart";
      session.host.status(title.str());
      std::cerr << "AOT_WINDOW_HOLD: CPU clocks stopped; close window to exit\n";
      while (session.host.poll())
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    session.node->unload();
    ares::platform = nullptr;
    if (!headless)
      std::cerr << "WINDOW_EXIT reason=" << session.host.closeReason() << '\n';
    if (!h.error.empty())
      std::cerr << h.error << '\n';
    return mdn::blocked ? 3 : (!h.error.empty() ? 1 : 0);
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
