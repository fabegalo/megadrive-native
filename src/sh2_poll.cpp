// Native blocks preserve logical retirement and all observable device/synchronization state.
namespace mdn {
bool poll_enabled = true;
std::uint64_t poll_iterations = 0;
std::uint64_t cached_poll_instructions = 0;
extern std::uint64_t fused_poll_instructions;
struct CachedPoll {
  unsigned ways[4], externalMask, dmaRequests = 0;
  unsigned frtFrequency, frtShift, wdtFrequency;
  unsigned repeatKind = 0, loopClocks = 0, dataAddress = 0, dataEntry = 0, dataWay = 0;
  bool checkPeripheralIRQ, frtCanIRQ, wdtCanIRQ, watchdog;
};
bool peripheral_irq_eligible(const DeviceSH2 &c) {
  unsigned mask = c.regs.SR.I;
  return (c.frt.pendingOutputIRQ && mask < c.intc.iprb.frtip) ||
         (c.dmac.pendingIRQ && mask < c.intc.ipra.dmacip) ||
         (c.wdt.pendingIRQ && mask < c.intc.ipra.wdtip) ||
         ((c.sci.pendingTransmitEmptyIRQ || c.sci.pendingReceiveFullIRQ) &&
          mask < c.intc.iprb.sciip);
}
template <unsigned Physical, unsigned Source, unsigned Bytes, unsigned Displacement,
          unsigned... Opcodes>
bool prepare_cached_poll(DeviceSH2 &c, unsigned pc, CachedPoll &poll) {
  using namespace ares;
  constexpr unsigned words[] = {Opcodes...};
  if (pc >> 29 != 0 || !c.cache.enable || c.exceptions || c.regs.PC != pc + 4 ||
      !MegaDrive::m32x.io.adapterReset || !MegaDrive::scheduler.running() ||
      c.regs.PPM != SH2::Branch::Step || c.debugger.tracer.instruction->enabled())
    return false;
  poll.externalMask = sh2_irq_eligibility[c.regs.SR.I];
  if (c.pendingExternal & poll.externalMask)
    return false;
  // These private control registers cannot change until an IRQ, exception or DMA exits.
  poll.checkPeripheralIRQ = c.regs.SR.I < c.intc.highestPriority;
  constexpr unsigned frtShifts[] = {3, 5, 7, 0};
  constexpr unsigned wdtFrequencies[] = {2, 64, 128, 256, 512, 1024, 4096, 8192};
  poll.frtShift = frtShifts[c.frt.tcr.cks];
  poll.frtFrequency = 1u << poll.frtShift;
  poll.wdtFrequency = wdtFrequencies[c.wdt.wtcsr.cks];
  poll.watchdog = c.wdt.wtcsr.tme && !c.wdt.wtcsr.wtit;
  poll.frtCanIRQ =
      c.regs.SR.I < c.intc.iprb.frtip && (c.frt.tier.ovie || c.frt.tier.ociae || c.frt.tier.ocibe);
  poll.wdtCanIRQ = poll.watchdog && c.regs.SR.I < c.intc.ipra.wdtip;
  if (c.dmac.dmaor.dme && !c.dmac.dmaor.nmif && !c.dmac.dmaor.ae)
    for (unsigned ch = 0; ch < 2; ++ch)
      if (c.dmac.chcr[ch].de && !c.dmac.chcr[ch].te) {
        if (c.dmac.chcr[ch].ar || c.dmac.drcr[ch] != 0)
          return false;
        poll.dmaRequests |= 1 << ch;
      }
  // MMIO reads and register-only operations preserve these lines; DMA/IRQs exit the block.
  unsigned address = (Source == 16 ? c.regs.GBR : c.regs.R[Source]) + Displacement;
  if (address >> 29 > 1 || (address & (Bytes - 1)))
    return false;
  bool dataHit = false;
  if (address >> 29 == 0) {
    unsigned entry = address >> 4 & 63, tag = address >> 10 & 0x7ffff;
    for (int way = 3; way >= 0; --way)
      if (c.cache.tags[unsigned(way) * 64 + entry] == tag) {
        dataHit = true;
        poll.dataEntry = entry;
        poll.dataWay = unsigned(way);
        break;
      }
    // A cache refill could evict the validated code; warm it through ordinary AOT first.
    if (!dataHit && (!c.cache.disableData || address == pc))
      return false;
  }
  poll.dataAddress = address & 0x1fffffff;
  if (dataHit)
    poll.repeatKind = 1;
  else if (poll.dataAddress >= 0x06000000 && poll.dataAddress + Bytes <= 0x06040000)
    poll.repeatKind = 2;
  else if (poll.dataAddress >= 0x4020 && poll.dataAddress + Bytes <= 0x4030)
    poll.repeatKind = 3;
  else if (Bytes <= 2 && (poll.dataAddress & ~1u) == 0x410a)
    poll.repeatKind = 4;
  if (poll.repeatKind)
    poll.loopClocks = sizeof...(Opcodes) + (poll.repeatKind >= 3 ? (Bytes == 4 ? 2 : 1) : 0);
  for (unsigned i = 0; i < sizeof...(Opcodes); ++i) {
    unsigned a = Physical + 2 * i, entry = a >> 4 & 63, tag = a >> 10 & 0x7ffff;
    bool found = false;
    for (int way = 3; way >= 0; --way)
      if (c.cache.tags[unsigned(way) * 64 + entry] == tag) {
        auto &line = c.cache.lines[unsigned(way) * 64 + entry];
        if ((unsigned(line.bytes[a & 15]) << 8 | line.bytes[(a & 15) + 1]) != words[i])
          return false;
        poll.ways[i] = unsigned(way);
        found = true;
        break;
      }
    if (!found)
      return false;
  }
  return true;
}

[[gnu::always_inline]] void step_without_sync(DeviceSH2 &c, unsigned clocks) {
  c.frt.run(clocks);
  c.wdt.run(clocks);
  static_cast<ares::MegaDrive::Thread &>(c).step(clocks);
  c.cyclesUntilSh2Sync -= clocks;
  c.cyclesUntilM68kSync -= clocks;
  auto &wait = ares::MegaDrive::m32x.vdp.framebufferWait;
  wait -= nall::min(clocks, wait);
}

[[gnu::always_inline]] unsigned poll_word(const CachedPoll &poll, unsigned address) {
  using namespace ares::MegaDrive;
  if (poll.repeatKind == 2)
    return unsigned(m32x.sdram[(address & 0x3ffff) >> 1]);
  if (poll.repeatKind == 3)
    return unsigned(m32x.communication[address >> 1 & 7]);
  return unsigned(m32x.vdp.framebufferActive) |
         (unsigned(vdp.refreshing() || m32x.vdp.framebufferEngaged()) << 1) |
         (unsigned(!m32x.vdp.paletteEngaged()) << 13) | (unsigned(m32x.vdp.hblank) << 14) |
         (unsigned(m32x.vdp.vblank) << 15);
}

template <unsigned Bytes>
[[gnu::always_inline]] unsigned read_poll(DeviceSH2 &c, const CachedPoll &poll) {
  unsigned raw = 0;
  if (poll.repeatKind == 1) {
    auto &line = c.cache.lines[poll.dataWay * 64 + poll.dataEntry];
    for (unsigned i = 0; i < Bytes; ++i)
      raw = raw << 8 | unsigned(line.bytes[(poll.dataAddress & 15) + i]);
    c.cache.lrus[poll.dataEntry] = c.cache.lruUpdate[poll.dataWay][c.cache.lrus[poll.dataEntry]];
    return raw;
  }
  auto word = [&](unsigned address) {
    if (poll.repeatKind >= 3)
      sh2_tick(c, 1);
    unsigned value = poll_word(poll, address);
    if (poll.repeatKind >= 3)
      c.cyclesUntilRecompilerExit = 0; // same syncAll/syncM68k effect with the JIT disabled
    return value;
  };
  raw = word(poll.dataAddress & ~1u);
  if constexpr (Bytes == 1)
    raw = poll.dataAddress & 1 ? raw & 255 : raw >> 8;
  if constexpr (Bytes == 4)
    raw = raw << 16 | word(poll.dataAddress + 2);
  return raw;
}

template <unsigned Physical, unsigned Dest, unsigned Bytes, bool Swap, unsigned Length>
[[gnu::always_inline]] unsigned advance_poll(DeviceSH2 &c, bool master, unsigned pc,
                                             const CachedPoll &poll) {
  using namespace ares::MegaDrive;
  if (!poll.loopClocks)
    return 0;
  int budget = std::min(c.cyclesUntilSh2Sync, c.cyclesUntilM68kSync) - 1;
  if (budget <= 0 || c.frt.counter >= poll.frtFrequency)
    return 0;
  budget = std::min(budget, 31);
  // FEN can change when the local autofill wait expires, even without a yield.
  if (poll.repeatKind == 4 && m32x.vdp.framebufferWait > 0)
    budget = std::min(budget, m32x.vdp.framebufferWait - 1);
  if (poll.frtCanIRQ)
    budget = std::min(budget, int(poll.frtFrequency - c.frt.counter - 1));
  if (poll.watchdog) {
    if (c.wdt.counter >= poll.wdtFrequency)
      return 0;
    if (poll.wdtCanIRQ)
      budget = std::min(budget, int(poll.wdtFrequency - c.wdt.counter - 1));
  }
  if (budget <= 0)
    return 0;
  unsigned ticks = (unsigned(c.frt.counter) + unsigned(budget)) >> poll.frtShift;
  if (ticks > 1 && (c.frt.ftcsr.cclra || unsigned(c.frt.frc) + ticks > 0xffff))
    budget = std::min(budget, int(2 * poll.frtFrequency - c.frt.counter - 1));
  unsigned whole = unsigned(budget) / poll.loopClocks;
  bool prefix = unsigned(budget) % poll.loopClocks >= poll.loopClocks - 1;
  unsigned clocks = whole * poll.loopClocks + (prefix ? poll.loopClocks - 1 : 0);
  if (!clocks)
    return 0;
  // shortcut: only pinned cache-hit, SDRAM, communication and framebuffer-status reads.
  // Revisit this proof when their bus/device semantics change.
  if (poll.repeatKind != 1) {
    unsigned raw = poll_word(poll, poll.dataAddress & ~1u);
    if constexpr (Bytes == 1)
      raw = poll.dataAddress & 1 ? raw & 255 : raw >> 8;
    if constexpr (Bytes == 4)
      raw = raw << 16 | poll_word(poll, poll.dataAddress + 2);
    // A real load may have yielded before its branch; never reuse a stale observation.
    if (c.regs.R[Dest] != sh2_poll_value<Bytes, Swap>(raw))
      return 0;
  }
  step_without_sync(c, clocks);
  unsigned retired = whole * Length + (prefix ? Length - 1 : 0);
  (master ? shm_retired : shs_retired) += retired;
  cached_poll_instructions += retired;
  fused_poll_instructions += retired;
  poll_iterations += whole;
  if (prefix) {
    auto touch = [&](unsigned entry, unsigned way) {
      c.cache.lrus[entry] = c.cache.lruUpdate[way][c.cache.lrus[entry]];
    };
    touch(Physical >> 4 & 63, poll.ways[0]);
    if (poll.repeatKind == 1)
      touch(poll.dataEntry, poll.dataWay);
    for (unsigned i = 1; i < Length - 1; ++i)
      touch((Physical + 2 * i) >> 4 & 63, poll.ways[i]);
    c.regs.PC = pc + 2 * (Length - 1) + 4;
  }
  return prefix ? 2 : 1;
}

template <unsigned Count>
[[gnu::always_inline]] bool fuse_cached_steps(DeviceSH2 &c, bool master, const CachedPoll &poll) {
  static_assert(Count >= 2 && Count <= 3);
  // No yield or eligible timer IRQ may separate these register-only instructions.
  if (c.cyclesUntilSh2Sync <= int(Count) || c.cyclesUntilM68kSync <= int(Count) ||
      c.frt.counter >= poll.frtFrequency ||
      (poll.frtCanIRQ && c.frt.counter + Count >= poll.frtFrequency))
    return false;
  // Only the 1-cycle FRT mode can increment more than once in this short window.
  if (Count > poll.frtFrequency && (c.frt.ftcsr.cclra || unsigned(c.frt.frc) + Count > 0xffff))
    return false;
  if (poll.watchdog && (c.wdt.counter >= poll.wdtFrequency ||
                        (poll.wdtCanIRQ && c.wdt.counter + Count >= poll.wdtFrequency)))
    return false;
  // Exact non-yielding portion of the pinned SH7604::step; budgets remain positive.
  step_without_sync(c, Count);
  (master ? shm_retired : shs_retired) += Count;
  cached_poll_instructions += Count;
  fused_poll_instructions += Count;
  return true;
}

template <unsigned Physical, void (*Operation)(ares::SH2 &), unsigned Dest = 0, unsigned Bytes = 0>
[[gnu::always_inline]] bool cached_poll_instruction(DeviceSH2 &c, bool master,
                                                    const CachedPoll &poll, unsigned index) {
  using namespace ares;
  using namespace ares::MegaDrive;
  sh2_tick(c, 1);
  if (c.exceptions || c.debugger.tracer.instruction->enabled()) {
    c.exceptionHandler();
    if constexpr (SH2::Accuracy::AddressErrors) {
      if ((c.regs.PC & 1) || c.regs.PC >> 29 == SH2::Area::IO) {
        c.addressErrorCPU();
        c.intc.run();
        c.dmac.run();
        c.dmac.dreq[1] = 0;
        return false;
      }
    }
    c.regs.ID = 0;
    unsigned pc = c.regs.PC - 4;
    if (pc & 1)
      missing(master ? "sh2-master" : "sh2-slave", pc);
    unsigned opcode = fetch_sh2_word(c, pc);
    sh2_trace(c, opcode);
    run_prepared_sh2(c, master, pc, opcode);
    c.instructionEpilogue();
    c.intc.run();
    c.dmac.run();
    c.dmac.dreq[1] = 0;
    return false;
  }
  constexpr unsigned entry = Physical >> 4 & 63;
  c.cache.lrus[entry] = c.cache.lruUpdate[poll.ways[index]][c.cache.lrus[entry]];
  c.regs.ID = 0;
  ++(master ? shm_retired : shs_retired);
  ++cached_poll_instructions;
  if constexpr (Bytes != 0) {
    if (poll.repeatKind)
      c.regs.R[Dest] = sh2_poll_value<Bytes, false>(read_poll<Bytes>(c, poll));
    else
      Operation(c);
  } else
    Operation(c);
  c.instructionEpilogue();
  bool interrupt = poll.checkPeripheralIRQ && peripheral_irq_eligible(c);
  if (interrupt)
    c.intc.run();
  bool dma =
      ((poll.dmaRequests & 1) && c.dmac.dreq[0]) || ((poll.dmaRequests & 2) && c.dmac.dreq[1]);
  if (dma)
    c.dmac.run();
  c.dmac.dreq[1] = 0;
  return !interrupt && !dma && !c.exceptions && !(c.pendingExternal & poll.externalMask) &&
         scheduler.running() && m32x.io.adapterReset && !c.debugger.tracer.instruction->enabled();
}
template <unsigned Physical, unsigned Opcode, void (*Operation)(ares::SH2 &)>
[[gnu::always_inline]] bool poll_instruction(DeviceSH2 &c, bool master, unsigned expectedPC) {
  using namespace ares;
  using namespace ares::MegaDrive;
  scheduler.synchronize();
  if (!m32x.io.adapterReset || c.regs.PC != expectedPC + 4 || c.regs.PPM != SH2::Branch::Step ||
      c.exceptions || sh2_irq_eligible(c.pendingExternal, c.regs.SR.I))
    return false;
  sh2_tick(c, 1);
  c.exceptionHandler();
  if constexpr (SH2::Accuracy::AddressErrors) {
    if ((c.regs.PC & 1) || c.regs.PC >> 29 == SH2::Area::IO) {
      c.addressErrorCPU();
      return true;
    }
  }
  c.regs.ID = 0;
  unsigned pc = c.regs.PC - 4;
  unsigned opcode = pc == expectedPC ? fetch_sh2_word(c, (expectedPC & 0xe0000000) | Physical)
                                     : fetch_sh2_word(c, pc);
  sh2_trace(c, opcode);
  if (pc == expectedPC && opcode == Opcode) {
    ++(master ? shm_retired : shs_retired);
    Operation(c);
  } else {
    run_prepared_sh2(c, master, pc, opcode);
  }
  c.instructionEpilogue();
  c.intc.run();
  c.dmac.run();
  c.dmac.dreq[1] = 0;
  return true;
}
} // namespace mdn
