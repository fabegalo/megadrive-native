// Offline transfer analysis only. Run the SP's own filesystem, scheduler and
// copy loops with the same three probes as the boot analysis. Follow the
// successful MODE1 sub-host-read path only. No session links this file.
struct DiscProbe {
  StaticAnalysis &analysis;
  std::ifstream track;
  unsigned sectors = 0, next = 0, remaining = 0, transferred = 0;
  enum Phase { Idle, Reading, Ready, Copied } phase = Idle;
  std::array<unsigned char, 2352> raw{};
  // Track provenance per byte so writes, including partial overlaps, kill it.
  std::vector<int> source = std::vector<int>(0x80000, -1);
  std::map<unsigned, std::string> hashes;
  std::vector<short> handover;
  bool granted = false, wordWritten = false;
  unsigned spent = 0;

  DiscProbe(StaticAnalysis &a, const std::filesystem::path &path)
      : analysis(a), track(path, std::ios::binary | std::ios::ate) {
    std::streamoff size = track.tellg();
    if (size <= 0 || size > 1024 * 1024 * 1024 || size % 2352)
      throw std::runtime_error("Invalid CDC data track size");
    sectors = unsigned(size / 2352);
  }

  bool sector() {
    if (!remaining || next >= sectors || hashes.size() >= 512 ||
        !track.seekg(next * 2352ull).read(reinterpret_cast<char *>(raw.data()), raw.size()))
      return false;
    if (raw[0] || raw[11] || raw[15] != 1 ||
        !std::all_of(raw.begin() + 1, raw.begin() + 11, [](auto b) { return b == 255; }))
      return false;
    auto bcd = [](unsigned v) { return v / 10 * 16 + v % 10; };
    unsigned frame = next + 150;
    if (raw[12] != bcd(frame / 4500) || raw[13] != bcd(frame / 75 % 60) ||
        raw[14] != bcd(frame % 75))
      return false;
    hashes[next] = nall::Hash::SHA256(raw).digest().data();
    return true;
  }

  bool readLong(unsigned a, unsigned &v) {
    if (a > 0x7fffc || (a & 1))
      return false;
    v = 0;
    for (unsigned i = 0; i < 4; ++i) {
      if (!analysis.known(LinearPram + a + i))
        return false;
      v = v << 8 | analysis.p[0]->mem[LinearPram + a + i];
    }
    return true;
  }

  // Abstract the BIOS call's data dependencies. All request parameters,
  // controller destination and buffers must agree across the three lanes.
  bool command() {
    auto &p = analysis.p;
    unsigned op = p[0]->r.d[0] & 65535, a = p[0]->r.a[0], b = p[0]->r.a[1];
    for (auto &q : p)
      if ((q->r.d[0] & 65535) != op ||
          ((op == 0x20 || op == 0x8c) && q->r.a[0] != a) ||
          (op == 0x8c && (q->r.a[1] != b || q->cdcMode != 3)))
        return false;
    switch (op) {
    case 0x89: // CDCSTOP
      phase = Idle;
      remaining = 0;
      break;
    case 0x20: // ROMREADN
      if (phase != Idle || !readLong(a, next) || !readLong(a + 4, remaining) ||
          !remaining || next >= sectors || remaining > sectors - next)
        return false;
      phase = Reading;
      break;
    case 0x8a: // CDCSTAT
      if (phase != Reading)
        return false;
      break;
    case 0x8b: // CDCREAD
      if (phase != Reading || !sector())
        return false;
      phase = Ready;
      break;
    case 0x8c: { // CDCTRN, linear Program RAM or sub-owned 2 Mbit Word RAM
      bool word = a >= 0x80000;
      unsigned limit = word ? 0xc0000 : 0x80000;
      if (phase != Ready || ((a | b) & 1) || a > limit - 2048 || b > 0x80000 - 4 ||
          (a < b + 4 && b < a + 2048))
        return false;
      if (word && (!granted || !std::all_of(p.begin(), p.end(), [](auto &q) { return q->wordControl == 2; })))
        return false;
      for (auto &q : p) {
        for (unsigned i = 0; i < 2048; ++i)
          q->store(a + i, raw[16 + i]);
        for (unsigned i = 0; i < 4; ++i)
          q->store(b + i, raw[12 + i]);
        q->r.a[0] = a + 2048;
        q->r.a[1] = b + 4;
      }
      if (word)
        wordWritten = true;
      else
        for (unsigned i = 0; i < 2048; ++i)
          source[a + i] = int(next * 2048 + i);
      std::fill_n(source.begin() + b, 4, -1);
      ++transferred;
      phase = Copied;
      break;
    }
    case 0x8d: // CDCACK
      if (phase != Copied)
        return false;
      ++next;
      phase = --remaining ? Reading : Idle;
      break;
    default:
      return false;
    }
    for (auto &q : p) {
      q->cdcReady = phase == Ready;
      q->r.c = false;
      if (op == 0x8b)
        q->r.d[0] = unsigned(raw[12]) << 24 | raw[13] << 16 | raw[14] << 8 | raw[15];
      q->instructionRTS();
    }
    return true;
  }

  // Only promote a contiguous load after control actually enters it. Directory
  // sectors, filename tables preceding the entry and other buffers stay data.
  void enter(unsigned pc) {
    unsigned end = pc;
    while (end < source.size() && source[end] == source[pc] + int(end - pc) &&
           analysis.known(LinearPram + end))
      ++end;
    auto &mem = analysis.p[0]->mem;
    for (unsigned i = pc; i + 1 < end && analysis.candidates.size() < analysis.candidateBudget; i += 2) {
      unsigned opcode = mem[LinearPram + i] << 8 | mem[LinearPram + i + 1];
      analysis.candidates.insert(((1ull << 20 | i) << 16) | opcode);
    }
    std::cout << "CDC entry pc=" << pc << " disc byte=" << source[pc] << " length=" << end - pc << "\n";
    std::fill(source.begin() + pc, source.begin() + end, -1);
    ++analysis.cdcEntries;
  }

  void run(unsigned init, unsigned main, unsigned interrupt, bool resume = false) {
    auto &p = analysis.p;
    bool awaitEcho = resume, awaitClear = false;
    handover.clear();
    wordWritten = granted = false;
    const int previous = p[0]->ipCommand;
    if (!resume) {
      for (auto &q : p) {
        q->restore();
        q->cpu = Cpu::MegaCDSub;
        q->power();
        q->discPath = true;
        for (unsigned i = 0; i < 8; ++i)
          q->r.d[i] = (u32)q->unknown(i), q->r.a[i] = (u32)q->unknown(8 + i);
        q->r.a[7] = 0x5ffc;
        q->begin(init);
      }
    }
    unsigned pc = init;
    bool initializing = !resume;
    unsigned statusReturn = 0;
    while (spent++ < 2'000'000 && analysis.steps < analysis.stepBudget) {
      ++analysis.steps;
      pc = (p[0]->r.pc - 4) & 0xffffff;
      if ((pc & 1) || pc >= source.size() || !analysis.known(LinearPram + pc) ||
          !analysis.known(LinearPram + pc + 1))
        break;
      bool valid = true;
      for (auto &q : p) {
        q->log.clear();
        valid &= !q->r.stop && q->r.pc == p[0]->r.pc && q->r.ir == p[0]->r.ir;
      }
      if (!valid)
        break;
      if (initializing && p[0]->r.ir == 0x4e75 && p[0]->r.a[7] == 0x5ffc) {
        initializing = false;
        for (auto &q : p)
          q->begin(main);
        continue;
      }
      if (pc < 0x6000 && pc != 0x5f10 && pc != 0x5f22)
        break;
      if (pc == 0x5f10) { // _WAITVSYNC: one SP level-2 callback before resuming the caller
        for (auto &q : p)
          q->begin(interrupt);
        continue;
      }
      if (pc == 0x5f22) { // _CDBIOS
        // Initialization can depend on drive status. Keep only the continuation
        // independent of the volatile registers and status returned by the BIOS.
        unsigned op = p[0]->r.d[0] & 65535;
        if (initializing && (op == 0x10 || op == 0x81)) {
          for (auto &q : p) {
            if ((q->r.d[0] & 65535) != op)
              return;
            for (unsigned i = 0; i < 2; ++i)
              q->r.d[i] = (u32)q->unknown(i), q->r.a[i] = (u32)q->unknown(i + 8);
            q->instructionRTS();
          }
          if (op == 0x81)
            statusReturn = (p[0]->r.pc - 4) & 0xffffff;
          continue;
        }
        if (!command())
          break;
        continue;
      }
      // Explore the fallthrough of a short backwards status poll in SP_INIT.
      unsigned branch = p[0]->r.ir;
      if (initializing && statusReturn && pc - statusReturn < 16 &&
          (branch & 0xf080) == 0x6080 && (branch & 0xf00) >= 0x200 &&
          pc + 2 + int(static_cast<signed char>(branch)) < statusReturn) {
        statusReturn = 0;
        for (auto &q : p)
          q->begin(pc + 2);
        continue;
      }
      if (source[pc] >= 0 && source[pc + 1] == source[pc] + 1) {
        enter(pc);
        // Only a unique command following a main DMNA write, with split
        // mode explicitly cleared by SP_INIT, can authorize this handoff.
        if (!resume && !granted && analysis.requests.size() == 1 &&
            std::all_of(p.begin(), p.end(), [](auto &q) {
              return q->wordControl >= 0 && !(q->wordControl & 4);
            })) {
          granted = true;
          for (auto &q : p) {
            q->ipCommand = analysis.requests.begin()->first;
            q->wordControl = 2;
          }
        }
      }
      for (auto &q : p) {
        q->statusWrite = -1;
        q->r.ird = q->r.ir;
        q->instructionTable[q->r.ird]();
        for (auto i : q->log)
          if (i >= LinearPram && i < LinearWram)
            source[i - LinearPram] = -1;
      }
      // RET alone is not an acknowledgement. Wait for the sub CPU to
      // echo the old command, consume its clear and clear status in turn.
      if (awaitEcho || awaitClear) {
        int expected = awaitEcho ? previous : 0;
        if (std::all_of(p.begin(), p.end(), [&](auto &q) { return q->statusWrite == expected; })) {
          if (awaitEcho) {
            for (auto &q : p)
              q->ipCommand = 0;
            awaitEcho = false;
            awaitClear = true;
          } else if (analysis.requests.empty()) {
            // No new handoff: the main CPU keeps Word RAM. Private PRAM
            // transfers and entries remain possible within this command.
            awaitClear = false;
          } else {
            for (auto &q : p) {
              if (q->wordControl != 1)
                return;
              // The main CPU may have changed any byte since RET.
              // Do not carry payload from an earlier sector into a short reply.
              std::erase_if(q->dirty, [&](unsigned i) {
                if (i < LinearWram)
                  return false;
                q->mem[i] = q->base[i];
                q->dirtyMark[i] = 0;
                return true;
              });
              q->ipCommand = analysis.requests.begin()->first;
              q->wordControl = 2;
            }
            awaitClear = false;
            granted = true;
          }
        }
      }
      if (wordWritten && std::all_of(p.begin(), p.end(), [](auto &q) {
            return q->wordControl >= 0 && (q->wordControl & 5) == 1;
          })) {
        handover.assign(262144, -1);
        for (unsigned i : p[0]->dirty)
          if (i >= LinearWram && analysis.known(i))
            handover[i - LinearWram] = p[0]->mem[i];
        break;
      }
    }
    std::cout << "CDC requests=" << analysis.requests.size() << " handover=" << handover.size() << "\n";
    std::cout << "CDC analysis stopped at " << std::hex << pc << " D0=" << unsigned(p[0]->r.d[0])
              << std::dec << " after " << transferred << " sectors\n";
  }
};
