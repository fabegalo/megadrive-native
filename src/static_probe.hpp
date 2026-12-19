// Offline cold-preparation analysis for writable 68000/Z80 code (included by codegen.cpp
// inside namespace ares). It is linked only into mdn-codegen, never into sessions.
//
// Three probes run the pinned 68000 semantics in lockstep from differently randomized
// unknown state (registers, unwritten RAM, device reads). A byte is known only when all
// probes agree, so constant propagation follows ROM/BIOS-derived copies, uploads and
// decompression without modelling devices. Divergent control flow ends a path, except a
// short loop whose exit depends on a device read (an acknowledgement poll), which takes the
// exit as an analysis-only summary. Results are guarded candidates: address plus expected
// opcode. Unknown code still stops in the machine with AOT_MISS.

enum : unsigned { LinearRam = 0, LinearZ80 = 65536, LinearPram = 73728, LinearWram = 598016,
                  LinearSize = 860160 };
enum class Cpu { Cartridge, MegaCDMain, MegaCDSub, Mega32X };

struct Probe : M68000 {
  Probe();
  Cpu cpu = Cpu::Cartridge;
  const std::vector<unsigned char> *rom = nullptr;
  std::uint64_t seed = 0, ioCount = 0;
  std::vector<unsigned char> base = std::vector<unsigned char>(LinearSize),
                             mem = std::vector<unsigned char>(LinearSize);
  std::vector<unsigned char> dirtyMark = std::vector<unsigned char>(LinearSize);
  std::vector<unsigned> dirty, log;
  int pramBank = -1;  // main CPU's $A12003 bank bits as written on this path
  unsigned romBank = 0;  // 32X $A15104 bank of the $900000 window (provider power value 0)
  // Offline IP/SP mailbox facts. A fork cannot inherit a grant by accident.
  int ipCommand = -1, wordControl = -1;
  bool ipGrant = false, discPath = false;
  int statusWrite = -1;
  const std::vector<short> *returned = nullptr;
  int cdcMode = -1;
  bool cdcReady = false;
  bool ioRead = false, control = false;

  unsigned lane = 0;  // unknown values: lane 0 all zero bits, lane 1 all one bits, lane 2 random
  static std::uint64_t mix(std::uint64_t x) {
    x += 0x9e3779b97f4a7c15ull;
    x = (x ^ x >> 30) * 0xbf58476d1ce4e5b9ull;
    x = (x ^ x >> 27) * 0x94d049bb133111ebull;
    return x ^ x >> 31;
  }
  std::uint64_t unknown(std::uint64_t x) const { return lane == 0 ? 0 : lane == 1 ? ~0ull : mix(seed ^ x); }
  void fillBase() {
    for (unsigned i = 0; i < LinearSize; ++i)
      base[i] = mem[i] = (unsigned char)unknown((std::uint64_t)i << 20);
  }
  void restore() {
    for (auto i : dirty)
      mem[i] = base[i], dirtyMark[i] = 0;
    dirty.clear();
    pramBank = -1, romBank = 0;
    ipCommand = wordControl = -1;
    ipGrant = discPath = false;
    returned = nullptr;
    statusWrite = -1;
    cdcMode = -1;
    cdcReady = false;
  }
  // Linear index of a writable byte, or -1 for ROM/device/unmapped addresses.
  int linear(unsigned a) const {
    a &= 0xffffff;
    if (cpu == Cpu::MegaCDSub) {
      if (a < 0x80000)
        return LinearPram + a;
      if (a < 0xc0000)
        return LinearWram + (a - 0x80000);
      return -1;
    }
    if (a >= 0xe00000)
      return LinearRam + (a & 0xffff);
    if (a >= 0xa00000 && a < 0xa04000)
      return LinearZ80 + (a & 0x1fff);
    if (cpu == Cpu::MegaCDMain && a < 0x400000) {
      unsigned m = a & ~0x1c0000u;
      if (m >= 0x20000 && m < 0x40000)
        return pramBank < 0 ? -1 : int(LinearPram + ((unsigned)pramBank << 17 | (m & 0x1ffff)));
      if (m >= 0x200000 && m < 0x240000)
        return LinearWram + (m & 0x3ffff);
    }
    return -1;
  }
  int romByte(unsigned a) const {
    a &= 0xffffff;
    if (cpu == Cpu::MegaCDSub)
      return -1;
    if (cpu == Cpu::MegaCDMain)
      return a < 0x400000 && (a & ~0x1c0000u) < 0x20000 ? (*rom)[a & 0x1ffff] : -1;
    if (cpu == Cpu::Mega32X && a >= 0x880000 && a < 0x900000)
      a -= 0x880000;
    else if (cpu == Cpu::Mega32X && a >= 0x900000 && a < 0xa00000)
      a = romBank << 20 | (a & 0xfffff);
    else if (a >= 0x400000)
      return -1;
    return a < rom->size() ? (*rom)[a] : -1;
  }
  unsigned byte(unsigned a) {
    if (auto i = linear(a); i >= 0) {
      if (i >= LinearWram && returned && !dirtyMark[i]) {
        int value = (*returned)[i - LinearWram];
        return value >= 0 ? unsigned(value) : (unsigned char)unknown(i);
      }
      return mem[i];
    }
    if (auto v = romByte(a); v >= 0)
      return v;
    ioRead = true;
    unsigned v = (unsigned char)unknown(a * 7 + ++ioCount);
    if (cpu == Cpu::MegaCDMain && (a & 0xffffff) == 0xa12003 && pramBank >= 0)
      v = (v & 0x3f) | (unsigned)pramBank << 6;
    if (returned && cpu == Cpu::MegaCDMain && (a & 0xffffff) == 0xa12003)
      return (v & ~7u) | 1;
    if (discPath && cpu == Cpu::MegaCDSub) {
      if (ipCommand >= 0 && ((a & 0xfffffe) == 0xff8010))
        return a & 1 ? ipCommand & 255 : ipCommand >> 8;
      if ((a & 0xffffff) == 0xff8003 && wordControl >= 0)
        return (v & ~7u) | wordControl;
    }
    if (cdcReady && (a & 0xffffff) == 0xff8004)
      v |= 0x40;
    return v;
  }
  void idle(u32) override {}
  void wait(u32) override {}
  bool lockable() override { return cpu != Cpu::Cartridge && cpu != Cpu::Mega32X && cpu != Cpu::MegaCDMain; }
  n16 read(n1 upper, n1 lower, n24 address, n16 = 0) override {
    unsigned a = address & ~1u;
    return (upper ? byte(a) << 8 : 0) | (lower ? byte(a | 1) : 0);
  }
  void store(unsigned a, unsigned v) {
    if (auto i = linear(a); i >= 0) {
      mem[i] = (unsigned char)v;
      if (!dirtyMark[i])
        dirtyMark[i] = 1, dirty.push_back(i);
      log.push_back(i);
      return;
    }
    a &= 0xffffff;
    if (cpu == Cpu::MegaCDMain && a == 0xa12003) {
      ipGrant = (v & 2) != 0;
      if (ipGrant)
        returned = nullptr;
    }
    if (discPath && cpu == Cpu::MegaCDSub && a == 0xff8003)
      wordControl = (v & 5) == 1 ? 1 : v & 7;  // RET in 2M mode clears DMNA.
    if (cpu == Cpu::MegaCDSub && a == 0xff8004)
      cdcMode = v & 7;
    if (cpu == Cpu::MegaCDMain && a == 0xa12003)
      pramBank = v >> 6 & 3;
    if (cpu == Cpu::Mega32X && a == 0xa15105)
      romBank = v & 3;
    // Z80 bus/reset, Mega-CD sub-CPU control and Word RAM handover end an upload phase.
    if (cpu == Cpu::MegaCDSub ? a == 0xff8002 || a == 0xff8003
                              : a == 0xa11100 || a == 0xa11101 || a == 0xa11200 || a == 0xa11201 ||
                                    (cpu == Cpu::MegaCDMain && a >= 0xa12000 && a <= 0xa12003))
      control = true;
  }
  void write(n1 upper, n1 lower, n24 address, n16 data) override {
    unsigned a = address & ~1u;
    if (cpu == Cpu::MegaCDMain && a == 0xa12010 && upper && lower) {
      if (ipGrant || !data)
        ipCommand = data;
      else
        returned = nullptr;
    }
    if (discPath && cpu == Cpu::MegaCDSub && a == 0xff8020 && upper && lower)
      statusWrite = data;
    if (upper)
      store(a, data >> 8 & 0xff);
    if (lower)
      store(a | 1, data & 0xff);
  }
  void begin(unsigned pc) {
    r.pc = pc;
    r.stop = false;
    prefetch();
    prefetch();
  }
};
#include "probe.inc"

struct StaticAnalysis {
  // (space << 20 | offset) << 16 | opcode, space 0 main RAM, 1 program RAM, 2 Word RAM.
  std::set<std::uint64_t> candidates;
  std::set<std::vector<short>> z80Images, pramImages, wramImages;  // wram: written by the sub CPU
  std::uint64_t steps = 0, paths = 0, polls = 0, divergent = 0, budgetStops = 0, interrupts = 0;
  unsigned interruptBudget = 0;
  static constexpr std::uint64_t stepBudget = 400'000'000, candidateBudget = 1'500'000;
  std::array<std::unique_ptr<Probe>, 3> p;
  std::vector<unsigned char> seeded = std::vector<unsigned char>(LinearSize);
  std::vector<unsigned char> variants = std::vector<unsigned char>(LinearSize / 2);  // per word

  explicit StaticAnalysis(const std::vector<unsigned char> &rom) {
    for (unsigned n = 0; n < p.size(); ++n) {
      p[n] = std::make_unique<Probe>();
      p[n]->rom = &rom;
      p[n]->seed = 0x6d646e2d70726f62ull + n * 0x1000193ull, p[n]->lane = n;
      p[n]->fillBase();
    }
  }
  bool agree(unsigned i) const { return p[0]->mem[i] == p[1]->mem[i] && p[0]->mem[i] == p[2]->mem[i]; }
  // Known: equal in every probe and either seeded from a known image or written on this path.
  bool known(unsigned i) const {
    return agree(i) && (seeded[i] || (p[0]->dirtyMark[i] && p[1]->dirtyMark[i] && p[2]->dirtyMark[i]));
  }
  // Start later paths from a known image (for example program RAM written by the main CPU).
  void seed(unsigned from, const std::vector<short> &image) {
    for (unsigned i = 0; i < image.size(); ++i) {
      seeded[from + i] = image[i] >= 0;
      for (auto &q : p)
        q->base[from + i] = q->mem[from + i] =
            image[i] >= 0 ? (unsigned char)image[i] : (unsigned char)q->unknown((std::uint64_t)(from + i) << 20);
    }
  }
  // shortcut: fewer than 4 known bytes is treated as data (mailbox/command writes), not a program.
  void snapshot(unsigned from, unsigned size, std::set<std::vector<short>> &images, unsigned limit) {
    if (images.size() >= limit)
      return;
    std::vector<short> image(size, -1);
    unsigned count = 0;
    for (auto i : p[0]->dirty)
      if (i >= from && i < from + size && known(i))
        image[i - from] = p[0]->mem[i], ++count;
    if (count >= 4 && images.size() < limit)
      images.insert(std::move(image));
  }
  // shortcut: a word seen with more than 64 known values (a counter, a buffer) is treated as data
  // and stops counting as progress after 8; raise if code legitimately rewrites one word more often.
  bool record() {
    bool progress = false;
    for (auto &q : p)
      for (auto i : q->log) {
        unsigned w = i & ~1u;
        if (w >= LinearZ80 && w < LinearPram)
          continue;
        if (!known(w) || !known(w + 1))
          continue;
        std::uint64_t space = w < LinearZ80 ? 0 : w < LinearWram ? 1 : 2;
        std::uint64_t offset = w - (space == 0 ? LinearRam : space == 1 ? LinearPram : LinearWram);
        auto &seen = variants[w / 2];
        if (seen < 64 && candidates.size() < candidateBudget &&
            candidates.insert((space << 20 | offset) << 16 | (p[0]->mem[w] << 8 | p[0]->mem[w + 1])).second)
          progress |= ++seen <= 8;
      }
    return progress;
  }
  // A BIOS reset path can install a writable level-6 JMP stub before the
  // disc IP is loaded. Only keep the observed opcode, never its old target.
  int vblankStub = -1;
  bool canResumeVblank() const {
    if (vblankStub < 0)
      return false;
    unsigned a = unsigned(vblankStub);
    for (unsigned i = 0; i < 6; ++i)
      if (!known(a + i) || (i >= 2 && !std::all_of(p.begin(), p.end(), [&](auto &q) {
            return q->dirtyMark[a + i] != 0;
          })))
        return false;
    const auto &mem = p[0]->mem;
    unsigned target = (mem[a + 3] << 16) | (mem[a + 4] << 8) | mem[a + 5];
    int i = p[0]->linear(target);
    return mem[a] == 0x4e && mem[a + 1] == 0xf9 && !(target & 1) &&
           i >= 0 && i < 65536 && known(i) && known(i + 1);
  }
  bool collectCommands = false, acknowledged = false;
  unsigned cdcEntries = 0, cdcSectors = 0;
  std::map<unsigned, std::string> discHashes;
  // Contract images (a disc's boot programs): each known aligned word becomes a guarded candidate
  // at its physical offset (space 0 main RAM, 1 program RAM), exactly like a written word.
  std::uint64_t boundWords = 0;
  void bind(std::uint64_t space, const std::vector<short> &image) {
    for (unsigned i = 0; i + 1 < image.size(); i += 2)
      if (image[i] >= 0 && image[i + 1] >= 0 && candidates.size() < candidateBudget &&
          candidates.insert((space << 20 | i) << 16 | unsigned(image[i] << 8 | image[i + 1])).second)
        ++boundWords;
  }
  // Alternative successor of a branch on an unknown value, explored after the current path.
  struct Fork {
    std::array<M68000::Registers, 3> r;
    std::array<std::vector<std::pair<unsigned, unsigned char>>, 3> memory;
    std::array<int, 3> bank;
    std::array<unsigned, 3> romBank;
    unsigned target;
    bool cleared, returned;
  };
  // Preserve the requesting CPU at the command, including the return stack.
  // Index requests by command and IP entry. Only one distinct command is safe.
  // Bound pending snapshots independently of the eight-exchange limit.
  // Replaying earlier boot code would repeat BIOS work and poll summaries.
  std::map<unsigned, std::map<unsigned, Fork>> requests;
  Fork capture(unsigned target, bool cleared, bool exchange) const {
    Fork fork{.target = target, .cleared = cleared, .returned = p[0]->returned != nullptr};
    for (unsigned n = 0; n < p.size(); ++n) {
      fork.r[n] = p[n]->r;
      fork.bank[n] = p[n]->pramBank;
      fork.romBank[n] = p[n]->romBank;
      for (auto i : p[n]->dirty)
        if (!exchange || i < LinearWram)
          fork.memory[n].push_back({i, p[n]->mem[i]});
    }
    return fork;
  }
  void load(const Fork &fork, const std::vector<short> *reply) {
    for (unsigned n = 0; n < p.size(); ++n) {
      auto &q = *p[n];
      q.restore();
      q.returned = reply;
      for (auto [i, v] : fork.memory[n])
        q.mem[i] = v, q.dirtyMark[i] = 1, q.dirty.push_back(i);
      q.r = fork.r[n];
      q.pramBank = fork.bank[n];
      q.romBank = fork.romBank[n];
    }
  }
  // Paths from pc; sp < 0 leaves A7 unknown. Branches on unknown values fork (bounded).
  void run(Cpu cpu, unsigned pc, long long sp, std::uint64_t idleLimit, unsigned forks = 0,
           const Fork *request = nullptr, const std::vector<short> *reply = nullptr) {
    ++paths;
    for (unsigned n = 0; n < p.size(); ++n) {
      auto &q = *p[n];
      q.restore();
      q.cpu = cpu;
      q.ioCount = 0;
      q.power();
      for (unsigned r = 0; r < 8; ++r)
        q.r.d[r] = (u32)q.unknown(r), q.r.a[r] = (u32)q.unknown(8 + r);
      q.r.sp = (u32)q.unknown(16);
      if (sp >= 0)
        q.r.a[7] = (u32)sp;
      if (!request)
        q.begin(pc);
    }
    if (request)
      load(*request, reply);
    std::vector<Fork> pending;
    bool cleared = !request;
  resume:
    std::array<unsigned, 64> history{};
    std::array<std::uint64_t, 64> historyStep{};
    std::uint64_t step = 0, lastIo = 0, lastProgress = 0, interrupts = 0;
    unsigned z80Dirty = 0, pramDirty = 0, wramDirty = 0;
    auto flush = [&] {
      if (z80Dirty)
        snapshot(LinearZ80, 8192, z80Images, 64);
      if (pramDirty && cpu == Cpu::MegaCDMain)
        snapshot(LinearPram, 524288, pramImages, 16);
      if (wramDirty && cpu == Cpu::MegaCDSub)
        snapshot(LinearWram, 262144, wramImages, 8);
      z80Dirty = pramDirty = wramDirty = 0;
    };
    while (true) {
      // An idle constant path with the frame interrupt unmasked enters its autovector, as the
      // console would at the next VBlank (sub CPU: level 2 from the main CPU). Analysis only.
      const unsigned level = cpu == Cpu::MegaCDSub ? 2 : 6;
      if (step - lastProgress > 4096 && interrupts < interruptBudget && p[0]->r.i < level &&
          p[1]->r.i < level && p[2]->r.i < level && !p[0]->r.stop &&
          (!request || (history[(step - 2) & 63] == ((p[0]->r.pc - 4) & 0xffffff) && canResumeVblank()))) {
        ++interrupts, ++this->interrupts;
        for (auto &q : p)
          q->interrupt(level == 6 ? M68000::Vector::Level6 : M68000::Vector::Level2, level);
        lastProgress = step;
        if (p[0]->r.pc != p[1]->r.pc || p[0]->r.pc != p[2]->r.pc)
          break;
      }
      if (steps >= stepBudget || step - lastProgress > idleLimit) {
        ++budgetStops;
        break;
      }
      unsigned at = (p[0]->r.pc - 4) & 0xffffff;
      history[step & 63] = at, historyStep[step & 63] = step;
      bool control = false;
      for (auto &q : p) {
        q->log.clear();
        q->ioRead = q->control = false;
        if (collectCommands)
          q->ipCommand = -1;
        if (q->r.stop)
          continue;
        q->r.ird = q->r.ir;
        q->instructionTable[q->r.ird]();
        control |= q->control;
      }
      // Save only the first command on each path. A subsequent exchange
      // requires a proved zero write and a fresh grant on the resumed path.
      if (collectCommands && p[0]->ipCommand >= 0 && p[0]->ipCommand == p[1]->ipCommand &&
          p[0]->ipCommand == p[2]->ipCommand) {
        unsigned cmd = p[0]->ipCommand;
        if (!cmd) {
          if (request) {
            cleared = true;
            acknowledged = true;
          }
        } else if (cleared) {
          if (requests.size() < 2) {
            auto &starts = requests[cmd];
            if (starts.size() < 8 && !starts.count(pc))
              starts.emplace(pc, capture(at, false, true));
          }
          if (request)
            break;
          cleared = false;
        }
      }
      ++step, ++steps;
      if (p[0]->r.stop != p[1]->r.stop || p[0]->r.stop != p[2]->r.stop)
        break;
      if (p[0]->ioRead || p[1]->ioRead || p[2]->ioRead)
        lastIo = step;
      bool z80Write = false;
      for (auto &q : p)
        for (auto i : q->log)
          z80Write |= i >= LinearZ80 && i < LinearPram, pramDirty |= i >= LinearPram && i < LinearWram,
              wramDirty |= i >= LinearWram;
      z80Dirty |= z80Write;
      // A Z80 upload counts as progress only for the step that wrote known Z80 RAM.
      bool z80Known = false;
      if (z80Write)
        for (auto i : p[0]->log)
          z80Known |= i >= LinearZ80 && i < LinearPram && known(i);
      if (record() || z80Known)
        lastProgress = step;
      if (control)
        flush();
      unsigned a = p[0]->r.pc, b = p[1]->r.pc, c = p[2]->r.pc;
      if (a == b && a == c) {
        if (p[0]->r.ir != p[1]->r.ir || p[0]->r.ir != p[2]->r.ir) {
          ++divergent;
          break;
        }
        continue;
      }
      // Two successors where one re-enters a recent loop that read a device: take the exit.
      unsigned other = a != b ? b : c;
      if (!(a == b || a == c || b == c)) {
        ++divergent;
        break;
      }
      auto recent = [&](unsigned target) {
        for (unsigned n = 0; n < 64 && n < step; ++n)
          if (history[n] == ((target - 4) & 0xffffff) && historyStep[n] + 64 >= step && lastIo > historyStep[n])
            return true;
        return false;
      };
      unsigned exit;
      if (recent(a) && !recent(other))
        exit = other, ++polls;
      else if (recent(other) && !recent(a))
        exit = a, ++polls;
      else if (forks) {
        --forks;
        pending.push_back(capture(other, cleared, false));
        exit = a;
      } else {
        ++divergent;
        break;
      }
      for (auto &q : p)
        q->begin((exit - 4) & 0xffffff);
    }
    flush();
    if (pending.size() && steps < stepBudget) {
      auto fork = std::move(pending.back());
      pending.pop_back();
      cleared = fork.cleared;
      ++paths;
      load(fork, fork.returned ? reply : nullptr);
      for (auto &q : p)
        q->begin((fork.target - 4) & 0xffffff);
      goto resume;
    }
  }
};

// Plausible routine entries: call/jump targets and instructions after unconditional exits.
template <class Word> std::set<unsigned> entries(unsigned from, unsigned to, Word word) {
  std::set<unsigned> out;
  auto sext8 = [](unsigned v) { return (unsigned)(int)(signed char)v; };
  auto sext16 = [](unsigned v) { return (unsigned)(int)(short)v; };
  for (unsigned at = from; at + 6 <= to; at += 2) {
    unsigned w = word(at), e = word(at + 2);
    if (w == 0x4eb9 || w == 0x4ef9)
      out.insert((e << 16 | word(at + 4)) & 0xffffff), out.insert(at + 6);
    else if (w == 0x4eb8 || w == 0x4ef8)
      out.insert(sext16(e) & 0xffffff), out.insert(at + 4);
    else if (w == 0x4eba || w == 0x4efa)
      out.insert((at + 2 + sext16(e)) & 0xffffff), out.insert(at + 4);
    else if (w == 0x6100 || w == 0x6000)
      out.insert((at + 2 + sext16(e)) & 0xffffff), out.insert(at + 4);
    else if ((w & 0xfe00) == 0x6000 && (w & 0xff) && (w & 0xff) != 0xff)
      out.insert((at + 2 + sext8(w & 0xff)) & 0xffffff), out.insert(at + 2);
    else if (w == 0x4e75 || w == 0x4e73 || (w & 0xfff8) == 0x4ed0)
      out.insert(at + 2);
  }
  return out;
}

#include "disc_probe.hpp"

// Mega-CD disc boot contract, read from the header in the disc's first sector instead of running
// the BIOS loader: the BIOS copies the Initial Program (disc offset $200 through the end of the
// header's IP field at $30/$34) to main RAM at $FF0000 and starts the main CPU there, and copies
// the System Program (header SP field at $40/$44) to program RAM at $6000, entering it through
// the offsets listed by its module header (long at $18, words until zero). The images bind each
// address to the disc's own opcode word; anything else found there still stops with AOT_MISS.
// Paths then start from those entries, so programs the IP/SP derive from constant data follow.
inline void discBootPrograms(StaticAnalysis &analysis, const std::vector<unsigned char> &boot,
                             unsigned mainStack, const std::filesystem::path &track) {
  auto be32 = [&](unsigned a) {
    return unsigned(boot[a] << 24 | boot[a + 1] << 16 | boot[a + 2] << 8 | boot[a + 3]);
  };
  const std::uint64_t ipOffset = be32(0x30), ipSize = be32(0x34), spOffset = be32(0x40),
                      spSize = be32(0x44), ipEnd = ipOffset + ipSize;
  if (ipEnd <= 0x200 || ipEnd > boot.size() || ipEnd - 0x200 > 0x10000 || spOffset < 0x200 ||
      spSize < 0x40 || spSize > 0x80000 - 0x6000 || spOffset + spSize > boot.size())
    throw std::runtime_error("Mega-CD disc header IP/SP fields exceed the boot area");
  std::vector<short> ip(65536, -1), sp(524288, -1);
  for (unsigned i = 0x200; i < ipEnd; ++i)
    ip[i - 0x200] = boot[i];
  for (unsigned i = 0; i < spSize; ++i)
    sp[0x6000 + i] = boot[spOffset + i];
  analysis.bind(0, ip);
  analysis.bind(1, sp);

  // Main CPU: the IP entry and routine entries inside it, with the BIOS reset stack.
  const unsigned ipBase = 0xff0000, ipLength = unsigned(ipEnd - 0x200);
  auto ipWord = [&](unsigned a) {
    unsigned i = a - ipBase;
    return a >= ipBase && i + 1 < ipLength ? unsigned(ip[i] << 8 | ip[i + 1]) : 0u;
  };
  if (!track.empty() && analysis.vblankStub >= 0 && unsigned(analysis.vblankStub) >= ipLength) {
    ip[analysis.vblankStub] = 0x4e;
    ip[analysis.vblankStub + 1] = 0xf9;
  }
  analysis.collectCommands = !track.empty();
  analysis.seed(LinearRam, ip);
  analysis.interruptBudget = 1200;
  analysis.run(Cpu::MegaCDMain, ipBase, mainStack, 2'000'000, 64);
  analysis.interruptBudget = 0;
  // A speculative entry can start in the middle of a later exchange.
  if (!analysis.requests.empty())
    analysis.collectCommands = false;
  for (auto a : entries(ipBase, ipBase + ipLength, ipWord))
    if (!(a & 1) && a >= ipBase && a - ipBase + 1 < ipLength)
      analysis.run(Cpu::MegaCDMain, a, -1, 20'000, 4);
  analysis.collectCommands = false;
  analysis.seed(LinearRam, std::vector<short>(65536, -1));

  // Sub CPU: the SP over the BIOS sub program the main CPU's constant paths installed (the image
  // with most known bytes below $6000), so BIOS calls from the SP stay known where possible.
  std::vector<short> pram = sp;
  const std::vector<short> *bios = nullptr;
  std::size_t best = 0;
  for (auto &image : analysis.pramImages) {
    std::size_t count = std::count_if(image.begin(), image.begin() + 0x6000, [](short v) { return v >= 0; });
    if (count > best)
      best = count, bios = &image;
  }
  if (bios)
    std::copy(bios->begin(), bios->begin() + 0x6000, pram.begin());
  auto spWord = [&](unsigned a) {
    return a + 1 < 0x6000 + spSize && a >= 0x6000 ? unsigned(sp[a] << 8 | sp[a + 1]) : 0u;
  };
  std::set<unsigned> subEntries = entries(0x6000, unsigned(0x6000 + spSize), spWord);
  const unsigned table = 0x6000 + (spWord(0x6018) << 16 | spWord(0x601a));
  std::vector<unsigned> calls;
  for (unsigned n = 0; n < 16 && table + 2 * n + 1 < 0x6000 + spSize; ++n) {
    unsigned offset = spWord(table + 2 * n);
    if (!offset)
      break;
    calls.push_back(table + offset);
  }
  analysis.seed(LinearPram, pram);
  analysis.interruptBudget = 1200;
  for (auto a : calls)
    if (!(a & 1) && a >= 0x6000 && a + 1 < 0x6000 + spSize)
      analysis.run(Cpu::MegaCDSub, a, 0x5ffc, 2'000'000, 64);
  analysis.interruptBudget = 0;
  for (auto a : subEntries)
    if (!(a & 1) && a >= 0x6000 && a + 1 < 0x6000 + spSize)
      analysis.run(Cpu::MegaCDSub, a, -1, 20'000, 4);
  if (!track.empty() && calls.size() >= 3 && bios &&
      std::all_of(calls.begin(), calls.begin() + 3, [&](unsigned a) {
        return !(a & 1) && a >= 0x6000 && a + 1 < 0x6000 + spSize;
      })) {
    DiscProbe disc(analysis, track);
    disc.run(calls[0], calls[1], calls[2]);
    if (!disc.handover.empty()) {
      // Resume only the requesting IP paths. After a proved clear the
      // SP may still have private Program RAM work, even without a new grant.
      // Both CPUs use the shared step and candidate budgets.
      StaticAnalysis mainCpu(*analysis.p[0]->rom);
      mainCpu.seed(LinearRam, ip);
      mainCpu.seed(LinearPram, pram);
      for (unsigned exchange = 0; !disc.handover.empty(); ++exchange) {
        auto starts = std::move(analysis.requests.begin()->second);
        analysis.requests.clear();
        analysis.p.swap(mainCpu.p);
        analysis.seeded.swap(mainCpu.seeded);
        analysis.collectCommands = true;
        analysis.acknowledged = false;
        analysis.interruptBudget = 16;
        for (auto &[start, state] : starts)
          analysis.run(Cpu::MegaCDMain, start, mainStack, 100'000, 4, &state, &disc.handover);
        analysis.interruptBudget = 0;
        analysis.collectCommands = false;
        analysis.p.swap(mainCpu.p);
        analysis.seeded.swap(mainCpu.seeded);
        if (!analysis.acknowledged || analysis.requests.size() > 1 || exchange + 1 >= 8)
          break;
        disc.run(calls[0], calls[1], calls[2], true);
      }
    }
    analysis.requests.clear();
    for (auto &q : analysis.p)
      q->restore();
    analysis.cdcSectors = disc.transferred;
    if (analysis.cdcEntries)
      analysis.discHashes = std::move(disc.hashes);
  }
  analysis.seed(LinearPram, std::vector<short>(524288, -1));
}
