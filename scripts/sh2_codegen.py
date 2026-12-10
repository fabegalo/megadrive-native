"""Offline SH-2 lowering: constant instruction semantics bound to prepared images."""
import json,pathlib,re,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]

def decode_table():
    text=(ROOT/'external/ares/ares/component/processor/sh2/decoder.hpp').read_text()
    groups=re.findall(r'switch\((.*?)\) \{(.*?)\n  \}',text,re.S)
    assert len(groups)==5
    rules=[]
    for index,(_,body) in enumerate(groups):
        rows=[]
        for line in body.splitlines():
            match=re.search(r'\b(?:op|br)\((range16\(0x[\da-f]+, 0x[\da-f]+\)|0x[\da-f]+|0), (\w+)(.*?)\);',line)
            if not match:continue
            ids=[int(v,0) for v in re.findall(r'0x[\da-f]+|\b0\b',match[1])]
            rows.append((range(ids[0],ids[-1]+1),match[2],match[3].strip(', ').split(', ') if match[3] else []))
        assert rows
        rules.append(rows)
    result=[]
    for opcode in range(65536):
        selectors=[(opcode>>8&0xf0)|(opcode&15),opcode>>8,(opcode>>4&0xf00)|(opcode&255),opcode,0]
        for index,rows in enumerate(rules):
            for ids,name,args in rows:
                if selectors[index] not in ids:continue
                values={'n':opcode>>8&15,'m':opcode>>(8 if index==2 else 4)&15,'i':opcode&255,'d4':opcode&15,'d8':opcode&255,'d12':opcode&4095}
                result.append((name,tuple(values[a] for a in args)))
                break
            else:continue
            break
    assert len(result)==65536
    return result

def find_polls(data,table):
    words=[int.from_bytes(data[i:i+2],'big') for i in range(0,len(data),2)]
    result=[]
    for end,word in enumerate(words):
        branch,args=table[word]
        if branch not in ('BT','BF') or args[0] not in (251,252):continue
        length=255-args[0];start=end-length+1
        if start<0:continue
        seq=words[start:end+1];load,fields=table[seq[0]]
        if load in ('MOVBL','MOVWL','MOVLL') and fields[1]!=fields[0]:
            source=fields[0];dest=fields[1];displacement=0;size={'MOVBL':1,'MOVWL':2,'MOVLL':4}[load]
        elif load in ('MOVBLG','MOVWLG','MOVLLG'):
            source=16;dest=0;size={'MOVBLG':1,'MOVWLG':2,'MOVLLG':4}[load];displacement=fields[0]*size
        else:continue
        if length==4 and table[seq[1]]!=('SWAPB',(dest,dest)):continue
        test,operands=table[seq[-2]]
        if not((test in ('TSTI','CMPIM') and dest==0) or (test=='CMPEQ' and dest in operands)):continue
        result.append((end*2,seq,source,size,displacement))
    return result

def find_blocks(data,table):
    words=[int.from_bytes(data[i:i+2],'big') for i in range(0,len(data),2)]
    result=[]
    for end,word in enumerate(words):
        name,args=table[word]
        # shortcut: specialize short conditional loops; expand only after profiling longer blocks.
        if name not in ('BT','BF') or not 248<=args[0]<=254:continue
        length=255-args[0];start=end-length+1
        if start>=0:result.append((start*2,words[start:end+1]))
    return result

def boot_copy(rom):
    """SDRAM pages the original boot sequence fills from the cartridge's 32X header ($3C0
    'MARS', ROM source $3D4, SDRAM destination $3D8, length $3DC), prepared without a prior run.
    Like captured pages these only bind addresses to expected opcodes: other contents still stop."""
    if rom[0x3c0:0x3c4]!=b'MARS' or len(rom)<0x3e0:return []
    source,dest,size=(int.from_bytes(rom[a:a+4],'big') for a in (0x3d4,0x3d8,0x3dc))
    if not size or (source|dest|size)&1 or source+size>len(rom) or dest+size>0x40000:return []
    sdram=bytearray(0x40000);sdram[dest:dest+size]=rom[source:source+size]
    return [('sdram',base,bytes(sdram[base:base+65536])) for base in range(dest&~0xffff,dest+size,65536)]

def generate(directory,discovery,firmware=None,rom=None):
    table=decode_table()
    images=[]
    hashes=['','','']
    if firmware:
        for role,name in enumerate(('vector','master','slave')):
            entry=firmware[name];hashes[role]=entry['sha256']
            if role:images.append((name,0,pathlib.Path(entry['path']).read_bytes()))
        images.append(('rom',0,pathlib.Path(rom).read_bytes()))
        images+=boot_copy(images[-1][2])
        for p in sorted(discovery.glob('sdram-*.bin')):
            image=('sdram',int(p.name.split('-')[1],16),p.read_bytes())
            if image not in images:images.append(image)
        for p in sorted(discovery.glob('shcache-*.bin')):
            images.append(('shcache',0,p.read_bytes()))
    # Only operations occurring in the prepared images are emitted. No live-opcode decoder.
    operations={int.from_bytes(b[i:i+2],'big') for _,_,b in images for i in range(0,len(b),2)}
    with (directory/'sh2-ops.cpp').open('w') as out:
        out.write('#include <md/md.hpp>\n#include "sh2-native.inc"\nusing namespace ares;\n')
        for op,(name,args) in enumerate(table):
            out.write(f'void mdnsh2_{op}(SH2& c){{c.{name}('+','.join(map(str,args))+');}\n')
        out.write('namespace mdn{void run_prepared_sh2(SH2&,bool,unsigned,unsigned);}\n'
                  'void mdn::step_sh2(SH2& c,bool master){\n'
                  'mdn::sh2_tick(c,1);c.exceptionHandler();\n'
                  'if constexpr(SH2::Accuracy::AddressErrors){if((c.regs.PC&1)||(c.regs.PC>>29==SH2::Area::IO)){c.addressErrorCPU();return;}}\n'
                  'c.regs.ID=0;unsigned pc=c.regs.PC-4;if(pc&1)mdn::missing(master?"sh2-master":"sh2-slave",pc);unsigned op;\n'
                  '#ifdef MDN_SH2_DEVICE_BLOCKS\nop=mdn::fetch_sh2_word(c,pc);\n#else\nop=c.readWord(pc);\n#endif\n'
                  'mdn::sh2_trace(c,op);run_prepared_sh2(c,master,pc,op);c.instructionEpilogue();}\n')
    with (directory/'sh2.cpp').open('w') as out:
        out.write('// Local translations: do not distribute.\n#include <md/md.hpp>\n#include "aot.hpp"\nusing namespace ares;\nusing namespace ares::MegaDrive;\n')
        out.write('const char* mdn::firmware_sha256(unsigned role){static const char* h[]={'+','.join(json.dumps(h) for h in hashes)+'};return role<3?h[role]:"";}\n')
        for op in sorted(operations):
            out.write(f'void mdnsh2_{op}(SH2&);\n')
        out.write('struct SH2Entry{unsigned opcode;void(*run)(SH2&);};\n')
        # Arrays of pointers avoid repeating the opcode and keep large ROM maps compact.
        for op in sorted(operations):out.write(f'static const SH2Entry e{op}={{{op},mdnsh2_{op}}};\n')
        for index,(_,_,b) in enumerate(images):
            out.write(f'static const SH2Entry* const image{index}[]={{\n')
            for offset in range(0,len(b),32):
                out.write(','.join('&e'+str(int.from_bytes(b[i:i+2],'big')) for i in range(offset,min(offset+32,len(b)),2))+',\n')
            out.write('};\n')
        blocks={}
        for kind,base,b in images:
            # ROM keeps per-instruction AOT until executable regions can be identified offline.
            if kind in ('shcache','rom'):continue
            for address,seq in find_blocks(b,table):
                start=address+(0x06000000+base if kind=='sdram' else 0x02000000 if kind=='rom' else 0)
                blocks.setdefault(start,[]).append((kind,seq))
        out.write('#ifdef MDN_SH2_DEVICE_BLOCKS\n')
        polls={}
        for kind,base,b in images:
            if kind in ('shcache','rom'):continue
            for address,seq,source,size,displacement in find_polls(b,table):
                start=address-2*(len(seq)-1)+(0x06000000+base if kind=='sdram' else 0)
                polls[(kind,start,tuple(seq))]=(source,size,displacement)
        serial=0
        for start,choices in sorted(blocks.items()):
            for choice,(kind,seq) in enumerate(choices):
                label=f'mdnblock{serial}';serial+=1
                poll=polls.get((kind,start,tuple(seq)))
                if poll:
                    source,size,displacement=poll
                    dest=0 if source==16 else table[seq[0]][1][1]
                    out.write(f'[[gnu::noinline]] static bool {label}_cached(mdn::DeviceSH2& c,bool master,unsigned pc){{mdn::CachedPoll poll;\n')
                    out.write(f'if(!mdn::prepare_cached_poll<{start},{source},{size},{displacement},{",".join(map(str,seq))}>(c,pc,poll))return false;do{{\n')
                    out.write(f'if(!mdn::cached_poll_instruction<{start},mdnsh2_{seq[0]},{dest},{size}>(c,master,poll,0))return true;\n')
                    out.write(f'if(mdn::fuse_cached_steps<{len(seq)-1}>(c,master,poll)){{\n')
                    for opcode in seq[1:-1]:out.write(f'mdnsh2_{opcode}(c);\n')
                    taken=str(table[seq[-1]][0]=='BT').lower()
                    out.write(f'if(bool(c.regs.SR.T)=={taken}){{c.regs.PPC=pc+4;c.regs.PC=pc+4;}}else c.regs.PC=pc+{2*len(seq)+4};\n')
                    # No event can observe intermediate PC/LRU updates; same-way hits are idempotent.
                    for i in range(1,len(seq)):
                        entry=(start+2*i)>>4&63
                        if i==len(seq)-1 or entry!=((start+2*(i+1))>>4&63):
                            out.write(f'c.cache.lrus[{entry}]=c.cache.lruUpdate[poll.ways[{i}]][c.cache.lrus[{entry}]];\n')
                    out.write('}else{\n')
                    for i,opcode in enumerate(seq[1:],1):
                        out.write(f'if(!mdn::cached_poll_instruction<{start+2*i},mdnsh2_{opcode}>(c,master,poll,{i}))return true;\n')
                    out.write('}\n')
                    out.write('++mdn::poll_iterations;while(c.regs.PC==pc+4){\n')
                    out.write(f'unsigned advance=mdn::advance_poll<{start},{dest},{size},{str(len(seq)==4).lower()},{len(seq)}>(c,master,pc,poll);if(!advance)break;\n')
                    out.write(f'if(advance==2){{if(!mdn::cached_poll_instruction<{start+2*(len(seq)-1)},mdnsh2_{seq[-1]}>(c,master,poll,{len(seq)-1}))return true;++mdn::poll_iterations;}}\n')
                    out.write('}}while(c.regs.PC==pc+4);return true;}\n')
                out.write(f'static void {label}(mdn::DeviceSH2& c,bool master,unsigned pc){{do{{\n')
                if poll:out.write(f'if({label}_cached(c,master,pc))return;\n')
                for i,opcode in enumerate(seq):
                    out.write(f'if(!mdn::poll_instruction<{start+2*i},{opcode},mdnsh2_{opcode}>(c,master,pc+{2*i}))return;\n')
                out.write('++mdn::poll_iterations;')
                out.write('}while(c.regs.PC==pc+4);}\n')
                choices[choice]=(kind,label)
        out.write('using SH2Block=void(*)(mdn::DeviceSH2&,bool,unsigned);\n')
        block_maps={}
        for cpu in ('master','slave'):
            for start,choices in sorted(blocks.items()):
                selected=next((label for kind,label in choices if kind==cpu or kind in ('sdram','rom')),None)
                slot=start if start<0x4000 else 0x4000+start-0x02000000 if start<0x06000000 else 0x404000+start-0x06000000
                if selected:block_maps.setdefault((cpu,slot>>8),{})[slot&255]=selected
        for index,((cpu,page),entries) in enumerate(sorted(block_maps.items())):
            size=256
            out.write(f'static const SH2Block blockMap{index}[]={{\n')
            for address in range(0,size,2):out.write(entries.get(address,'nullptr')+',\n')
            out.write('};\n')
        for cpu in ('master','slave'):
            pages={page:index for index,((role,page),_) in enumerate(sorted(block_maps.items())) if role==cpu}
            out.write(f'static const SH2Block* const blockPages_{cpu}[]={{\n')
            for page in range(max(pages,default=0)+1):out.write((f'blockMap{pages[page]}' if page in pages else 'nullptr')+',\n')
            out.write('};\n')
        out.write('bool mdn::run_sh2_block(SH2& raw,bool master){if(!poll_enabled)return false;'
                  'auto& c=static_cast<DeviceSH2&>(raw);unsigned pc=c.regs.PC-4;'
                  'if(pc>>29>1 || (pc&1))return false;unsigned physical=pc&0x1fffffff,slot;'
                  'if(physical>=0x06000000 && physical<0x06040000)slot=0x404000+physical-0x06000000;'
                  'else if(physical>=0x02000000 && physical<0x02400000)slot=0x4000+physical-0x02000000;'
                  'else if(physical<0x4000)slot=physical;else return false;'
                  'const SH2Block* leaf=nullptr;unsigned page=slot>>8;'
                  'if(master){if(page<std::size(blockPages_master))leaf=blockPages_master[page];}'
                  'else if(page<std::size(blockPages_slave))leaf=blockPages_slave[page];'
                  'if(!leaf)return false;SH2Block block=leaf[(slot&255)/2];'
                  'if(!block || c.regs.PPM!=SH2::Branch::Step || c.exceptions || sh2_irq_eligible(c.pendingExternal,c.regs.SR.I))return false;'
                  'block(c,master,pc);return true;}\n#endif\n')
        out.write('namespace mdn{void run_prepared_sh2(SH2&,bool,unsigned,unsigned);}\n'
                  'void mdn::run_prepared_sh2(SH2& c,bool master,unsigned pc,unsigned op){\n'
                  'const SH2Entry* e=nullptr;unsigned physical=pc&0x1fffffff;\n')
        for index,(kind,base,b) in enumerate(images):
            if kind in ('master','slave'):
                cond=f'{"master" if kind=="master" else "!master"} && pc>>29<=1 && physical<0x4000'
                offset=f'(physical&{len(b)-1})'
            elif kind=='rom':
                cond=f'pc>>29<=1 && physical>=0x02000000 && physical<0x02000000+{len(b)}'
                offset=f'(physical&{len(b)-1})'
            elif kind=='sdram':
                cond=f'pc>>29<=1 && physical>=0x06000000+{base} && physical<0x06010000+{base}'
                offset=f'(physical&65535)'
            else:
                cond='pc>>29==SH2::Area::Data'
                offset='(pc&4095)'
            out.write(f'if(!e && ({cond})){{auto candidate=image{index}[{offset}/2];if(candidate->opcode==op)e=candidate;}}\n')
        out.write('if(!e)mdn::missing(master?"sh2-master":"sh2-slave",pc);\n'
                  '++(master?mdn::shm_retired:mdn::shs_retired);e->run(c);}\n')
    print(f'SH-2: {len(images)} prepared images, {len(operations)} native instruction shapes')

def test_fixture(directory):
    """Open test instructions, unrelated to any commercial ROM or firmware."""
    import hashlib
    directory.mkdir(parents=True,exist_ok=True)
    boot=bytearray(2048)
    boot[:4]=(0x20).to_bytes(4,'big');boot[4:8]=(0x0600fff0).to_bytes(4,'big')
    boot[256:260]=(0x40).to_bytes(4,'big')
    for address,op in [(0x20,0xe001),(0x22,0xa001),(0x24,0x7002),(0x26,0xe063),(0x28,0x7004),(0x2a,0x0009),(0x40,0xe207),(0x42,0x002b),(0x44,0x7201)]:
        boot[address:address+2]=op.to_bytes(2,'big')
    (directory/'test-boot.bin').write_bytes(boot)
    (directory/'test-rom.bin').write_bytes(bytes(1024))
    ram=bytearray(65536);ram[:2]=bytes.fromhex('e10a')
    (directory/('sdram-000000-'+hashlib.sha256(ram).hexdigest()+'.bin')).write_bytes(ram)
    cache=bytearray(4096);cache[:2]=bytes.fromhex('e305')
    (directory/('shcache-'+hashlib.sha256(cache).hexdigest()+'.bin')).write_bytes(cache)
    firmware={name:{'path':str(directory/'test-boot.bin'),'sha256':'test-only'} for name in ('vector','master','slave')}
    generate(directory,directory,firmware,directory/'test-rom.bin')
    with (directory/'sh2-ops.cpp').open('a') as out:
        out.write('unsigned fixture_fetch(SH2& c,unsigned pc){return c.readWord(pc);}\n'
                  'void fixture_address(SH2& c,unsigned a,unsigned v){c.cache.writeAddress(a,v);}\n'
                  'void fixture_data(SH2& c,unsigned a,unsigned v){c.cache.writeData<SH2::Word>(a,v);}\n'
                  'void fixture_purge(SH2& c,unsigned a){c.cache.purge(a);}\n')

if __name__=='__main__':
    if sys.argv[1]=='--test-fixture':test_fixture(pathlib.Path(sys.argv[2]))
    else:
        directory,discovery=map(pathlib.Path,sys.argv[1:3])
        firmware=json.loads(pathlib.Path(sys.argv[3]).read_text()) if len(sys.argv)>3 else None
        generate(directory,discovery,firmware,sys.argv[4] if firmware else None)
