"""Create audited build-local overlays; never modify pinned upstream sources."""
import hashlib, json, pathlib, re, subprocess, sys
root=pathlib.Path(__file__).resolve().parents[1]
a=root/'external/ares'; out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
lock=json.loads((root/'deps.lock.json').read_text())
rev=subprocess.check_output(['git','-C',str(a),'rev-parse','HEAD'],text=True).strip()
if rev!=lock['ares']['revision']: raise SystemExit('ares revision mismatch')
subprocess.run(['git','-C',str(a),'diff','--exit-code','HEAD','--','ares','nall','libco','thirdparty','LICENSE'],check=True,stdout=subprocess.DEVNULL)
receipts={}
def read(p): return (a/p).read_text(encoding='utf-8')
def put(name,s,origin):
    (out/name).parent.mkdir(parents=True,exist_ok=True)
    if not (out/name).exists() or (out/name).read_text(encoding='utf-8')!=s: (out/name).write_text(s,encoding='utf-8')
    receipts[name]={'input':origin,'input_sha256':hashlib.sha256((a/origin).read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(s.encode()).hexdigest()}
def includes(s,folder):
    return re.sub(r'#include "([^\"]+)"',lambda m:'#include "'+(a/folder/m[1]).as_posix()+'"',s)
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
# Keep presentation synchronous so the session owns frame delivery and shutdown.
put('ares/ares.hpp',read('ares/ares/ares.hpp').replace('static constexpr bool Threaded = true','static constexpr bool Threaded = false'),'ares/ares/ares.hpp')
# Disable the upstream SH-2 JIT before a SH-2 AOT backend exists.
s=read('ares/component/processor/sh2/sh2.hpp')
s=includes(s,'ares/component/processor/sh2').replace((a/'ares/component/processor/sh2/accuracy.hpp').as_posix(),(out/'sh2-accuracy.hpp').as_posix())
put('component/processor/sh2/sh2.hpp',s,'ares/component/processor/sh2/sh2.hpp')
put('sh2-accuracy.hpp',read('ares/component/processor/sh2/accuracy.hpp').replace('static constexpr bool Interpreter = 0 | Reference | !recompiler::generic::supported','static constexpr bool Interpreter = true'),'ares/component/processor/sh2/accuracy.hpp')
s=includes(read('ares/component/processor/sh2/sh2.cpp'),'ares/component/processor/sh2')
s=s.replace((a/'ares/component/processor/sh2/sh2.hpp').as_posix(),(out/'component/processor/sh2/sh2.hpp').as_posix())
put('sh2.cpp',s,'ares/component/processor/sh2/sh2.cpp')
# No runtime shader/image loader is required for the original software VDP.
s=read('ares/ares/ares.cpp.in').replace('#include <ares/resource/resource.cpp>','')
s=s.replace('@ARES_NAME@','megadrive-native').replace('@ARES_VERSION@','research').replace('@ARES_LEGAL_COPYRIGHT_SHORT@','ares team, Near et al').replace('@ARES_WEBSITE@','github.com/fabegalo/megadrive-native')
put('ares.cpp',s,'ares/ares/ares.cpp.in')
(out/'adaptation.json').write_text(json.dumps(receipts,indent=2))
