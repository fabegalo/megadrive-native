"""Create audited build-local overlays; never modify pinned upstream sources."""
import hashlib, json, pathlib, re, subprocess, sys
root=pathlib.Path(__file__).resolve().parents[1]
a=root/'external/ares'; out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
# Obsolete build-owned source from the former dormant SH-2 integration.
if (out/'sh2.cpp').is_file(): (out/'sh2.cpp').unlink()
lock=json.loads((root/'deps.lock.json').read_text())
# A checkout is checked with Git; a release package against its exported Git blob ids.
if (a/'.git').exists() or not (a.parent/'ares-source.json').exists():
    rev=subprocess.check_output(['git','-C',str(a),'rev-parse','HEAD'],text=True).strip()
    if rev!=lock['ares']['revision']: raise SystemExit('ares revision mismatch')
    subprocess.run(['git','-C',str(a),'diff','--exit-code','HEAD','--','ares','nall','libco','thirdparty','mia','LICENSE'],check=True,stdout=subprocess.DEVNULL)
else:
    sys.path.insert(0,str(root/'scripts'))
    from verify_package import verify_ares_export
    rev=lock['ares']['revision']
    verify_ares_export(a,rev)
receipts={}
def read(p): return (a/p).read_text(encoding='utf-8')
def put(name,s,origin):
    (out/name).parent.mkdir(parents=True,exist_ok=True)
    if not (out/name).exists() or (out/name).read_text(encoding='utf-8')!=s: (out/name).write_text(s,encoding='utf-8')
    receipts[name]={'input':origin,'input_sha256':hashlib.sha256((a/origin).read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(s.encode()).hexdigest()}
def includes(s,folder):
    return re.sub(r'#include "([^\"]+)"',lambda m:'#include "'+(a/folder/m[1]).as_posix()+'"',s)

def bind_sh2(s):
    bindings={'step':'sh2_tick','busReadByte':'sh2_bus_read_byte','busReadWord':'sh2_bus_read_word','busReadLong':'sh2_bus_read_long','busWriteByte':'sh2_bus_write_byte','busWriteWord':'sh2_bus_write_word','busWriteLong':'sh2_bus_write_long'}
    for name,target in bindings.items():
        s=s.replace(f'self->{name}(',f'mdn::{target}(*self,')
        s=re.sub(r'(?<![\w:>])'+name+r'\(',f'mdn::{target}(*this,',s)
    return s

def irq_updates(s):
    return re.sub(r'((?:m32x\.)?(?:shm|shs))\.irq\.(?:pwm|cmd|hint|vint|vres)\.(?:active|enable)\s*=(?!=)[^;]+;',lambda m:m[0]+' '+m[1]+'.refreshIrqs();',s)
put('component/processor/m68000/m68000.hpp',read('ares/component/processor/m68000/m68000.hpp').replace('struct M68000 {','struct M68000 {\n  friend struct Decoder;'),'ares/component/processor/m68000/m68000.hpp')
s=read('ares/component/processor/m68000/m68000.cpp')
s=s.replace('#include "instruction.cpp"','auto M68000::instruction() -> void { mdn::missing("68000-interpreter", r.pc-4); }\nM68000::M68000() {}')
s='#include "aot.hpp"\n'+includes(s,'ares/component/processor/m68000')
s=s.replace((a/'ares/component/processor/m68000/m68000.hpp').as_posix(),(out/'component/processor/m68000/m68000.hpp').as_posix())
put('m68k-native.inc',s,'ares/component/processor/m68000/m68000.cpp')
s=read('ares/component/processor/z80/z80.cpp').replace('#include "instruction.cpp"','')
s=s.replace('instruction(WZ);','if(WZ != 0xff) mdn::missing("z80-im0-vector", PC); instructionRST_o(7);')
s='#include "aot.hpp"\n'+includes(s,'ares/component/processor/z80')
put('z80-native.inc',s,'ares/component/processor/z80/z80.cpp')
for cpu,hook in [('cpu','step_m68k'),('apu','step_z80'),('mcd','step_sub68k')]:
    original=f'ares/md/{cpu}/{cpu}.cpp'
    s=read(original)
    if s.count('  instruction();')!=1: raise SystemExit('unexpected CPU hook')
    s=s.replace('  instruction();',f'  mdn::{hook}();')
    if cpu=='mcd':
        # Backup RAM belongs to the machine, including sessions with an empty tray.
        block='  if(auto fp = system.pak->read("backup.ram")) {\n    bram.load(fp);\n  }\n'
        if s.count(block)!=1: raise SystemExit('unexpected backup RAM load')
        s=s.replace(block,'').replace('  bram.allocate   (  8_KiB >> 0);','  bram.allocate   (  8_KiB >> 0);\n'+block)
    put(cpu+'.cpp','#include "aot.hpp"\n'+includes(s,f'ares/md/{cpu}'),original)
# Decoder tables exist in the offline compiler only; they are not linked into sessions.
s=read('ares/component/processor/m68000/instruction.cpp')
s=s[s.index('M68000::M68000()'):].replace('M68000::M68000()','Decoder::Decoder()')
s=s.replace('instructionTable[id] = [=, this] { return instruction##name(__VA_ARGS__); };','text[id] = make(#name, __VA_ARGS__);')
s=s.replace('assert(!instructionTable[id]);','assert(text[id].empty());').replace('instructionTable[id] = {};','text[id].clear();').replace('if(instructionTable[opcode])','if(!text[opcode].empty())')
s=s.replace('make(#name, __VA_ARGS__)','make(#name __VA_OPT__(,) __VA_ARGS__)')
put('decoder.inc',s,'ares/component/processor/m68000/instruction.cpp')
# Offline cold-preparation probe: the same table bound to an analysis-only memory model in
# mdn-codegen; sessions never link it.
s=read('ares/component/processor/m68000/instruction.cpp')
s=s[s.index('M68000::M68000()'):].replace('M68000::M68000()','Probe::Probe()')
s=s.replace('    disassembleTable[id] = [=, this] { return disassemble##name(__VA_ARGS__); }; \\\n','').replace('    disassembleTable[id] = {}; \\\n','')
if 'disassembleTable' in s: raise SystemExit('unexpected 68000 table layout')
put('probe.inc',s,'ares/component/processor/m68000/instruction.cpp')
# Keep presentation synchronous so the session owns frame delivery and shutdown.
ares_header=read('ares/ares/ares.hpp').replace('static constexpr bool Threaded = true','static constexpr bool Threaded = false')
put('ares/scheduler/scheduler.cpp',read('ares/ares/scheduler/scheduler.cpp').replace('inline auto Scheduler::synchronize() -> void {','inline auto Scheduler::synchronize() -> void {\n  if(_mode == Mode::Run) return;'),'ares/ares/scheduler/scheduler.cpp')
put('ares/scheduler/scheduler.hpp',read('ares/ares/scheduler/scheduler.hpp').replace('  auto synchronizing() const -> bool;','  auto synchronizing() const -> bool;\n  auto running() const -> bool { return _mode == Mode::Run; }'),'ares/ares/scheduler/scheduler.hpp')
# SH-2 semantics and devices are retained; neither upstream executor is linked.
header=read('ares/md/m32x/m32x.hpp').replace('struct SH7604 : SH2, Thread {','struct SH7604 final : SH2, Thread {')
header=header.replace('    } irq;', '''    } irq;
    u32 pendingExternal = 0;  //derived host cache; not a guest register
    auto refreshIrqs() -> void {
      pendingExternal = ((irq.pwm.active & irq.pwm.enable) << 0)
                      | ((irq.cmd.active & irq.cmd.enable) << 1)
                      | ((irq.hint.active & irq.hint.enable) << 2)
                      | ((irq.vint.active & irq.vint.enable) << 3)
                      | ((irq.vres.active & irq.vres.enable) << 4);
    }''')
for method in ('readInternal','writeInternal','readInternalIO','writeInternalIO'):
    header=header.replace(f'{method}(n1 upper',f'{method}(SH7604& requester, n1 upper')
put('md/m32x/m32x.hpp',header,'ares/md/m32x/m32x.hpp')
s=read('ares/component/processor/sh2/sh2.hpp')
s=includes(s,'ares/component/processor/sh2').replace((a/'ares/component/processor/sh2/accuracy.hpp').as_posix(),(out/'sh2-accuracy.hpp').as_posix())
state=read('ares/component/processor/sh2/sh7604/sh7604.hpp')
state=state.replace('  struct Cache {\n    maybe<SH2&> self;', '  struct Cache {\n    maybe<SH2&> self;\n    u32 nativeFetchKey = 0xffffffff, nativeFetchIndex = 0; //derived host hint')
state=state.replace('  struct INTC {\n    maybe<SH2&> self;', '''  struct INTC {
    maybe<SH2&> self;
    u32 highestPriority = 0;  //derived host cache; not serialized as hardware
    auto refreshPriority() -> void {
      highestPriority = ipra.dmacip;
      if(highestPriority < ipra.wdtip) highestPriority = ipra.wdtip;
      if(highestPriority < iprb.frtip) highestPriority = iprb.frtip;
      if(highestPriority < iprb.sciip) highestPriority = iprb.sciip;
    }''')
put('sh2-peripheral-state.hpp',state,'ares/component/processor/sh2/sh7604/sh7604.hpp')
s=s.replace('#include "'+(a/'ares/component/processor/sh2/sh7604/sh7604.hpp').as_posix()+'"','#include "sh2-peripheral-state.hpp"')
put('component/processor/sh2/sh2.hpp',s,'ares/component/processor/sh2/sh2.hpp')
put('sh2-accuracy.hpp',read('ares/component/processor/sh2/accuracy.hpp').replace('static constexpr bool Interpreter = 0 | Reference | !recompiler::generic::supported','static constexpr bool Interpreter = true'),'ares/component/processor/sh2/accuracy.hpp')
s=includes(read('ares/component/processor/sh2/sh2.cpp'),'ares/component/processor/sh2')
s=s.replace((a/'ares/component/processor/sh2/sh2.hpp').as_posix(),(out/'component/processor/sh2/sh2.hpp').as_posix())
timer=read('ares/component/processor/sh2/sh7604/timer.cpp')
timer=timer.replace('static constexpr u32 frequencies[4] = {8, 32, 128, 1};','static constexpr u32 shifts[4] = {3, 5, 7, 0};').replace('auto frequency = frequencies[tcr.cks];','auto shift = shifts[tcr.cks];')
timer=timer.replace('static constexpr u32 frequencies[8] = {2, 64, 128, 256, 512, 1024, 4096, 8192};','static constexpr u32 shifts[8] = {1, 6, 7, 8, 9, 10, 12, 13};').replace('auto frequency = frequencies[wtcsr.cks];','auto shift = shifts[wtcsr.cks];')
timer=timer.replace('auto increments = counter / frequency;','auto increments = counter >> shift;').replace('counter -= increments * frequency;','counter &= (1u << shift) - 1;').replace('counter %= frequency;','counter &= (1u << shift) - 1;')
put('sh2-timer.inc',timer,'ares/component/processor/sh2/sh7604/timer.cpp')
peripherals=includes(read('ares/component/processor/sh2/sh7604/sh7604.cpp'),'ares/component/processor/sh2/sh7604')
peripherals=peripherals.replace('#include "'+(a/'ares/component/processor/sh2/sh7604/timer.cpp').as_posix()+'"','#include "sh2-timer.inc"')
for name in ('bus','cache'):
    original=f'ares/component/processor/sh2/sh7604/{name}.cpp'
    body=bind_sh2(read(original))
    if name=='cache':
        pattern=r'(auto SH2::Cache::(?:power|writeAddress|purge)\([^)]*\) -> void \{)'
        body,count=re.subn(pattern,r'\1\n  nativeFetchKey = 0xffffffff;',body)
        if count!=4:raise SystemExit('unexpected cache tag mutation hooks')
    body=body.replace('auto SH2::readWord(', '[[gnu::always_inline]] auto SH2::readWord(').replace('auto SH2::Cache::read(', '[[gnu::always_inline]] auto SH2::Cache::read(')
    put(f'sh2-{name}.inc',body,original)
    peripherals=peripherals.replace('#include "'+(a/original).as_posix()+'"',f'#include "sh2-{name}.inc"')
put('sh2-peripherals.inc',peripherals,'ares/component/processor/sh2/sh7604/sh7604.cpp')
for name in ('io','interrupts','dma'):
    original=f'ares/component/processor/sh2/sh7604/{name}.cpp'
    body=read(original)
    if name=='io':body=re.sub(r'intc\.ipr[ab]\.\w+\s*=(?!=)[^;]+;',lambda m:m[0]+' intc.refreshPriority();',body)
    if name=='interrupts':body=body.replace('  if(self->frt.pendingOutputIRQ)', '  if(self->SR.I >= highestPriority) return;\n\n  if(self->frt.pendingOutputIRQ)')
    if name=='dma':body=body.replace('auto SH2::DMAC::run() -> void {','auto SH2::DMAC::run() -> void {\n  if(!dmaor.dme || dmaor.nmif || dmaor.ae) return;')
    put(f'sh2-{name}.inc',body,original)
    peripherals=peripherals.replace('#include "'+(a/original).as_posix()+'"',f'#include "sh2-{name}.inc"')
put('sh2-peripherals.inc',peripherals,'ares/component/processor/sh2/sh7604/sh7604.cpp')
s=s.replace('#include "'+(a/'ares/component/processor/sh2/sh7604/sh7604.cpp').as_posix()+'"','#include "sh2-peripherals.inc"')
put('sh2-exceptions.inc',bind_sh2(read('ares/component/processor/sh2/exceptions.cpp')).replace('auto SH2::exceptionHandler(', '[[gnu::always_inline]] auto SH2::exceptionHandler('),'ares/component/processor/sh2/exceptions.cpp')
s=s.replace('#include "'+(a/'ares/component/processor/sh2/exceptions.cpp').as_posix()+'"','#include "sh2-exceptions.inc"')
serialization=read('ares/component/processor/sh2/serialization.cpp').replace('  s(vcrwdt.witv);\n}', '  s(vcrwdt.witv);\n  refreshPriority();\n}')
serialization=serialization.replace('auto SH2::serialize(serializer& s) -> void {','auto SH2::serialize(serializer& s) -> void {\n  cache.nativeFetchKey = 0xffffffff;')
put('sh2-serialization.inc',serialization,'ares/component/processor/sh2/serialization.cpp')
s=s.replace('#include "'+(a/'ares/component/processor/sh2/serialization.cpp').as_posix()+'"','#include "sh2-serialization.inc"')
instruction=read('ares/component/processor/sh2/instruction.cpp')
begin=instruction.index('auto SH2::instruction()')
end=instruction.index('auto SH2::instructionEpilogue()')
instruction=instruction[:begin]+'auto SH2::instruction() -> void { mdn::missing("sh2-interpreter", PC-4); }\n'+instruction[end:instruction.index('auto SH2::execute(')]+'auto SH2::execute(u16) -> void { mdn::missing("sh2-decoder", PC-4); }\n'
put('sh2-instruction.inc',instruction,'ares/component/processor/sh2/instruction.cpp')
s=s.replace('#include "'+(a/'ares/component/processor/sh2/instruction.cpp').as_posix()+'"','#include "sh2-instruction.inc"')
put('sh2-native.inc','#include "aot.hpp"\n'+s,'ares/component/processor/sh2/sh2.cpp')
s=read('ares/md/m32x/sh7604.cpp')
if s.count('m32x.readInternal(')!=5 or s.count('m32x.writeInternal(')!=5:
    raise SystemExit('unexpected SH-2 internal bus callers')
s=s.replace('m32x.readInternal(', 'm32x.readInternal(*this, ').replace('m32x.writeInternal(', 'm32x.writeInternal(*this, ')
if s.count('  SH2::instruction();')!=1: raise SystemExit('unexpected SH-2 hook')
s=s.replace('  SH2::instruction();','  if(regs.PPC == regs.PC && mdn::run_sh2_block(*this, this == &m32x.shm)) continue;\n  mdn::step_sh2(*this, this == &m32x.shm);')
s=s.replace('  if(!regs.ID) {','  if(!regs.ID && mdn::sh2_irq_eligible(pendingExternal, regs.SR.I)) {')
s=s.replace('irq.vres.active = 0);','irq.vres.active = 0, refreshIrqs());')
s=s.replace('  irq.vres.enable = 1;', '  irq.vres.enable = 1; refreshIrqs();')
# Retain an instruction safe point without re-entering std::function for every opcode.
s=s.replace('auto M32X::SH7604::main() -> void {','[[gnu::flatten]] auto M32X::SH7604::main() -> void {\n  for(;;) {\n    scheduler.synchronize();')
s=s.replace('  if(m32x.shs.active()) m32x.shs.dmac.dreq[1] = 0;\n}', '  if(m32x.shs.active()) m32x.shs.dmac.dreq[1] = 0;\n  }\n}')
s=s.replace('  if(m32x.shm.active()) m32x.shm.dmac.dreq[1] = 0;\n  if(m32x.shs.active()) m32x.shs.dmac.dreq[1] = 0;', '  dmac.dreq[1] = 0;  //main is running on this CPU\'s own coroutine')
# step is invoked on its owning CPU coroutine, including after synchronization returns.
s=s.replace('    if (m32x.shm.active()) Thread::synchronize(m32x.shs);\n    if (m32x.shs.active()) Thread::synchronize(m32x.shm);', '    Thread::synchronize(this == &m32x.shm ? m32x.shs : m32x.shm);')
for method in ('step','instructionPrologue','internalStep'):
    s=s.replace(f'auto M32X::SH7604::{method}(',f'[[gnu::always_inline]] auto M32X::SH7604::{method}(')
put('sh7604.inc',s,'ares/md/m32x/sh7604.cpp')
s=includes(read('ares/md/m32x/m32x.cpp'),'ares/md/m32x')
s=irq_updates(s)
s=s.replace('#include "'+(a/'ares/md/m32x/sh7604.cpp').as_posix()+'"','#include "sh7604.inc"')
for name in ('bus-internal','io-internal','io-external','pwm','serialization'):
    original=f'ares/md/m32x/{name}.cpp'
    body=irq_updates(read(original))
    if name in ('bus-internal','io-internal'):
        # Only SH7604 bus callbacks enter this bus: preserve the requester across yields.
        body=re.sub(r'((?:read|write)Internal(?:IO)?\()(n1 upper)',r'\1SH7604& requester, \2',body)
        body=body.replace('readInternalIO(upper,', 'readInternalIO(requester, upper,').replace('writeInternalIO(upper,', 'writeInternalIO(requester, upper,')
        body=re.sub(r'if\(shm.active\(\)\) shm.internalStep\((\d+)\); if\(shs.active\(\)\) shs.internalStep\(\1\);',r'requester.internalStep(\1);',body)
        body=body.replace('shm.active()', '(&requester == &shm)').replace('shs.active()', '(&requester == &shs)')
    if name=='serialization':body=body.replace('  s(irq.vres.active);','  s(irq.vres.active);\n  refreshIrqs();')
    put(f'32x-{name}.inc',body,original)
    s=s.replace('#include "'+(a/original).as_posix()+'"',f'#include "32x-{name}.inc"')
put('32x-debugger.inc',read('ares/md/m32x/debugger.cpp').replace('auto M32X::SH7604::Debugger::instruction(', '[[gnu::always_inline]] auto M32X::SH7604::Debugger::instruction('),'ares/md/m32x/debugger.cpp')
s=s.replace('#include "'+(a/'ares/md/m32x/debugger.cpp').as_posix()+'"','#include "32x-debugger.inc"')
put('m32x.cpp','#include "aot.hpp"\n'+s,'ares/md/m32x/m32x.cpp')
# Native ROM dispatch asks the cartridge board which immutable ROM byte a CPU address shows,
# following its live bank/SRAM/EEPROM decoding; the default is an explicit unmapped stop.
board=read('ares/md/cartridge/board/board.hpp')
anchor='  virtual auto serialize(serializer&) -> void {}\n'
if board.count(anchor)!=1: raise SystemExit('unexpected cartridge board interface')
put('cartridge-board.hpp',board.replace(anchor,anchor+'  virtual auto codeOffset(n24 address) const -> u32 { return ~0u; }\n'),'ares/md/cartridge/board/board.hpp')
header=includes(read('ares/md/cartridge/cartridge.hpp'),'ares/md/cartridge')
if header.count('#include "'+(a/'ares/md/cartridge/board/board.hpp').as_posix()+'"')!=1: raise SystemExit('unexpected cartridge header')
put('md/cartridge/cartridge.hpp',header.replace('#include "'+(a/'ares/md/cartridge/board/board.hpp').as_posix()+'"','#include "cartridge-board.hpp"'),'ares/md/cartridge/cartridge.hpp')
standard=read('ares/md/cartridge/board/standard.cpp')
anchor='  auto readIO(n1 upper, n1 lower, n24 address, n16 data) -> n16 override {'
if standard.count(anchor)!=1 or standard.count('    if(bank > 0x3f) return data;\n\n    n25 offset = bank << 19 | (n19)address;')!=1: raise SystemExit('unexpected standard board decoding')
put('cartridge-standard.inc',standard.replace(anchor,'''  //mirrors read(): ROM is visible only where neither save memory nor open bus is decoded
  auto codeOffset(n24 address) const -> u32 override {
    if(address >= 0x400000) return address < rom.size()*2 ? (u32)address : ~0u;
    auto bank = romBank[address >> 19];
    if(address >= sramAddr && address < sramAddr+sramSize) {
      if((wram || uram || lram) && (ramEnable || bank > 0x3f)) return ~0u;
      if(m24c && (eepromEnable || bank > 0x3f)) return ~0u;
    }
    if(bank > 0x3f) return ~0u;
    u32 offset = bank << 19 | (n19)address;
    return offset < rom.size()*2 ? offset : ~0u;
  }

'''+anchor),'ares/md/cartridge/board/standard.cpp')
s=includes(read('ares/md/cartridge/board/board.cpp'),'ares/md/cartridge/board')
s=s.replace('#include "'+(a/'ares/md/cartridge/board/standard.cpp').as_posix()+'"','#include "cartridge-standard.inc"')
realtec=read('ares/md/cartridge/board/realtec.cpp')
anchor='  auto write(n1 upper, n1 lower, n24 address, n16 data) -> void override {'
decode='''    if(enable)
      address = (address & (0x20000<<size)-1) + bank * (0x20000<<size);
    else
      address = (address & 0x1fff) + 0x7e000;
    return address >> 1 < rom.size() ? rom[address >> 1] : data;'''
if realtec.count(anchor)!=1 or realtec.count(decode)!=1: raise SystemExit('unexpected Realtec board decoding')
put('cartridge-realtec.inc',realtec.replace(anchor,'''  //mirrors read(): the boot window repeats $7E000-$7FFFF until the bank registers enable
  auto codeOffset(n24 address) const -> u32 override {
    if(enable)
      address = (address & (0x20000<<size)-1) + bank * (0x20000<<size);
    else
      address = (address & 0x1fff) + 0x7e000;
    return address >> 1 < rom.size() ? (u32)address : ~0u;
  }

'''+anchor),'ares/md/cartridge/board/realtec.cpp')
if s.count('#include "'+(a/'ares/md/cartridge/board/realtec.cpp').as_posix()+'"')!=1: raise SystemExit('unexpected Realtec board include')
s=s.replace('#include "'+(a/'ares/md/cartridge/board/realtec.cpp').as_posix()+'"','#include "cartridge-realtec.inc"')
put('cartridge-board.inc',s,'ares/md/cartridge/board/board.cpp')
s=includes(read('ares/md/cartridge/cartridge.cpp'),'ares/md/cartridge')
if s.count('#include "'+(a/'ares/md/cartridge/board/board.cpp').as_posix()+'"')!=1: raise SystemExit('unexpected cartridge board include')
put('cartridge.cpp',s.replace('#include "'+(a/'ares/md/cartridge/board/board.cpp').as_posix()+'"','#include "cartridge-board.inc"'),'ares/md/cartridge/cartridge.cpp')
# No runtime shader/image loader is required for the original software VDP.
s=read('ares/ares/ares.cpp.in').replace('#include <ares/resource/resource.cpp>','')
s=s.replace('@ARES_NAME@','megadrive-native').replace('@ARES_VERSION@','research').replace('@ARES_LEGAL_COPYRIGHT_SHORT@','ares team, Near et al').replace('@ARES_WEBSITE@','github.com/fabegalo/megadrive-native')
put('ares.cpp',s,'ares/ares/ares.cpp.in')
# Adding/removing an overlay must invalidate dependencies that previously resolved upstream.
stamp=rev+':'+hashlib.sha256('\n'.join(sorted([*receipts,'ares/ares.hpp'])).encode()).hexdigest()
put('ares/ares.hpp','// Native adaptation paths: '+stamp+'\n'+ares_header,'ares/ares/ares.hpp')
(out/'adaptation.json').write_text(json.dumps(receipts,indent=2))
