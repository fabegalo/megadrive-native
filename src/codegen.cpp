#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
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
std::set<std::vector<short>> z80SelfWritten(const std::set<std::vector<short>> &, std::uint64_t &);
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
#include "static_probe.hpp"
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
    const bool tmssProfile = profile == "md-ntsc-u-tmss" || profile == "md-ntsc-j-tmss" ||
                             profile == "md-pal-tmss";
    if (profile != "md-ntsc-u-no-tmss" && profile != "md-ntsc-j-no-tmss" &&
        profile != "md-pal-no-tmss" && !tmssProfile && profile != "mega-cd-ntsc-u" &&
        profile != "mega-cd-ntsc-j" && profile != "mega-cd-pal" && profile != "mega-cd2-ntsc-u" &&
        profile != "mega-cd2-ntsc-j" && profile != "mega-cd2-pal" && profile != "32x-ntsc-u")
      throw std::runtime_error("unsupported machine profile");
    // Cartridge save wiring travels with the module: "none", "sram:mode:address:size:enable"
    // or "eeprom:chip:address:size:rsda:wsda:wscl", or the "realtec" mapper (validated again by
    // the session).
    const std::string board = argc > 5 ? argv[5] : "none";
    if (board.find_first_not_of("abcdefghijklmnopqrstuvwxyzACMX0123456789:") != std::string::npos ||
        !(board == "none" || board == "realtec" || board.starts_with("sram:") ||
          board.starts_with("eeprom:")) ||
        ((profile.starts_with("mega-cd") || profile == "32x-ntsc-u") && board == "realtec") ||
        (profile.starts_with("mega-cd") && board != "none"))
      throw std::runtime_error("invalid cartridge board descriptor");
    std::vector<unsigned char> vectors, tmss, discBoot;
    std::string tmssSha256;
    if (profile.starts_with("mega-cd") && (argc == 7 || argc == 8)) {
      // The disc's boot area (user data from sector 0), extracted by the CLI from the hashed disc.
      std::ifstream input(std::filesystem::u8path(argv[6]), std::ios::binary);
      discBoot.assign(std::istreambuf_iterator<char>(input), {});
      if (discBoot.size() < 0x800 || discBoot.size() > 0x80000 || discBoot.size() % 2048 ||
          !std::equal(discBoot.begin(), discBoot.begin() + 14, "SEGADISCSYSTEM"))
        throw std::runtime_error("Mega-CD disc boot area must hold a SEGADISCSYSTEM header");
    } else if (argc > 6 && profile.starts_with("mega-cd"))
      throw std::runtime_error("unexpected Mega-CD preparation input");
    if (tmssProfile) {
      if (argc != 7)
        throw std::runtime_error("TMSS profiles require the console's original TMSS ROM");
      std::ifstream input(std::filesystem::u8path(argv[6]), std::ios::binary);
      tmss.assign(std::istreambuf_iterator<char>(input), {});
      if (tmss.size() != 2048)
        throw std::runtime_error("TMSS ROM must be 2048 bytes");
      tmssSha256 = nall::Hash::SHA256(tmss).digest().data();
    } else if (profile == "32x-ntsc-u") {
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
    // Cold preparation: constant ROM/BIOS-derived RAM programs, before any session runs.
    ares::StaticAnalysis analysis(d->rom);
    {
      using ares::Cpu;
      const auto cpu = profile.starts_with("mega-cd") ? Cpu::MegaCDMain
                       : profile == "32x-ntsc-u"      ? Cpu::Mega32X
                                                      : Cpu::Cartridge;
      const unsigned size =
          cpu == Cpu::MegaCDMain ? 0x20000u : unsigned(std::min<size_t>(d->rom.size(), 0x400000));
      auto romWord = [&](unsigned a) {
        if (cpu == Cpu::Mega32X && a >= 0x880000 && a < 0xa00000)
          a -= a < 0x900000 ? 0x880000 : 0x900000;  // fixed and (bank 0) banked windows
        return a + 1 < size ? word(a) : 0u;
      };
      auto inRom = [&](unsigned a) {
        if (cpu == Cpu::Mega32X && a >= 0x880000 && a < 0xa00000)
          a -= a < 0x900000 ? 0x880000 : 0x900000;  // fixed and (bank 0) banked windows
        return !(a & 1) && a + 1 < size;
      };
      auto longAt = [&](unsigned a) { return (romWord(a) << 16 | romWord(a + 2)) & 0xffffff; };
      std::set<unsigned> starts = ares::entries(0, size, romWord);
      for (unsigned v = 2; v < 64; ++v)
        starts.insert(longAt(v * 4));
      // Reset paths may run their VBlank-driven state machines a bounded number of frames.
      analysis.interruptBudget = 1200;
      analysis.run(cpu, longAt(4), longAt(0), 2'000'000, 64);
      analysis.interruptBudget = 0;
      if (cpu == Cpu::MegaCDMain && !discBoot.empty()) {
        const auto vector = longAt(0x78);
        const auto offset = vector & 0xffffu;
        if (vector >= 0xe00000 && !(offset & 1) && offset <= 0xfffa &&
            analysis.candidates.contains((std::uint64_t(offset) << 16) | 0x4ef9))
          analysis.vblankStub = int(offset);
      }
      for (auto a : starts)
        if (inRom(a))
          analysis.run(cpu, a, -1, 20'000, 4);
      if (cpu == Cpu::MegaCDMain) {
        // Sub-CPU programs: start from program RAM the main CPU's constant paths wrote.
        auto images = analysis.pramImages;
        for (auto &image : images) {
          analysis.seed(ares::LinearPram, image);
          auto known = [&](unsigned a) { return a + 1 < image.size() && image[a] >= 0 && image[a + 1] >= 0; };
          auto pramWord = [&](unsigned a) { return known(a) ? unsigned(image[a] << 8 | image[a + 1]) : 0u; };
          auto pramLong = [&](unsigned a) { return (pramWord(a) << 16 | pramWord(a + 2)) & 0xffffff; };
          std::set<unsigned> sub = ares::entries(0, 0x80000, pramWord);
          for (unsigned v = 2; v < 64; ++v)
            if (known(v * 4) && known(v * 4 + 2))
              sub.insert(pramLong(v * 4));
          analysis.interruptBudget = 1200;
          if (known(0) && known(2) && known(4) && known(6))
            analysis.run(Cpu::MegaCDSub, pramLong(4), pramLong(0), 2'000'000, 64);
          analysis.interruptBudget = 0;
          for (auto a : sub)
            if (!(a & 1) && known(a))
              analysis.run(Cpu::MegaCDSub, a, -1, 20'000, 4);
        }
        analysis.seed(ares::LinearPram, std::vector<short>(524288, -1));
        // Main-CPU paths over Word RAM the sub CPU's constant paths wrote (for example a menu
        // program the main CPU copies from Word RAM into its own RAM).
        auto words = analysis.wramImages;
        for (auto &image : words) {
          analysis.seed(ares::LinearWram, image);
          for (auto a : starts)
            if (inRom(a))
              analysis.run(cpu, a, -1, 20'000, 4);
        }
        analysis.seed(ares::LinearWram, std::vector<short>(262144, -1));
        if (!discBoot.empty())
          ares::discBootPrograms(analysis, discBoot, longAt(0),
                                 argc == 8 ? std::filesystem::u8path(argv[7]) : std::filesystem::path{});
      }
    }
    for (auto &image : mdn::z80SelfWritten(analysis.z80Images, analysis.steps))
      analysis.z80Images.insert(image);
    // The provider fills Z80 RAM with $FF at power and lets the Z80 retire instructions when its
    // reset is released with the bus already requested, before any upload: that state is known too.
    analysis.z80Images.insert(std::vector<short>(8192, 0xff));
    for (auto &file : std::filesystem::directory_iterator(out))
      if (file.path().filename().string().starts_with("static-z80-"))
        std::filesystem::remove(file.path());
    {
      unsigned n = 0;
      for (auto &image : analysis.z80Images) {
        // 8 KiB of values, then 8 KiB of known-byte flags; unknown bytes never become code.
        std::vector<char> bytes(16384);
        for (unsigned i = 0; i < 8192; ++i)
          bytes[i] = char(image[i] < 0 ? 0 : image[i]), bytes[8192 + i] = image[i] >= 0;
        char name[32];
        std::snprintf(name, sizeof name, "static-z80-%02u.bin", n++);
        std::ofstream(out / name, std::ios::binary).write(bytes.data(), bytes.size());
      }
      std::ofstream(out / "static-analysis.json")
          << "{\"complete\":false,\"paths\":" << analysis.paths << ",\"steps\":" << analysis.steps
          << ",\"device_polls_summarized\":" << analysis.polls << ",\"interrupts_entered\":" << analysis.interrupts
          << ",\"divergent_paths\":" << analysis.divergent << ",\"budget_stops\":" << analysis.budgetStops
          << ",\"m68k_candidates\":" << analysis.candidates.size()
          << ",\"z80_images\":" << analysis.z80Images.size()
          << ",\"program_ram_images\":" << analysis.pramImages.size()
          << ",\"word_ram_images\":" << analysis.wramImages.size()
          << ",\"disc_boot_words\":" << analysis.boundWords
          << ",\"cdc_sectors\":" << analysis.cdcSectors
          << ",\"cdc_entries\":" << analysis.cdcEntries
          << ",\"limitation\":\"Constant ROM/BIOS-derived paths only; disc, device-computed, "
             "interrupt-driven and other indirect sources are not proven complete.\"}\n";
      std::cout << "static analysis: " << analysis.paths << " paths, " << analysis.steps << " steps, "
                << analysis.candidates.size() << " 68000 candidates, " << analysis.z80Images.size()
                << " Z80 images, " << analysis.pramImages.size() << " program RAM images\n";
    }
    std::ofstream cpp(out / "m68k.cpp");
    std::ofstream native(out / "m68k-ops.cpp");
    native << "// Local native operations; do not distribute.\n#include "
              "<md/md.hpp>\n#include \"aot.hpp\"\n#include "
              "\"m68k-native.inc\"\nusing namespace ares;using namespace "
              "ares::MegaDrive;\n";
    cpp << "// Local translation of user content. Do not distribute.\n#include "
           "<md/md.hpp>\n#include \"aot.hpp\"\n#include \"disc_sectors.hpp\"\n#include \"code_memory.hpp\"\nusing namespace "
           "ares;using "
           "namespace ares::MegaDrive;\n";
    cpp << "const mdn::DiscSector* mdn::disc_sectors(){static const mdn::DiscSector sectors[]={";
    for (auto &[lba, digest] : analysis.discHashes)
      cpp << "{" << lba << ",\"" << digest << "\"},";
    cpp << "{0,nullptr}};return sectors;}\n";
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
    // The TMSS ROM shows at $000000-$3FFFFF (mirrored every 2 KiB) until $A14101 maps the cartridge.
    cpp << "static const Entry tmssEntries[]={";
    for (unsigned i = 0; i < tmss.size(); i += 2) {
      unsigned op = tmss[i] << 8 | tmss[i + 1];
      cpp << "{" << op << ",mdn68k_" << op << "},";
    }
    cpp << "{0,nullptr}};\n";
    cpp << "const char* mdn::tmss_sha256(){return \"" << tmssSha256 << "\";}\n";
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
    cpp << "static const unsigned long long staticKeys[]={";
    for (auto key : analysis.candidates)
      cpp << key << "ull,";
    cpp << "~0ull};\nstatic const Entry staticEntries[]={";
    for (auto key : analysis.candidates)
      cpp << "{" << (key & 65535) << ",mdn68k_" << (key & 65535) << "},";
    cpp << "{0,nullptr}};\n"
           "// Statically derived candidates: physical space/offset plus expected opcode.\n"
           "static const Entry* staticEntry(unsigned space,unsigned offset,unsigned opcode){"
           "auto key=(((unsigned long long)space<<20|offset)<<16)|opcode;"
           "auto i=std::lower_bound(std::begin(staticKeys),std::end(staticKeys)-1,key);"
           "return i!=std::end(staticKeys)-1&&*i==key?&staticEntries[i-staticKeys]:nullptr;}\n";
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
             "staticEntry("
          << (kind == "pram" ? 1 : 2) << ",address,opcode);}\n";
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
           "if(!MegaCD() && !Mega32X()){if(pc<0x400000 && !cpu.io.romEnable){address=unmappedCode;"
           "if(std::size(tmssEntries)==1025)e=&tmssEntries[(pc>>1)&1023];}else "
           "address=pc<0x400000 && cartridge.board ? "
           "unsigned(cartridge.board->codeOffset(pc)) : unmappedCode;}"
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
           "2];break;}if(!e)e=staticEntry(0,pc&65535,cpu.r.ir);}if(!e||e->opcode!=cpu.r.ir)mdn::missing(\"68000\",pc);++"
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
