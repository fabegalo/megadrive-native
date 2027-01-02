"""Read-only import, offline AOT preparation, verified cache and supervised sessions."""
import argparse,functools,hashlib,json,os,pathlib,platform,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))  # tests load this file by path
from compute_version import current as current_version  # VERSION in packages and CI, else computed -dev
VERSION=current_version()
# A release package keeps user data outside its own folder (the launcher sets MDN_DATA_DIR),
# so replacing the package keeps the catalog, preparations, saves and build cache.
DATA=os.environ.get('MDN_DATA_DIR')
LOCAL=pathlib.Path(DATA).resolve() if DATA else ROOT/'.local'
BUILD=LOCAL/'build' if DATA else ROOT/'build'
CONTENT=LOCAL/'content' if DATA else ROOT/'content'
# Linux/macOS release packages carry SDL 3 (headers and library) for the session window.
SDL3=ROOT/'sdl3'
def sha(data):return hashlib.sha256(data).hexdigest()
# Mega-CD console profile -> required BIOS header region; each profile is qualified separately.
# Model 2 units carry the "CD2 BOOT ROM" with a "<region> 2" header; CDX/Multi-Mega are other units.
MEGA_CD={'mega-cd-ntsc-u':'U','mega-cd-ntsc-j':'J','mega-cd-pal':'E','mega-cd2-ntsc-u':'U 2','mega-cd2-ntsc-j':'J 2','mega-cd2-pal':'E 2'}
# Base cartridge consoles; the region (and PAL's 50 Hz clocks) is an explicit choice.
# -tmss profiles boot through the console's own TMSS ROM, supplied by the user (--tmss).
CARTRIDGE={'md-ntsc-u-no-tmss':'NTSC-U','md-ntsc-j-no-tmss':'NTSC-J','md-pal-no-tmss':'PAL',
           'md-ntsc-u-tmss':'NTSC-U','md-ntsc-j-tmss':'NTSC-J','md-pal-tmss':'PAL'}
TMSS_PROFILES={'md-ntsc-u-tmss','md-ntsc-j-tmss','md-pal-tmss'}

# Serial EEPROM types modeled by the pinned provider's M24C device, with their byte capacity.
# The Xicor X24C02 speaks the standard 24C02 protocol (device select + 8-bit word address),
# so it runs on the provider's M24C02; neither model buffers or wraps page writes.
PROVIDER_CHIP={'X24C02':'M24C02'}
EEPROM_CHIPS={'X24C01':128,'X24C02':256,'M24C01':128,'M24C02':256,'M24C04':512,'M24C08':1024,'M24C16':2048,'M24C32':4096,'M24C64':8192,'M24C65':8192,'M24C128':16384,'M24C256':32768,'M24C512':65536}

@functools.lru_cache(None)
def ares_boards(name):
    """Board facts by ROM hash from the pinned provider's cartridge analyzer (ISC).
    Its ROM patches/re-wiring are never applied: such boards are reported as unsupported."""
    import re
    text=(ROOT/'external/ares/mia/medium'/name).read_text(encoding='utf-8')
    boards={}
    for conditions,body in re.findall(r'if\((hash == "[0-9a-f]{64}"(?:\s*\|\|\s*hash == "[0-9a-f]{64}")*)\)\s*\{([^{}]*)\}',text):
        facts={}
        for statement in filter(None,(s.strip() for s in re.sub(r'//[^\n]*','',body).split(';'))):
            if m:=re.fullmatch(r'(ram|eeprom)\.mode = "(\w+)"',statement):facts.setdefault(m[1],{})['mode']=m[2]
            elif m:=re.fullmatch(r'(ram|eeprom)\.(size|rsda|wsda|wscl) = (\d+)(_KiB)?',statement):facts.setdefault(m[1],{})[m[2]]=int(m[3])*(1024 if m[4] else 1)
            elif statement=='ram.enable = true':facts.setdefault('ram',{})['enable']=True
            elif m:=re.fullmatch(r'board = "(\w+)"',statement):facts['board']=m[1]
            elif statement=='peripherals.jcart = 1':facts['jcart']=True
            elif re.fullmatch(r'rom\[0x[0-9a-f]+\] = 0x[0-9a-f]+',statement):facts['patch']=True
            elif statement.startswith(('rom.resize','for(','memory::copy')):facts['rewired']=True
            else:raise ValueError(f'Unrecognized board fact in pinned ares {name}: {statement}')
        for h in re.findall(r'[0-9a-f]{64}',conditions):
            entry=boards.setdefault(h,{})
            for k,v in facts.items():entry[k]={**entry[k],**v} if isinstance(v,dict) and k in entry else v
    rewired=[(s,int(n)*1024*1024) for s,n in re.findall(r'if\(serial == "([^"]+)" && rom\.size\(\) >= (\d+)_MiB\)',text)]
    offsets={(s,int(n)*1024*1024):int(o,16) for s,n,o in re.findall(r'if\(serial == "([^"]+)" && rom\.size\(\) == (\d+)_MiB\) \{\s*offset \+= (0x[0-9a-f]+);',text)}
    return boards,rewired,offsets

def cartridge_board(data,system):
    """Cartridge board contract: the Sega standard board (ROM, SSF bank registers, $A130F1 save
    control) with header-declared SRAM, or provider-catalogued SRAM/EEPROM wiring."""
    digest=sha(data);name='mega-32x.cpp' if system=='32x' else 'mega-drive.cpp'
    boards,rewired,offsets=ares_boards(name);facts=boards.get(digest,{})
    serial=data[0x180:0x18e].decode('latin-1');text=lambda a:' '.join(''.join(c if ' '<=c<='~' else ' ' for c in data[a:a+48].decode('latin-1')).split())
    if system=='md':
        if text(0x120)=='Game Genie':raise ValueError('Game Genie is a pass-through device; it is not exposed')
        if text(0x150)=='Virtua Racing':raise ValueError('Virtua Racing requires the SVP (SSP1601) chip, which still needs native code preparation')
    # Realtec: the provider's bank/size/enable mapper; native dispatch follows its live decode.
    if facts.get('board') not in (None,'REALTEC'):raise ValueError(f'The {facts["board"]} cartridge mapper is not implemented')
    if facts.get('jcart'):raise ValueError('J-Cart controller ports are not implemented')
    if facts.get('rewired') or any(serial==s and len(data)>=n for s,n in rewired if system=='md'):raise ValueError('This dump needs board-specific ROM address wiring that is not implemented')
    if facts.get('patch'):raise ValueError('This cartridge relies on unmodeled copy-protection hardware')
    offset=offsets.get((serial,len(data)),0) if system=='md' else 0
    ram=None
    if data[0x1b0+offset:0x1b2+offset]==b'RA':
        start=int.from_bytes(data[0x1b4+offset:0x1b8+offset],'big');end=int.from_bytes(data[0x1b8+offset:0x1bc+offset],'big')
        mode={(0,0):'upper',(1,1):'lower',(0,1):'word'}.get((start&1,end&1))
        if mode:
            size=(end-start+1) if mode=='word' else (end-start+2)>>1
            if not 0<size<=65536 or end>=0x400000:raise ValueError(f'Header declares an invalid backup RAM range ${start:06x}-${end:06x}')
            ram={'mode':mode,'size':size,'address':start&~1,'enable':False}
    if 'ram' in facts:ram={**(ram or {'address':0x200000,'enable':False}),**facts['ram']}
    save=None
    if facts.get('eeprom'):
        e=facts['eeprom']
        if e.get('mode') not in EEPROM_CHIPS:raise ValueError(f'EEPROM chip {e.get("mode")} is not modeled by the pinned hardware provider')
        if e.get('size')!=EEPROM_CHIPS[e['mode']]:raise ValueError('EEPROM capacity disagrees with its chip type in provider data')
        address=(ram or {}).get('address',0x200000) if system=='md' else 0x200000
        save={'type':'eeprom','chip':e['mode'],'address':address,'size':e['size'],'rsda':e.get('rsda',0),'wsda':e.get('wsda',0),'wscl':e.get('wscl',0)}
    elif ram and ram.get('mode') and ram.get('size'):
        save={'type':'sram','mode':ram['mode'],'address':ram['address'],'size':ram['size'],'enable':bool(ram['enable']) and system=='md'}
    if facts.get('board')=='REALTEC':
        if save:raise ValueError('Realtec boards with save memory are not described by the provider')
        return {'board':'realtec','save':None,'source':'provider catalogue'}
    return {'board':'sega-standard','save':save,'source':'provider catalogue' if digest in boards else 'header'}

def board_descriptor(board):
    if board and board.get('board')=='realtec':return 'realtec'
    s=board and board['save']
    if not s:return 'none'
    if s['type']=='sram':return f"sram:{s['mode']}:{s['address']}:{s['size']}:{int(s['enable'])}"
    return f"eeprom:{PROVIDER_CHIP.get(s['chip'],s['chip'])}:{s['address']}:{s['size']}:{s['rsda']}:{s['wsda']}:{s['wscl']}"

def inspect_tmss(path):
    path=pathlib.Path(path).resolve();data=path.read_bytes()
    if len(data)!=2048:raise ValueError('TMSS ROM must be a raw 2048-byte image')
    if len(set(data))<2:raise ValueError('Invalid blank TMSS ROM')
    pc=int.from_bytes(data[4:8],'big')
    if pc%2 or pc<8 or pc>=2048:raise ValueError('Invalid TMSS reset vector/byte order')
    return {'path':str(path),'size':2048,'sha256':sha(data)}

def inspect_32x_firmware(directory):
    directory=pathlib.Path(directory).resolve()
    result={}
    for role,size in [('vector',256),('master',2048),('slave',1024)]:
        matches=[p for p in directory.iterdir() if p.is_file() and p.stat().st_size==size]
        if len(matches)!=1:raise ValueError(f'32X needs exactly one {role} boot ROM of {size} bytes in {directory}')
        p=matches[0];data=p.read_bytes()
        if len(set(data))<2:raise ValueError(f'Invalid blank 32X {role} boot ROM')
        if role!='vector':
            pc=int.from_bytes(data[:4],'big')
            if pc%2 or pc<8 or pc>=size:raise ValueError(f'Invalid 32X {role} reset vector/byte order')
        result[role]={'path':str(p),'size':size,'sha256':sha(data)}
    return result

def inspect_disc(path):
    import re
    path=pathlib.Path(path).resolve()
    if path.suffix.lower()!='.cue' or path.stat().st_size>1024*1024:raise ValueError('Use a CUE sheet of at most 1 MiB with raw BINARY tracks')
    text=path.read_text(encoding='utf-8-sig')
    files=re.findall(r'^\s*FILE\s+"([^"]+)"\s+(\S+)\s*$',text,re.M|re.I)
    if not files or len(files)>99:raise ValueError('CUE must reference 1..99 track files')
    tracks=[];total=0
    for name,kind in files:
        if kind.upper()!='BINARY':raise ValueError('Only raw BINARY track files are exposed')
        track=(path.parent/name).resolve()
        if not track.is_relative_to(path.parent):raise ValueError('CUE track path escapes its disc directory')
        size=track.stat().st_size;total+=size
        if not size or size%2352 or total>1024**3:raise ValueError('Raw CD tracks must contain 2352-byte sectors, at most 1 GiB per disc')
        digest=hashlib.sha256()
        with track.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
        tracks.append({'path':str(track),'size':size,'sha256':digest.hexdigest()})
    cue_hash=sha(path.read_bytes())
    identity={'cue_sha256':cue_hash,'tracks':[{k:t[k] for k in ('size','sha256')} for t in tracks]}
    return {'path':str(path),'sha256':sha(json.dumps(identity,sort_keys=True,separators=(',',':')).encode()),'cue_sha256':cue_hash,'tracks':tracks}
def cdc_track(disc):
    """Only a standalone first MODE1 track starting at file sector zero has an unambiguous LBA."""
    import re
    cue=pathlib.Path(disc['path']).read_text(encoding='utf-8-sig')
    first=re.split(r'^\s*FILE\s+',cue,flags=re.I|re.M)[1]
    lines=[line.strip().upper().split() for line in first.splitlines()[1:] if line.strip()]
    if lines==[['TRACK','01','MODE1/2352'],['INDEX','01','00:00:00']]:
        return [disc['tracks'][0]['path']]
    return []

def disc_boot_area(disc):
    """User data of the first data track's boot area (header, IP and SP), or None without a
    SEGADISCSYSTEM header. Raw MODE1/2352 sectors: 16-byte sync/header, then 2,048 data bytes."""
    import struct
    track=pathlib.Path(disc['tracks'][0]['path'])
    with track.open('rb') as f:
        first=f.read(2352)
        if len(first)<2352 or first[:12]!=b'\x00'+b'\xff'*10+b'\x00' or first[15]!=1:return None
        header=first[16:16+2048]
        if header[:14]!=b'SEGADISCSYSTEM':return None
        ip_offset,ip_size=struct.unpack('>2I',header[0x30:0x38]);sp_offset,sp_size=struct.unpack('>2I',header[0x40:0x48])
        end=max(ip_offset+ip_size,sp_offset+sp_size)
        if end<=0x200 or end>0x80000:raise ValueError('Mega-CD disc header IP/SP fields are outside the boot area')
        sectors=-(-end//2048);f.seek(0);raw=f.read(sectors*2352)
    if len(raw)!=sectors*2352:raise ValueError('Mega-CD disc boot area is truncated')
    data=b''
    for n in range(sectors):
        s=raw[n*2352:(n+1)*2352]
        if s[:12]!=b'\x00'+b'\xff'*10+b'\x00' or s[15]!=1:raise ValueError('Mega-CD disc boot area is not MODE1 data')
        data+=s[16:16+2048]
    return data
def inspect(path,profile='md-ntsc-u-no-tmss'):
    path=pathlib.Path(path).resolve()
    size=path.stat().st_size
    if size<512 or size>8*1024*1024 or size%2:raise ValueError('Only even-sized raw cartridges of 512 bytes..8 MiB are currently supported')
    data=path.read_bytes()
    if profile in MEGA_CD:
        if size!=131072:raise ValueError('Mega-CD BIOS must be a raw 128 KiB image')
        if not data[256:272].startswith(b'SEGA') or b'BOOT ROM' not in data[288:384]:raise ValueError('Missing Mega-CD boot ROM header; byte-swapped images are not accepted')
        if b'MEGA-LD' in data[288:384]:raise ValueError('LaserActive BIOS requires unimplemented LaserActive hardware')
        region=MEGA_CD[profile];header=data[496:512].strip(b' \x00')
        model='Model 2' if region.endswith('2') else 'Model 1'
        if header!=region.encode():raise ValueError(f'Profile {profile} requires a {model} BIOS with header region {region}; header {header.decode("ascii","replace")!r} needs another profile or revision qualification')
        if model=='Model 2' and (data[256:272]!=b'SEGA MEGA DRIVE ' or not data[288:304].startswith(b'CD2 BOOT ROM ')):raise ValueError(f'Profile {profile} accepts only an original "CD2 BOOT ROM"; {data[288:304].decode("ascii","replace").strip()!r} is another unit or a modified revision without qualification')
        pc=int.from_bytes(data[4:8],'big')
        if pc%2 or pc+1>=size:raise ValueError('Invalid BIOS reset vector')
        return {'path':str(path),'sha256':sha(data),'size':size,'reset_pc':pc,'reset_sp':int.from_bytes(data[:4],'big'),'region_header':region,'header_system':data[256:272].decode('ascii','replace').strip(),'firmware_header':data[288:384].decode('ascii','replace').strip()}
    if profile not in (*CARTRIDGE,'32x-ntsc-u'):raise ValueError('Unsupported machine profile')
    if profile=='32x-ntsc-u':
        if b'32X' not in data[256:272] or size&(size-1) or size>4*1024*1024:raise ValueError('32X requires a raw SEGA 32X cartridge with power-of-two size of at most 4 MiB')
    elif b'32X' in data[256:272]:raise ValueError('32X cartridge requires the 32x-ntsc-u profile and its three original boot ROMs')
    if not data[256:272].startswith(b'SEGA'):raise ValueError('Missing SEGA raw-cartridge header; SMD/archives are not implemented')
    pc=int.from_bytes(data[4:8],'big');sp=int.from_bytes(data[:4],'big')
    if pc%2 or pc+1>=size:raise ValueError('Invalid reset vector')
    checksum=sum(int.from_bytes(data[i:i+2],'big') for i in range(512,size,2))&65535
    return {'path':str(path),'sha256':sha(data),'size':size,'reset_pc':pc,'reset_sp':sp,'region_header':data[496:512].decode('ascii','replace').strip(),'checksum_matches':checksum==int.from_bytes(data[398:400],'big'),'header_system':data[256:272].decode('ascii','replace').strip(),'board':cartridge_board(data,'32x' if profile=='32x-ntsc-u' else 'md')}
def run(args,**kw):
    print('+',subprocess.list2cmdline([str(x) for x in args]),flush=True)
    return subprocess.run([str(x) for x in args],check=True,**kw)
@functools.cache
def cmake():
    from bootstrap_cmake import ensure_cmake
    return ensure_cmake(ROOT)
def configure(build):
    """A build directory without a CMake cache (first preparation) is configured with Ninja and Clang."""
    import shutil
    options = package_options(build)
    if os.name == 'nt':
        import bootstrap_llvm
        cc = cxx = bootstrap_llvm.compiler()
        if '--fresh' not in options:
            options += bootstrap_llvm.cache_options(build, 'megadrive-native')
    else:
        cc, cxx = 'clang', 'clang++'
    cache = build / 'CMakeCache.txt'
    if cache.is_file() and '--fresh' not in options:
        # Regenerate Ninja rules when their recorded CMake moved or changed version.
        if 'CMAKE_COMMAND:INTERNAL=' + cmake().as_posix() not in cache.read_text(encoding='utf-8').splitlines():
            run([cmake(), '-S', ROOT, '-B', build, *options])
        return
    missing=[tool for tool in ('ninja',cxx) if not shutil.which(tool)]
    if missing:raise ValueError('Missing preparation tools: '+', '.join(missing)+' (see Requirements in the README)')
    run([cmake(),'-S',ROOT,'-B',build,'-G','Ninja','-DCMAKE_BUILD_TYPE=Release','-DCMAKE_C_COMPILER='+cc,'-DCMAKE_CXX_COMPILER='+cxx,'-DPython3_EXECUTABLE='+sys.executable,*options])
def compiler_identity(build):
    cache=(build/'CMakeCache.txt').read_text()
    import re
    value=re.search(r'^CMAKE_CXX_COMPILER:[^=]+=(.+)$',cache,re.M)
    if not value:raise ValueError('Missing configured compiler')
    import shutil  # CMake 4 caches a bare -DCMAKE_CXX_COMPILER name such as clang++ as given
    exe=pathlib.Path(shutil.which(value[1].strip()) or value[1].strip())
    result={'path':str(exe),'sha256':sha(exe.read_bytes()),'sdk_include':os.environ.get('INCLUDE',''),'sdk_lib':os.environ.get('LIB','')}
    result['build_flags']=[line for line in cache.splitlines() if line.startswith(('CMAKE_BUILD_TYPE:','CMAKE_CXX_FLAGS','CMAKE_EXE_LINKER_FLAGS','CMAKE_CXX_COMPILER_TARGET:'))]
    # Compiler feedback is an input too; changing a profile must invalidate native output.
    result['profile_inputs']={}
    for flag in result['build_flags']:
        for match in re.finditer(r'-fprofile-(?:(?:instr|sample)-)?use=(?:"([^"]+)"|([^\s]+))',flag):
            p=pathlib.Path(match[1] or match[2]).resolve()
            if not p.is_file() or p.stat().st_size>256*1024*1024:raise ValueError('Compiler profile must be a file of at most 256 MiB')
            result['profile_inputs'][str(p)]=sha(p.read_bytes())
    return result
def write_compiler_stamp(build,identity):
    path=build/'mdn-compiler-input.hpp'
    text='// Native compiler inputs: '+sha(json.dumps(identity,sort_keys=True).encode())+'\n'
    if not path.exists() or path.read_text()!=text:
        pending=path.with_suffix('.pending');pending.write_text(text);os.replace(pending,path)

def validate_variants(directory):
    images=list(directory.glob('z80-*.bin'))
    if len(images)>32:raise ValueError('Discovery limit: more than 32 Z80 variants; review before extending')
    for image in images:
        data=image.read_bytes()
        if len(data)!=8192 or sha(data)!=image.stem[4:]:raise ValueError('Captured Z80 variant hash/size mismatch')
    images=list(directory.glob('m68k-*.bin'))+list(directory.glob('pram-*.bin'))+list(directory.glob('wram-*.bin'))
    if len(images)>64:raise ValueError('Discovery limit: more than 64 68000 RAM variants')
    for image in images:
        data=image.read_bytes()
        if image.stem.startswith('pram-'):
            import re
            if not re.fullmatch(r'pram-0[0-7]0000-[0-9a-f]{64}',image.stem):raise ValueError('Invalid program RAM page name')
        if image.stem.startswith('wram-'):
            import re
            if not re.fullmatch(r'wram-0[0-3]0000-[0-9a-f]{64}',image.stem):raise ValueError('Invalid Word RAM page name')
        if len(data)!=65536 or sha(data)!=image.stem.rsplit('-',1)[1]:raise ValueError('Captured 68000 variant hash/size mismatch')
    images=list(directory.glob('sdram-*.bin'))+list(directory.glob('shcache-*.bin'))
    if len(images)>64:raise ValueError('Discovery limit: more than 64 SH-2 RAM variants')
    for image in images:
        import re
        cache=image.stem.startswith('shcache-')
        if not re.fullmatch(r'shcache-[0-9a-f]{64}' if cache else r'sdram-0[0-3]0000-[0-9a-f]{64}',image.stem):raise ValueError('Invalid SH-2 RAM page name')
        data=image.read_bytes()
        if len(data)!=(4096 if cache else 65536) or sha(data)!=image.stem.rsplit('-',1)[1]:raise ValueError('Captured SH-2 variant hash/size mismatch')

def packaged_sdk():
    if (ROOT / 'package-manifest.json').is_file():
        return ROOT / 'tools/achievements'
    return None


def package_options(build):
    sdk = packaged_sdk()
    if sdk is None:
        return []
    options = ['-DNativeAchievements_DIR:PATH=' + sdk.as_posix()]
    cache = build / 'CMakeCache.txt'
    if cache.is_file():
        # A replacement package can be extracted elsewhere while saves and the
        # build folder survive. Never configure against the old installation.
        lines = cache.read_text(encoding='utf-8').splitlines()
        if 'CMAKE_PROJECT_NAME:STATIC=megadrive-native' not in lines:
            raise ValueError('Select a separate build directory for this package')
        for line in lines:
            if line.startswith('CMAKE_HOME_DIRECTORY:') and pathlib.Path(line.partition('=')[2]) != ROOT:
                options.append('--fresh')
    return options


def achievement_inputs(build):
    # The installed SDK wins over stale developer cache settings, including
    # before the first CMake configure and after moving an installation.
    sdk = packaged_sdk()
    if sdk is None:
        cache = build / 'CMakeCache.txt'
        if not cache.is_file():
            return {}
        for line in cache.read_text(encoding='utf-8').splitlines():
            if line.startswith('NativeAchievements_DIR:'):
                folder = line.partition('=')[2]
                if folder and not folder.endswith('-NOTFOUND'):
                    sdk = pathlib.Path(folder)
                break
    if sdk is None:
        return {}
    archive = 'lib/NativeAchievements.lib' if os.name == 'nt' else 'lib/libNativeAchievements.a'
    return {name: sha((sdk / name).read_bytes()) for name in ('native_achievements.hpp', archive)}


def preparation(path,build,profile='md-ntsc-u-no-tmss',disc=None,firmware=None,board=None,cold=False,tmss=None):
    content=inspect(path,profile);build=build.resolve()
    configure(build)
    # board: test fixtures only (synthetic ROMs absent from the provider catalogue)
    if board is not None:content['board']=board
    if (profile=='32x-ntsc-u') != bool(firmware):raise ValueError('32X requires three verified original boot ROMs')
    if (profile in TMSS_PROFILES) != bool(tmss):raise ValueError("TMSS profiles (and only they) require the console's original TMSS ROM")
    compiler=compiler_identity(build)
    write_compiler_stamp(build,compiler)
    run([cmake(),'--build',build,'--target','mdn-codegen','--parallel','4'])
    if compiler_identity(build)!=compiler:raise ValueError('Compiler configuration/profile changed during code generation; prepare again')
    files=[ROOT/'CMakeLists.txt',ROOT/'deps.lock.json',ROOT/'VERSION']+sorted((ROOT/'src').glob('*'))+sorted((ROOT/'scripts').glob('*.py'))
    tools={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in files if p.is_file()}
    discovery=LOCAL/'discovery'/content['sha256'];discovery.mkdir(parents=True,exist_ok=True)
    if cold:
        # Cold preparation: static analysis only; captured session variants are not inputs.
        discovery=LOCAL/'cold-empty';discovery.mkdir(parents=True,exist_ok=True)
        if any(discovery.iterdir()):raise ValueError(f'{discovery} must stay empty')
    validate_variants(discovery)
    key={'schema':2,'rom_sha256':content['sha256'],'sources':tools,'compiler':compiler,'host':sys.platform+'-'+platform.machine(),'profile':profile,'native_abi':3,'variants':{p.name:sha(p.read_bytes()) for p in sorted(discovery.glob('*.bin'))}}
    key['disc_sha256']=disc['sha256'] if disc else None
    key['firmware']={role:{k:e[k] for k in ('size','sha256')} for role,e in firmware.items()} if firmware else None
    key['board']=board_descriptor(content.get('board'))
    key['tmss']={k:tmss[k] for k in ('size','sha256')} if tmss else None
    key['achievements'] = achievement_inputs(build)
    key['cold']=cold
    directory=LOCAL/'aot'/sha(json.dumps(key,sort_keys=True).encode());directory.mkdir(parents=True,exist_ok=True)
    generator=build/('mdn-codegen.exe' if os.name=='nt' else 'mdn-codegen')
    if not generator.is_file():raise ValueError('Build mdn-codegen first')
    validate_variants(discovery)
    native_ops={}
    for name in ('m68k-ops.cpp','sh2-ops.cpp'):
        p=directory/name
        if p.exists():native_ops[name]=(p.read_bytes(),p.stat().st_mtime_ns)
    if firmware:(directory/'firmware.json').write_text(json.dumps(firmware,indent=2))
    # Mega-CD: the disc's boot area (header, IP, SP) is a cold-analysis input of the 68000 compiler.
    boot=disc_boot_area(disc) if disc and profile in MEGA_CD else None
    if boot:(directory/'disc-boot.bin').write_bytes(boot)
    generators=[('m68k.cpp',[generator,content['path'],directory,discovery,profile,key['board']]+([firmware['vector']['path']] if firmware else [])+([tmss['path']] if tmss else [])+([directory/'disc-boot.bin',*cdc_track(disc)] if boot else [])),('z80.cpp',[sys.executable,ROOT/'scripts/z80_codegen.py',directory,discovery]),('sh2.cpp',[sys.executable,ROOT/'scripts/sh2_codegen.py',directory,discovery]+([directory/'firmware.json',content['path']] if firmware else []))]
    for name,args in generators:
        f=directory/name;old=f.read_bytes() if f.exists() else None;stamp=f.stat().st_mtime_ns if f.exists() else None
        run(args)
        if old is not None and old==f.read_bytes():os.utime(f,ns=(stamp,stamp))
    for name,(data,stamp) in native_ops.items():
        p=directory/name
        if p.read_bytes()==data:os.utime(p,ns=(stamp,stamp))
    if inspect(content['path'],profile)['sha256']!=content['sha256']:raise ValueError('Content changed during preparation')
    if board is None and inspect(content['path'],profile).get('board')!=content.get('board'):raise ValueError('Cartridge board identification changed during preparation')
    if firmware and inspect_32x_firmware(pathlib.Path(firmware['vector']['path']).parent)!=firmware:raise ValueError('32X firmware changed during preparation')
    if tmss and inspect_tmss(tmss['path'])!=tmss:raise ValueError('TMSS ROM changed during preparation')
    if boot and inspect_disc(pathlib.Path(disc['path']))!=disc:raise ValueError('Disc changed during preparation')
    receipt={'key':key,'content':content,'disc':disc,'firmware':firmware,'tmss':tmss,'generated':{p.name:sha(p.read_bytes()) for p in [directory/'m68k.cpp',directory/'m68k-ops.cpp',directory/'z80.cpp',directory/'sh2.cpp',directory/'sh2-ops.cpp',directory/'static-analysis.json',*sorted(directory.glob('static-*.bin'))]}}
    receipt['static_analysis']=json.loads((directory/'static-analysis.json').read_text())
    tmp=directory/'receipt.pending';tmp.write_text(json.dumps(receipt,indent=2));os.replace(tmp,directory/'receipt.json')
    run([cmake(),'-S',ROOT,'-B',build,'-DMDN_PREPARED='+directory.as_posix(),*package_options(build),
         *(['-DMDN_SDL3=ON','-DSDL3_DIR='+(SDL3/'lib/cmake/SDL3').as_posix()] if SDL3.is_dir() else [])])
    exe=build/('mdn-machine.exe' if os.name=='nt' else 'mdn-machine')
    ledger=build/'native-receipt.json'
    trusted=json.loads(ledger.read_text()) if ledger.exists() else {}
    if exe.exists() and sha(exe.read_bytes())!=trusted.get('binary_sha256'):
        print('Native output absent from verified ledger or changed: relinking',flush=True)
        exe.unlink()
    run([cmake(),'--build',build,'--target','mdn-machine','--parallel','4'])
    if compiler_identity(build)!=compiler:raise ValueError('Compiler configuration/profile changed during preparation; prepare again')
    if any(sha(p.read_bytes())!=tools[str(p.relative_to(ROOT))] for p in files if p.is_file()):raise ValueError('Project sources changed during preparation; prepare again')
    validate_variants(discovery)
    if {p.name:sha(p.read_bytes()) for p in sorted(discovery.glob('*.bin'))}!=key['variants']:raise ValueError('Discovered programs changed during preparation; prepare again')
    if inspect(content['path'],profile)['sha256']!=content['sha256']:raise ValueError('Content changed during native compilation')
    if firmware and inspect_32x_firmware(pathlib.Path(firmware['vector']['path']).parent)!=firmware:raise ValueError('32X firmware changed during native compilation')
    receipt['binary_sha256']=sha(exe.read_bytes());(directory/'receipt.json').write_text(json.dumps(receipt,indent=2))
    staged=build/'native-receipt.pending';staged.write_text(json.dumps({'binary_sha256':receipt['binary_sha256'],'key':key},indent=2));os.replace(staged,ledger)
    return directory,receipt,exe
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['import','prepare','run','play']);parser.add_argument('rom',type=pathlib.Path);parser.add_argument('--build',type=pathlib.Path,default=BUILD);parser.add_argument('--headless',action='store_true');parser.add_argument('--frames',type=int,default=0)
    parser.add_argument('--version',action='version',version='megadrive-native '+VERSION)
    parser.add_argument('--profile',choices=[*CARTRIDGE,*MEGA_CD,'32x-ntsc-u'],default='md-ntsc-u-no-tmss')
    parser.add_argument('--firmware-dir',type=pathlib.Path,default=CONTENT/'bios/32x')
    parser.add_argument('--disc',type=pathlib.Path)
    parser.add_argument('--tmss',type=pathlib.Path,help="the console's original 2 KiB TMSS ROM (-tmss profiles)")
    parser.add_argument('--state-dir',type=pathlib.Path)
    parser.add_argument('--input-script',type=pathlib.Path)
    parser.add_argument('--audio-start-frame',type=int,default=0)
    parser.add_argument('--pad',choices=['auto','3','6'],default='auto',help='controller 1: three-button, six-button, or by cartridge header')
    parser.add_argument('--pad2',choices=['auto','3','6','none'],default='auto',help='controller 2: three-button, six-button, by cartridge header, or no controller')
    parser.add_argument('--keymap',default='',help='keyboard bindings as BUTTON=VK[,BUTTON=VK...] (Windows virtual-key codes); P2.BUTTON binds controller 2')
    parser.add_argument('--cold',action='store_true',help='prepare from static analysis only, ignoring captured session variants')
    a=parser.parse_args()
    import re
    binding=r'(?:(?:P2\.)?(?:Up|Down|Left|Right|A|B|C|Start|X|Y|Z|Mode)|Reset)=\d{1,3}'
    if a.keymap and not re.fullmatch(binding+'(,'+binding+')*',a.keymap):raise ValueError('Invalid --keymap')
    if a.disc and a.profile not in MEGA_CD:raise ValueError('A disc requires the Mega-CD profile')
    disc=inspect_disc(a.disc) if a.disc else None
    firmware=inspect_32x_firmware(a.firmware_dir) if a.profile=='32x-ntsc-u' else None
    tmss=inspect_tmss(a.tmss) if a.tmss else None
    if a.frames<0 or a.frames>36000:raise ValueError('Frame limit must be 0..36000')
    if not 0<=a.audio_start_frame<=36000:raise ValueError('Audio capture frame must be 0..36000')
    if a.command=='import':
        content=inspect(a.rom,a.profile);directory=LOCAL/'catalog';directory.mkdir(parents=True,exist_ok=True);(directory/(content['sha256']+'.json')).write_text(json.dumps(content,indent=2))
        if disc:(directory/(disc['sha256']+'.json')).write_text(json.dumps(disc,indent=2))
        if firmware:
            for e in firmware.values():(directory/(e['sha256']+'.json')).write_text(json.dumps(e,indent=2))
        if tmss:(directory/(tmss['sha256']+'.json')).write_text(json.dumps(tmss,indent=2))
        print(json.dumps({'bios':content,'disc':disc} if disc else content,indent=2));return 0
    directory,receipt,exe=preparation(a.rom,a.build,a.profile,disc,firmware,cold=a.cold,tmss=tmss)
    print('Prepared:',directory,flush=True)
    if a.disc and inspect_disc(a.disc)!=disc:raise ValueError('Disc changed during preparation')
    if a.command=='prepare':return 0
    if sha(exe.read_bytes())!=receipt['binary_sha256']:raise ValueError('Prepared binary changed')
    if inspect(a.rom,a.profile)['sha256']!=receipt['content']['sha256']:raise ValueError('Content changed before launch')
    args=[exe,a.rom.resolve(),directory]
    if firmware:
        if inspect_32x_firmware(a.firmware_dir)!=firmware:raise ValueError('32X firmware changed before launch')
        for role in ('vector','master','slave'):args+=['--firmware-'+role,firmware[role]['path']]
    if tmss:
        if inspect_tmss(a.tmss)!=tmss:raise ValueError('TMSS ROM changed before launch')
        args+=['--firmware-tmss',tmss['path']]
    if a.disc:
        (directory/'disc-receipt.json').write_text(json.dumps(disc,indent=2))
        args+=['--disc',a.disc.resolve()]
    if a.state_dir:args+=['--state-dir',a.state_dir.resolve()]
    if a.input_script:args+=['--input-script',a.input_script.resolve()]
    if a.audio_start_frame:args+=['--audio-start-frame',str(a.audio_start_frame)]
    if a.pad!='auto':args+=['--pad',a.pad]
    if a.pad2!='auto':args+=['--pad2',a.pad2]
    if a.keymap:args+=['--keymap',a.keymap]
    if a.headless:args+=['--headless']
    if a.frames:args+=['--frames',str(a.frames)]
    env=dict(os.environ)
    if (ROOT/'vcruntime140.dll').exists():env['PATH']=str(ROOT)+os.pathsep+env.get('PATH','')  # packaged Microsoft C++ runtime
    if SDL3.is_dir():
        name='DYLD_LIBRARY_PATH' if sys.platform=='darwin' else 'LD_LIBRARY_PATH'
        env[name]=str(SDL3/'lib')+(os.pathsep+env[name] if env.get(name) else '')
    return subprocess.run([str(x) for x in args],timeout=900 if a.headless else None,env=env).returncode
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,subprocess.SubprocessError) as e:print('Blocked:',e,file=sys.stderr);sys.exit(1)
