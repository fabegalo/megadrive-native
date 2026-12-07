"""Emit address-bound native Z80 operations offline from stopped RAM variants."""
import pathlib,re,sys
root=pathlib.Path(__file__).resolve().parents[1]
out=pathlib.Path(sys.argv[1]); source=(root/'external/ares/ares/component/processor/z80/instruction.cpp').read_text()
groups={}
parts=re.split(r'auto Z80::instruction(\w*)\([^\n]*\) -> void \{',source)
for name,body in zip(parts[1::2],parts[2::2]):
    groups[name]={int(op,16):(ins,args or '') for op,ins,args in re.findall(r'^  op\((0x[0-9a-f]+), (\w+)(?:, (.*?))?\)\s*$',body,re.M)}
functions={};tables=[]
for image in sorted((pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else out).glob('z80-*.bin')):
    b=image.read_bytes()
    if len(b)!=8192:raise ValueError('Z80 RAM variant must have 8192 bytes')
    table=[]
    for pc in range(8192):
        off=0;prefix='hl';checks=[];fetches=[]
        while off<16 and pc+off<len(b):
            op=b[pc+off];checks.append((off,op));fetches.append('a.ir.byte.lo.bit(0,6)++;(void)a.opcode();');off+=1
            if op in (0xdd,0xfd):prefix='ix' if op==0xdd else 'iy';continue
            break
        else:table.append('nullptr');continue
        group='';extra=''
        if op in (0xcb,0xed):
            if op==0xcb and prefix!='hl':
                group='CBd'
                if pc+off+1>=len(b):table.append('nullptr');continue
                off+=1;sub=b[pc+off];checks.append((off,sub))
                extra='a.wz.word=HL+(i8)a.operand();n16 addr=a.wz.word;if(a.operand()!='+str(sub)+')mdn::missing("z80",pc);a.wait(2);'
            else:
                group='CB' if op==0xcb else 'ED'
                if pc+off>=len(b):table.append('nullptr');continue
                sub=b[pc+off];checks.append((off,sub));fetches.append('a.ir.byte.lo.bit(0,6)++;(void)a.opcode();')
            op=sub
        ins,args=groups.get(group,{}).get(op,('NOP','') if group=='ED' else ('',''))
        if not ins:table.append('nullptr');continue
        key=(tuple(checks),prefix,ins,args,extra)
        if key not in functions:functions[key]=len(functions)
        table.append('z'+str(functions[key]))
    tables.append(table)
cpp=['// Local translations of user RAM. Do not distribute.','#include <md/md.hpp>','#include "aot.hpp"','#include "z80-native.inc"','using namespace ares;using namespace ares::MegaDrive;using Prefix=ares::Z80::Prefix;']
for (checks,prefix,ins,args,extra),ident in functions.items():
    cpp.append('static bool z'+str(ident)+'(){auto& a=apu;unsigned pc=a.PC;')
    cpp.append('if('+ '||'.join('pc+'+str(off)+'>=8192||a.ram[pc+'+str(off)+']!='+str(v) for off,v in checks)+')return false;')
    cpp.append('auto &af=a.af;auto &bc=a.bc;auto &de=a.de;auto &hl=a.hl;auto &ix=a.ix;auto &iy=a.iy;auto &ir=a.ir;auto &wz=a.wz;auto &af_=a.af_;auto &bc_=a.bc_;auto &de_=a.de_;auto &hl_=a.hl_;auto &prefix=a.prefix;auto &SP=a.SP;n8 _;')
    cpp.append('a.EI=0;a.P=0;prefix=Z80::Prefix::'+prefix+';')
    # Account for M1 fetches exactly as upstream, but never decode a runtime opcode.
    count=len(checks)-(1 if extra else 0)
    cpp.append(''.join('a.ir.byte.lo.bit(0,6)++;if(a.opcode()!='+str(v)+')mdn::missing("z80",pc);' for off,v in checks[:count]))
    cpp.append(extra+'a.instruction'+ins+'('+args+');prefix=Z80::Prefix::hl;++mdn::z80_retired;return true;}')
for i,table in enumerate(tables):cpp.append('static bool(*const t'+str(i)+'[])()={'+','.join(table)+'};')
cpp.append('void mdn::step_z80(){if(apu.HALT){apu.wait(1);return;}unsigned pc=apu.PC;if(pc<8192){')
for i in range(len(tables)):cpp.append('if(t'+str(i)+'[pc]&&t'+str(i)+'[pc]())return;')
cpp.append('}mdn::missing("z80",pc);}')
(out/'z80.cpp').write_text('\n'.join(cpp))
print('Z80:',len(tables),'prepared RAM images,',len(functions),'native instruction shapes')
