#include <algorithm>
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
    if (d->rom.size() < 512 || d->rom.size() > 8 * 1024 * 1024 || d->rom.size() % 2)
      throw std::runtime_error("expected raw cartridge, 512 bytes..8 MiB, even size");
    auto word = [&](unsigned p) { return unsigned(d->rom[p] << 8 | d->rom[p + 1]); };
    std::map<unsigned, unsigned> ops;
    // Every aligned ROM address can be an indirect branch target on an MC68000.
    for (unsigned pc = 0; pc + 1 < d->rom.size(); pc += 2)
      ops[pc] = word(pc);
    auto out = std::filesystem::u8path(argv[2]);
    std::filesystem::create_directories(out);
    const std::string profile = argc > 4 ? argv[4] : "md-ntsc-u-no-tmss";
    if (profile != "md-ntsc-u-no-tmss" && profile != "md-ntsc-j-no-tmss" &&
        profile != "md-pal-no-tmss" && profile != "mega-cd-ntsc-u" &&
        profile != "mega-cd-ntsc-j" && profile != "mega-cd-pal" && profile != "32x-ntsc-u")
      throw std::runtime_error("unsupported machine profile");
    // Cartridge save wiring travels with the module: "none", "sram:mode:address:size:enable"
    // or "eeprom:chip:address:size:rsda:wsda:wscl" (validated again by the session).
    const std::string board = argc > 5 ? argv[5] : "none";
    if (board.find_first_not_of("abcdefghijklmnopqrstuvwxyzACMX0123456789:") != std::string::npos ||
        !(board == "none" || board.starts_with("sram:") || board.starts_with("eeprom:")) ||
        (profile.starts_with("mega-cd-") && board != "none"))
      throw std::runtime_error("invalid cartridge board descriptor");
    std::vector<unsigned char> vectors;
    if (profile == "32x-ntsc-u") {
      if (argc != 7)
        throw std::runtime_error("32X requires original vector ROM");
      std::ifstream input(std::filesystem::u8path(argv[6]), std::ios::binary);
      vectors.assign(std::istreambuf_iterator<char>(input), {});
      if (vectors.size() != 256)
        throw std::runtime_error("32X vector ROM must be 256 bytes");
    }
    struct Image {
      unsigned base;
      std::vector<unsigned char> bytes;
    };
    std::vector<std::vector<unsigned char>> ramImages;
    std::vector<Image> pramImages;
    std::vector<Image> wramImages;
    std::vector<std::filesystem::path> files;
    if (argc > 3)
      for (auto &file : std::filesystem::directory_iterator(std::filesystem::u8path(argv[3])))
        files.push_back(file.path());
    std::sort(files.begin(), files.end());
    for (auto &file : files) {
      const auto name = file.filename().string();
      if ((name.starts_with("m68k-") || name.starts_with("pram-") || name.starts_with("wram-")) &&
          file.extension() == ".bin") {
        std::ifstream f(file, std::ios::binary);
        std::vector<unsigned char> b(std::istreambuf_iterator<char>(f), {});
        if (b.size() != 65536)
          throw std::runtime_error("invalid captured 68000 RAM image");
        if (name.starts_with("pram-") || name.starts_with("wram-")) {
          auto base = std::stoul(name.substr(5, 6), nullptr, 16);
          bool program = name.starts_with("pram-");
          if (base % 65536 || base >= (program ? 524288 : 262144))
            throw std::runtime_error("invalid expansion RAM page");
          (program ? pramImages : wramImages).push_back({(unsigned)base, std::move(b)});
        } else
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
           "<md/md.hpp>\n#include \"aot.hpp\"\n#include \"code_memory.hpp\"\nusing namespace "
           "ares;using "
           "namespace ares::MegaDrive;\n";
    // Prepare semantic operations once; only address-bound image entries may invoke them.
    std::set<unsigned> shapes;
    for (unsigned op = 0; op < 65536; ++op)
      shapes.insert(op);
    for (auto op : shapes)
      cpp << "void mdn68k_" << op << "(ares::M68000&);\n";
    for (auto op : shapes) {
      auto s = d->text[op];
      for (auto [from, to] : {std::pair{"<Byte>", "<ares::M68000::Byte>"},
                              std::pair{"<Word>", "<ares::M68000::Word>"},
                              std::pair{"<Long>", "<ares::M68000::Long>"}}) {
        size_t p;
        while ((p = s.find(from)) != std::string::npos)
          s.replace(p, std::char_traits<char>::length(from), to);
      }
      native << "void mdn68k_" << op << "(ares::M68000& cpu){cpu.r.ird=" << op << ";" << s << "}\n";
    }
    cpp << "struct Entry{unsigned opcode;void(*run)(ares::M68000&);};static const Entry "
           "entries[]={\n";
    for (auto [pc, op] : ops)
      cpp << "{" << op << ",mdn68k_" << op << "},\n";
    cpp << "};\n";
    cpp << "static const Entry vectorEntries[]={";
    for (unsigned i = 0; i < vectors.size(); i += 2) {
      unsigned op = vectors[i] << 8 | vectors[i + 1];
      cpp << "{" << op << ",mdn68k_" << op << "},";
    }
    cpp << "{0,nullptr}};\n";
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
    cpp << "struct Page{unsigned base;const Entry* entries;};\n";
    for (auto kind : {std::string("pram"), std::string("wram")}) {
      auto &images = kind == "pram" ? pramImages : wramImages;
      for (unsigned n = 0; n < images.size(); ++n) {
        cpp << "static const Entry " << kind << n << "[]={\n";
        auto &b = images[n].bytes;
        for (unsigned i = 0; i < b.size(); i += 2) {
          unsigned op = (b[i] << 8) | b[i + 1];
          cpp << "{" << op << ",mdn68k_" << op << "},\n";
        }
        cpp << "};\n";
      }
      cpp << "static const Page " << kind << "Pages[]={";
      for (unsigned n = 0; n < images.size(); ++n)
        cpp << "{" << images[n].base << "," << kind << n << "},";
      cpp << "{0,nullptr}};\nstatic const Entry* " << kind
          << "Entry(unsigned address,unsigned opcode){"
             "for(auto p:"
          << kind
          << "Pages)if(p.entries && (address&0xff0000)==p.base){"
             "auto e=&p.entries[(address&65535)/2];if(e->opcode==opcode)return e;}return "
             "nullptr;}\n";
    }
    cpp << "const char* mdn::machine_profile(){return \"" << profile << "\";}\n";
    cpp << "const char* mdn::cartridge_board(){return \"" << board << "\";}\n";
    cpp << "const char* mdn::rom_sha256(){return \"" << nall::Hash::SHA256(d->rom).digest().data()
        << "\";}\nvoid "
           "mdn::step_m68k(){if(cpu.r.stop){cpu.wait(1);return;}unsigned "
           "pc=(cpu.r.pc-4)&0xffffff;if(pc&1)mdn::missing(\"68000\",pc);const "
           "Entry* e=nullptr;unsigned address=pc;"
           "if(MegaCD() && pc<0x400000)address=pc&~0x1c0000;"
           // Base cartridges: the live board decodes banks and save memory before the guard.
           "if(!MegaCD() && !Mega32X())address=pc<0x400000 && cartridge.board ? "
           "unsigned(cartridge.board->codeOffset(pc)) : unmappedCode;"
           "if(Mega32X()){"
           "address=m32xCartridgeCode(pc,m32x.io.adapterEnable,m32x.dreq.vram,m32x.io.romBank);"
           "if(m32x.io.adapterEnable && pc<0x100)e=&vectorEntries[pc/2];}"
           "if(!e && address/2<std::size(entries))e=&entries[address/2];else "
           "if(MegaCD() && address>=0x020000 && address<0x040000 && mcd.io.request)"
           "e=pramEntry((unsigned(mcd.io.pramBank)<<17)|(address&0x1ffff),cpu.r.ir);else "
           "if(MegaCD() && "
           "mainWordCode(pc,mcd.io.wramMode,mcd.io.wramSwitch,mcd.io.wramSelect)!=unmappedCode)"
           "e=wramEntry(mainWordCode(pc,mcd.io.wramMode,mcd.io.wramSwitch,mcd.io.wramSelect),cpu.r."
           "ir);else "
           "if(pc>=0xe00000){for(auto "
           "p:ramModules)if(p&&p[(pc&65535)/"
           "2].opcode==cpu.r.ir){e=&p[(pc&65535)/"
           "2];break;}}if(!e||e->opcode!=cpu.r.ir)mdn::missing(\"68000\",pc);++"
           "m68k_retired;e->run(cpu);}\n"
           "void mdn::step_sub68k(){if(mcd.r.stop){mcd.wait(1);return;}"
           "unsigned pc=(mcd.r.pc-4)&0xffffff;const Entry* e=nullptr;"
           "if(!(pc&1)&&pc<0x80000)e=pramEntry(pc,mcd.r.ir);else "
           "if(subWordCode(pc,mcd.io.wramMode,mcd.io.wramSwitch,mcd.io.wramSelect)!=unmappedCode)"
           "e=wramEntry(subWordCode(pc,mcd.io.wramMode,mcd.io.wramSwitch,mcd.io.wramSelect),mcd.r."
           "ir);"
           "if(!e)mdn::missing(\"sub68000\",pc);++sub68k_retired;e->run(mcd);}\n";
    std::cout << "68000: " << ops.size() << " statically translated instruction entries\n";
    cpp.flush();
    native.flush();
    if (!cpp || !native)
      throw std::runtime_error("Native source output write failed");
    return 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
