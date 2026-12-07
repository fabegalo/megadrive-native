#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <utility>
#include <vector>
#include "aot.hpp"
#include "m68k-native.inc"
#undef register
namespace mdn {
[[noreturn]] void missing(const char *, std::uint32_t) { std::abort(); }
} // namespace mdn
namespace ares {
struct Decoder : M68000 {
  std::vector<std::string> text = std::vector<std::string>(65536);
  std::vector<unsigned char> rom;
  Decoder();
  unsigned next() const { return _pc; }
  void idle(u32) override {}
  void wait(u32) override {}
  n16 read(n1, n1, n24 a, n16 = 0) override {
    auto p = (unsigned)a;
    return p + 1 < rom.size() ? (rom[p] << 8 | rom[p + 1]) : 0;
  }
  void write(n1, n1, n24, n16) override {}
  static std::string arg(DataRegister v) {
    return "ares::M68000::DataRegister{" + std::to_string((unsigned)v.number) + "}";
  }
  static std::string arg(AddressRegister v) {
    return "ares::M68000::AddressRegister{" + std::to_string((unsigned)v.number) + "}";
  }
  static std::string arg(EffectiveAddress v) {
    unsigned m = v.mode;
    unsigned r = v.reg;
    return "ares::M68000::EffectiveAddress{" + std::to_string(m >= 7 ? 7 : m) + "," +
           std::to_string(r) + "}";
  }
  template <class T> static std::string arg(T v) { return std::to_string((unsigned)v); }
  template <class... T> static std::string make(const char *n, T... v) {
    std::string s = "cpu.instruction";
    s += n;
    s += '(';
    bool comma = false;
    ((s += (std::exchange(comma, true) ? "," : "") + arg(v)), ...);
    return s + ");";
  }
};
#include "decoder.inc"
} // namespace ares
int main(int argc, char **argv) {
  try {
    if (argc < 3)
      throw std::runtime_error("usage: mdn-codegen ROM output-directory");
    auto d = std::make_unique<ares::Decoder>();
    std::ifstream in(std::filesystem::u8path(argv[1]), std::ios::binary);
    if (!in)
      throw std::runtime_error("ROM unreadable");
    d->rom.assign(std::istreambuf_iterator<char>(in), {});
    if (d->rom.size() < 512 || d->rom.size() > 4 * 1024 * 1024 || d->rom.size() % 2)
      throw std::runtime_error("expected raw cartridge, 512 bytes..4 MiB, even size");
    auto word = [&](unsigned p) { return unsigned(d->rom[p] << 8 | d->rom[p + 1]); };
    auto lng = [&](unsigned p) { return word(p) * 65536u + word(p + 2); };
    std::map<unsigned, unsigned> ops;
    // Every aligned ROM address can be an indirect branch target on an MC68000.
    for (unsigned pc = 0; pc + 1 < d->rom.size(); pc += 2)
      ops[pc] = word(pc);
    auto out = std::filesystem::u8path(argv[2]);
    std::filesystem::create_directories(out);
    std::vector<std::vector<unsigned char>> ramImages;
    if (argc > 3)
      for (auto &file : std::filesystem::directory_iterator(std::filesystem::u8path(argv[3]))) {
        if (file.path().filename().string().starts_with("m68k-") &&
            file.path().extension() == ".bin") {
          std::ifstream f(file.path(), std::ios::binary);
          std::vector<unsigned char> b(std::istreambuf_iterator<char>(f), {});
          if (b.size() != 65536)
            throw std::runtime_error("invalid captured 68000 RAM image");
          ramImages.push_back(std::move(b));
        }
      }
    std::ofstream cpp(out / "m68k.cpp");
    std::ofstream native(out / "m68k-ops.cpp");
    native << "// Local native operations; do not distribute.\n#include "
              "<md/md.hpp>\n#include \"aot.hpp\"\n#include "
              "\"m68k-native.inc\"\nusing namespace ares;using namespace "
              "ares::MegaDrive;\n";
    cpp << "// Local translation of user content. Do not distribute.\n#include "
           "<md/md.hpp>\n#include \"aot.hpp\"\nusing namespace ares;using "
           "namespace ares::MegaDrive;\n";
    std::set<unsigned> shapes;
    for (auto [pc, op] : ops)
      shapes.insert(op);
    for (auto &b : ramImages)
      for (unsigned i = 0; i < 65536; i += 2)
        shapes.insert((b[i] << 8) | b[i + 1]);
    for (auto op : shapes)
      cpp << "void mdn68k_" << op << "();\n";
    for (auto op : shapes) {
      auto s = d->text[op];
      for (auto [from, to] : {std::pair{"<Byte>", "<ares::M68000::Byte>"},
                              std::pair{"<Word>", "<ares::M68000::Word>"},
                              std::pair{"<Long>", "<ares::M68000::Long>"}}) {
        size_t p;
        while ((p = s.find(from)) != std::string::npos)
          s.replace(p, std::char_traits<char>::length(from), to);
      }
      native << "void mdn68k_" << op << "(){cpu.r.ird=" << op << ";" << s << "}\n";
    }
    cpp << "struct Entry{unsigned opcode;void(*run)();};static const Entry "
           "entries[]={\n";
    for (auto [pc, op] : ops)
      cpp << "{" << op << ",mdn68k_" << op << "},\n";
    cpp << "};\n";
    for (unsigned n = 0; n < ramImages.size(); n++) {
      cpp << "static const Entry ram" << n << "[]={\n";
      auto &b = ramImages[n];
      for (unsigned i = 0; i < 65536; i += 2) {
        auto op = (b[i] << 8) | b[i + 1];
        cpp << "{" << op << ",mdn68k_" << op << "},\n";
      }
      cpp << "};\n";
    }
    cpp << "static const Entry* ramModules[]={";
    for (unsigned n = 0; n < ramImages.size(); n++)
      cpp << "ram" << n << ",";
    cpp << "nullptr};\n";
    cpp << "const char* mdn::rom_sha256(){return \"" << nall::Hash::SHA256(d->rom).digest().data()
        << "\";}\nvoid "
           "mdn::step_m68k(){if(cpu.r.stop){cpu.wait(1);return;}unsigned "
           "pc=(cpu.r.pc-4)&0xffffff;if(pc&1)mdn::missing(\"68000\",pc);const "
           "Entry* e=nullptr;if(pc/2<std::size(entries))e=&entries[pc/2];else "
           "if(pc>=0xff0000){for(auto "
           "p:ramModules)if(p&&p[(pc&65535)/"
           "2].opcode==cpu.r.ir){e=&p[(pc&65535)/"
           "2];break;}}if(!e||e->opcode!=cpu.r.ir)mdn::missing(\"68000\",pc);++"
           "m68k_retired;e->run();}\n";
    std::cout << "68000: " << ops.size() << " statically translated instruction entries\n";
    return 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
