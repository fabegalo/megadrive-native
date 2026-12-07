#include <algorithm>
#include <chrono>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <vector>
#include "host.hpp"
#include "aot.hpp"
#include <md/md.hpp>
#undef register
using namespace ares;
namespace mdn {
std::uint64_t m68k_retired = 0, z80_retired = 0;
bool blocked = false;
std::filesystem::path prepared, discovery;
[[noreturn]] void missing(const char *name, std::uint32_t pc) {
  blocked = true;
  std::cerr << "AOT_MISS cpu=" << name << " pc=0x" << std::hex << pc << std::dec
            << "; no fallback executed\n";
  if (!std::strcmp(name, "z80")) {
    std::vector<unsigned char> bytes(8192);
    for (unsigned i = 0; i < 8192; i++)
      bytes[i] = MegaDrive::apu.ram[i];
    auto hash = Hash::SHA256(bytes).digest();
    std::ofstream f(discovery / ("z80-" + std::string(hash.data()) + ".bin"), std::ios::binary);
    f.write((const char *)bytes.data(), bytes.size());
  } else if (!std::strcmp(name, "68000")) {
    if (pc >= 0xff0000) {
      std::vector<unsigned char> bytes(65536);
      for (unsigned i = 0; i < 32768; i++) {
        auto v = MegaDrive::cpu.ram[i];
        bytes[i * 2] = v >> 8;
        bytes[i * 2 + 1] = v;
      }
      auto hash = Hash::SHA256(bytes).digest();
      std::ofstream f(discovery / ("m68k-" + std::string(hash.data()) + ".bin"), std::ios::binary);
      f.write((const char *)bytes.data(), bytes.size());
    }
  }
  for (;;)
    MegaDrive::scheduler.exit(Event::Shutdown);
}
} // namespace mdn
struct Session : ares::Platform {
  mdn::Host host;
  std::vector<unsigned char> rom;
  std::vector<short> capturedAudio;
  std::shared_ptr<vfs::directory> systemPak = std::make_shared<vfs::directory>();
  std::shared_ptr<vfs::directory> cartPak = std::make_shared<vfs::directory>();
  Node::System node;
  std::vector<Node::Audio::Stream> streams;
  explicit Session(bool h) : host(h) {}
  auto pak(Node::Object n) -> std::shared_ptr<vfs::directory> override {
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
    if (auto b = n->cast<Node::Input::Button>())
      b->setValue(host.button(n->name().data()));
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
        mix[0] += v[0];
        mix[1] += v[c > 1 ? 1 : 0];
      }
      short l = (short)std::clamp(mix[0] * 32767.0, -32768.0, 32767.0),
            r = (short)std::clamp(mix[1] * 32767.0, -32768.0, 32767.0);
      host.audio(l, r);
      if (capturedAudio.size() < 960000) {
        capturedAudio.push_back(l);
        capturedAudio.push_back(r);
      }
    }
  }
  void start(const std::filesystem::path &file) {
    std::ifstream f(file, std::ios::binary);
    if (!f)
      throw std::runtime_error("ROM unreadable");
    rom.assign(std::istreambuf_iterator<char>(f), {});
    if (Hash::SHA256(rom).digest() != mdn::rom_sha256())
      throw std::runtime_error("ROM hash differs from prepared module");
    cartPak->setAttribute("title", "Original cartridge");
    cartPak->setAttribute("region", "NTSC-U");
    cartPak->setAttribute("bootable", "true");
    cartPak->append("program.rom", std::span<const u8>(rom));
    ares::platform = this;
    if (!MegaDrive::load(node, "[Sega] Mega Drive (NTSC-U)"))
      throw std::runtime_error("machine load failed");
    MegaDrive::option("TMSS", "false");
    MegaDrive::cartridgeSlot.port->allocate();
    MegaDrive::cartridgeSlot.port->connect();
    MegaDrive::controllerPort1.port->allocate("Control Pad");
    MegaDrive::controllerPort1.port->connect();
    node->power(false);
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
};
int main(int argc, char **argv) {
  try {
    if (argc < 3)
      throw std::runtime_error("usage: mdn-machine ROM prepared-directory "
                               "expected-sha256 [--headless] [--frames N]");
    bool headless = false;
    unsigned limit = 0;
    for (int i = 3; i < argc; i++) {
      if (std::string(argv[i]) == "--headless")
        headless = true;
      else if (std::string(argv[i]) == "--frames" && i + 1 < argc)
        limit = std::stoul(argv[++i]);
      else
        throw std::runtime_error("unknown session argument");
    }
    mdn::prepared = std::filesystem::u8path(argv[2]);
    mdn::discovery = mdn::prepared.parent_path().parent_path() / "discovery" / mdn::rom_sha256();
    std::filesystem::create_directories(mdn::discovery);
    Session session(headless);
    session.start(std::filesystem::u8path(argv[1]));
    auto start = std::chrono::steady_clock::now();
    while (!mdn::blocked && session.host.poll() && (!limit || session.host.frames < limit))
      session.node->run();
    session.saveFrame();
    session.saveAudio();
    session.node->unload();
    ares::platform = nullptr;
    auto &h = session.host;
    std::ostringstream result;
    result << "{\"blocked\":" << (mdn::blocked ? "true" : "false") << ",\"frames\":" << h.frames
           << ",\"m68k_native\":" << mdn::m68k_retired << ",\"z80_native\":" << mdn::z80_retired
           << ",\"audio_samples\":" << h.samples << ",\"nonzero_audio\":" << h.nonzero_audio
           << ",\"input_polls\":" << h.input_polls << ",\"elapsed_ms\":"
           << std::chrono::duration_cast<std::chrono::milliseconds>(
                  std::chrono::steady_clock::now() - start)
                  .count()
           << "}\n";
    std::cout << result.str();
    std::ofstream(mdn::prepared / "session-result.json") << result.str();
    if (!h.error.empty())
      std::cerr << h.error << '\n';
    return mdn::blocked ? 3 : (!h.error.empty() ? 1 : 0);
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
