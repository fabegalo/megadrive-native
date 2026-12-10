"""Cartridge save memory and banked-ROM AOT, end to end, with synthetic original 68000 programs.

Builds two tiny cartridges (no commercial code): one declares SRAM in its SEGA header and
executes through a remapped ROM bank; the other drives an X24C01 serial EEPROM. Each is
prepared offline, run headless twice, and must read back and update what it stored.
"""
import argparse,hashlib,importlib.util,json,pathlib,shutil,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pipeline',ROOT/'scripts/megadrive.py');pipeline=importlib.util.module_from_spec(spec);spec.loader.exec_module(pipeline)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class Asm:
    """Just the MC68000 encodings these fixtures use; branches take 16-bit displacements."""
    def __init__(self,origin):self.origin=origin;self.words=[];self.labels={};self.fixups=[]
    def mark(self,name):self.labels[name]=self.origin+2*len(self.words)
    def emit(self,*words):self.words+=[w&0xffff for w in words]
    def long(self,v):self.emit(v>>16,v)
    def move_b_imm_abs(self,value,address):self.emit(0x13fc,value&0xff);self.long(address)
    def move_b_abs_d(self,address,n):self.emit(0x1039|n<<9);self.long(address)
    def move_b_d_abs(self,n,address):self.emit(0x13c0|n);self.long(address)
    def move_b_dd(self,src,dst):self.emit(0x1000|dst<<9|src)
    def addq_b(self,value,n):self.emit(0x5000|(value&7)<<9|n)
    def add_b_dd(self,src,dst):self.emit(0xd000|dst<<9|src)
    def ori_b(self,value,n):self.emit(n,value&0xff)
    def moveq(self,value,n):self.emit(0x7000|n<<9|(value&0xff))
    def btst(self,bit,n):self.emit(0x0800|n,bit)
    def jmp(self,address):self.emit(0x4ef9);self.long(address)
    def rts(self):self.emit(0x4e75)
    def branch(self,condition,label):self.emit(0x6000|condition<<8);self.fixups.append((len(self.words),label));self.emit(0)
    def bra(self,label):self.branch(0,label)
    def bsr(self,label):self.branch(1,label)
    def beq(self,label):self.branch(7,label)
    def dbra(self,n,label):self.emit(0x51c8|n);self.fixups.append((len(self.words),label));self.emit(0)
    def assemble(self):
        for index,label in self.fixups:
            displacement=self.labels[label]-(self.origin+2*index)
            assert -32768<=displacement<32768;self.words[index]=displacement&0xffff
        return b''.join(w.to_bytes(2,'big') for w in self.words)

def cartridge(size,code,sram=None,title='MDN SAVE FIXTURE'):
    rom=bytearray(b'\x4e\x71'*(size//2))  # NOP filler differs from the code, so a wrong bank fails its guard
    rom[0:4]=(0x00fffe00).to_bytes(4,'big');rom[4:8]=(0x200).to_bytes(4,'big')
    for v in range(8,0x100,4):rom[v:v+4]=(0x200).to_bytes(4,'big')
    header=b'SEGA MEGA DRIVE '+b'(C)MDN 2026.DEC '+title.ljust(48).encode()+title.ljust(48).encode()+b'GM 00000000-00'
    rom[0x100:0x100+len(header)]=header;rom[0x190:0x1a0]=b'J'.ljust(16)
    rom[0x1a0:0x1a8]=(0).to_bytes(4,'big')+(size-1).to_bytes(4,'big');rom[0x1a8:0x1b0]=bytes.fromhex('00ff000000ffffff')
    if sram:rom[0x1b0:0x1bc]=b'RA\xf8\x20'+sram[0].to_bytes(4,'big')+sram[1].to_bytes(4,'big')
    rom[0x1f0:0x200]=b'U'.ljust(16)
    for address,data in code:rom[address:address+len(data)]=data
    rom[0x18e:0x190]=(sum(int.from_bytes(rom[i:i+2],'big') for i in range(512,size,2))&0xffff).to_bytes(2,'big')
    return bytes(rom)

def sram_program():
    """Counter at $200001 (read-modify-write), marker written from a remapped bank, protected write."""
    a=Asm(0x200)
    a.move_b_imm_abs(1,0xa130f1)          # SRAM enabled and writable
    a.move_b_abs_d(0x200001,0);a.addq_b(1,0);a.move_b_d_abs(0,0x200001)
    a.move_b_imm_abs(0,0xa130f3)          # window $080000-$0fffff -> ROM bank 0
    a.jmp(0x80000+0x300)
    b=Asm(0x300)
    b.move_b_imm_abs(0x5a,0x200003)
    b.move_b_imm_abs(3,0xa130f1)          # write protect
    b.move_b_imm_abs(0xee,0x200005)       # must not reach the SRAM
    b.move_b_imm_abs(1,0xa130f1)
    b.mark('halt');b.bra('halt')
    return [(0x200,a.assemble()),(0x300,b.assemble())]

def eeprom_program(chip='X24C01'):
    """EEPROM on $200001 (SDA=D7, SCL=D6): read byte 0, increment, write it back. X24C01 takes
    a 7-bit address with R/W in its first byte; 24C02 parts take device select + word address."""
    EE=0x200001;a=Asm(0x200)
    def lines(*values):
        for v in values:a.move_b_imm_abs(v,EE)
    def address(device):
        a.bsr('start')
        if chip!='X24C01':a.moveq(0xa0,1);a.bsr('send')
        a.moveq(device,1);a.bsr('send')
    if chip=='X24C01':address(1)
    else:address(0);a.bsr('start');a.moveq(0xa1,1);a.bsr('send')  # repeated start, then read
    a.bsr('recv');a.bsr('stop')
    a.addq_b(1,2)
    address(0);a.move_b_dd(2,1);a.bsr('send');a.bsr('stop')
    a.mark('halt');a.bra('halt')
    a.mark('start');lines(0xc0,0x40,0x00);a.rts()
    a.mark('stop');lines(0x00,0x40,0xc0);a.rts()
    a.mark('send');a.moveq(7,3)
    a.mark('send_bit');a.btst(7,1);a.beq('send0');lines(0x80,0xc0,0x80);a.bra('send_next')
    a.mark('send0');lines(0x00,0x40,0x00)
    a.mark('send_next');a.add_b_dd(1,1);a.dbra(3,'send_bit')
    lines(0x80,0xc0,0x80);a.rts()                      # acknowledge clock, SDA released
    a.mark('recv');a.moveq(0,2);a.moveq(7,3)
    a.mark('recv_bit');lines(0x80,0xc0);a.move_b_abs_d(EE,0);a.add_b_dd(2,2);a.btst(7,0);a.beq('recv_next');a.ori_b(1,2)
    a.mark('recv_next');lines(0x80);a.dbra(3,'recv_bit')
    lines(0x80,0xc0,0x80);a.rts()                      # no acknowledge ends the read
    return [(0x200,a.assemble())]

def realtec_program():
    """Realtec: the boot window repeats ROM $7E000-$7FFFF until the bank registers select a
    512 KiB linear window; the routine at $1000 then runs from its real ROM offset."""
    boot=Asm(0x7e100)
    boot.emit(0x33fc,0x0400);boot.long(0x402000)          # size: 512 KiB banks
    boot.emit(0x33fc,0x0000);boot.long(0x404000)          # bank 0
    boot.emit(0x33fc,0x0100);boot.long(0x400000)          # enable the mapping
    boot.jmp(0x1000)
    vectors=(0x00fffe00).to_bytes(4,'big')+(0x7e100).to_bytes(4,'big')
    # The boot-window alias of $1000 jumps away, so running there would leave the routine.
    return [(0,vectors),(0x7e000,vectors),(0x7e100,boot.assemble()),(0x1000,bytes.fromhex('527900ff8000' '60f8')),(0x7f000,bytes.fromhex('4ef900003000'))]

def run(machine,rom,prepared,state,frames=120):
    r=subprocess.run([str(machine),str(rom),str(prepared),'--headless','--frames',str(frames),'--state-dir',str(state)],capture_output=True,text=True,timeout=120)
    return r,(json.loads((prepared/'session-result.json').read_text()) if r.returncode==0 else None)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=pathlib.Path,default=ROOT/'build');a=p.parse_args()
    scratch=ROOT/'.local/validation';scratch.mkdir(parents=True,exist_ok=True);report={}
    with tempfile.TemporaryDirectory(prefix='cartridge-save-',dir=scratch) as tmp:
        tmp=pathlib.Path(tmp)
        # 1. SRAM declared by the header, banked execution, write protection, persistence.
        rom=tmp/'sram.md';rom.write_bytes(cartridge(1024*1024,sram_program(),sram=(0x200001,0x203fff)))
        board=pipeline.inspect(rom)['board']
        assert board['save']=={'type':'sram','mode':'lower','address':0x200000,'size':8192,'enable':False},board
        prepared,receipt,machine=pipeline.preparation(rom,a.build)
        state=tmp/'sram-state';save=state/'save.ram'
        r,first=run(machine,rom,prepared,state);assert first and not first['blocked'] and first['save_kind']=='sram',r.stderr
        assert 0x80000<=first['m68k_pc']<0x100000,first  # still running from the remapped window
        data=save.read_bytes();assert len(data)==8192 and data[:3]==bytes([0x00,0x5a,0xff]),data[:4].hex()
        r,second=run(machine,rom,prepared,state);assert second,r.stderr
        assert second['backup_loaded_sha256']==first['backup_sha256'] and save.read_bytes()[0]==0x01,save.read_bytes()[:4].hex()
        meta=(state/'save.ram.meta').read_text().split()
        assert meta[:2]==['mdn-save','1'] and meta[meta.index('owner')+1]==receipt['content']['sha256'] and meta[meta.index('sha256')+1]==digest(save)
        # Interrupted save: record already names the next contents, data is still the previous one.
        good=save.read_bytes();record=(state/'save.ram.meta').read_text()
        (state/'save.ram.meta').write_text(record.replace(digest(save),'f'*64).replace('previous '+meta[meta.index('previous')+1],'previous '+digest(save)))
        r,third=run(machine,rom,prepared,state);assert third and third['backup_loaded_sha256']==pipeline.sha(good),r.stderr
        for name,mutate,message in [('corrupt',lambda b:bytes([b[0]^1])+b[1:],'integrity'),('short',lambda b:b[:-1],'exactly 8192 bytes')]:
            bad=tmp/(name+'-state');shutil.copytree(state,bad);(bad/'save.ram').write_bytes(mutate(save.read_bytes()));before=digest(bad/'save.ram')
            r,_=run(machine,rom,prepared,bad,1);assert r.returncode==1 and message in r.stderr and digest(bad/'save.ram')==before,(name,r.stderr)
        other=tmp/'other-state';shutil.copytree(state,other);(other/'save.ram.meta').write_text((other/'save.ram.meta').read_text().replace(receipt['content']['sha256'],'0'*64))
        r,_=run(machine,rom,prepared,other,1);assert r.returncode==1 and 'belongs to other content' in r.stderr,r.stderr
        report['sram']={'counter_per_session':[data[0],1,save.read_bytes()[0]],'marker':data[1],'protected_byte':data[2],'m68k_pc':first['m68k_pc'],'m68k_native':second['m68k_native']}
        shutil.rmtree(prepared)
        # 2. Serial EEPROM: wiring is a provider-catalogue fact, so this synthetic ROM supplies it.
        rom=tmp/'eeprom.md';rom.write_bytes(cartridge(128*1024,eeprom_program(),title='MDN EEPROM FIXTURE'))
        fixture={'board':'sega-standard','save':{'type':'eeprom','chip':'X24C01','address':0x200000,'size':128,'rsda':7,'wsda':7,'wscl':6},'source':'test fixture'}
        prepared,receipt,machine=pipeline.preparation(rom,a.build,board=fixture)
        state=tmp/'eeprom-state';save=state/'save.eeprom'
        r,first=run(machine,rom,prepared,state);assert first and not first['blocked'] and first['save_kind']=='eeprom',r.stderr
        assert len(save.read_bytes())==128 and save.read_bytes()[0]==0x00 and set(save.read_bytes()[1:])=={0xff},save.read_bytes()[:4].hex()
        r,second=run(machine,rom,prepared,state);assert second and save.read_bytes()[0]==0x01,r.stderr
        report['eeprom']={'counter_per_session':[0,save.read_bytes()[0]],'m68k_native':second['m68k_native']}
        shutil.rmtree(prepared)
        # 3. X24C02 (catalogued for NBA Jam) runs on the provider's 24C02 protocol model.
        rom=tmp/'x24c02.md';rom.write_bytes(cartridge(128*1024,eeprom_program('X24C02'),title='MDN X24C02 FIXTURE'))
        fixture={'board':'sega-standard','save':{'type':'eeprom','chip':'X24C02','address':0x200000,'size':256,'rsda':7,'wsda':7,'wscl':6},'source':'test fixture'}
        prepared,receipt,machine=pipeline.preparation(rom,a.build,board=fixture)
        state=tmp/'x24c02-state';save=state/'save.eeprom'
        r,first=run(machine,rom,prepared,state);assert first and not first['blocked'],r.stderr
        assert len(save.read_bytes())==256 and save.read_bytes()[0]==0x00 and set(save.read_bytes()[1:])=={0xff},save.read_bytes()[:4].hex()
        r,second=run(machine,rom,prepared,state);assert second and save.read_bytes()[0]==0x01,r.stderr
        report['x24c02']={'counter_per_session':[0,save.read_bytes()[0]],'m68k_native':second['m68k_native']}
        shutil.rmtree(prepared)
        # 4. Realtec mapper: native dispatch follows its boot mirror and bank registers.
        rom=tmp/'realtec.md';rom.write_bytes(cartridge(512*1024,realtec_program(),title='MDN REALTEC FIXTURE'))
        prepared,receipt,machine=pipeline.preparation(rom,a.build,board={'board':'realtec','save':None,'source':'test fixture'})
        r,first=run(machine,rom,prepared,tmp/'realtec-state');assert first and not first['blocked'],r.stdout[-800:]+r.stderr[-800:]
        assert 0xff8<=first['m68k_pc']<0x1008,first  # the banked routine, not its boot-window alias
        report['realtec']={'m68k_pc':first['m68k_pc'],'m68k_native':first['m68k_native']}
        shutil.rmtree(prepared)
        for fixture_rom in (tmp/'sram.md',tmp/'eeprom.md',tmp/'x24c02.md',tmp/'realtec.md'):
            d=ROOT/'.local/discovery'/digest(fixture_rom)
            if d.is_dir() and not any(d.iterdir()):d.rmdir()
    print(json.dumps(report))
if __name__=='__main__':main()
