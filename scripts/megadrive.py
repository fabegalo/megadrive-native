"""Read-only import, offline AOT preparation, verified cache and supervised sessions."""
import argparse,hashlib,json,os,pathlib,platform,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(data):return hashlib.sha256(data).hexdigest()
def inspect(path):
    path=pathlib.Path(path).resolve()
    size=path.stat().st_size
    if size<512 or size>4*1024*1024 or size%2:raise ValueError('Only even-sized raw cartridges of 512 bytes..4 MiB are currently supported')
    data=path.read_bytes()
    if b'32X' in data[256:272]:raise ValueError('32X needs a SH-2 AOT backend; this profile is not implemented')
    if not data[256:272].startswith(b'SEGA'):raise ValueError('Missing SEGA raw-cartridge header; SMD/archives are not implemented')
    pc=int.from_bytes(data[4:8],'big');sp=int.from_bytes(data[:4],'big')
    if pc%2 or pc+1>=size:raise ValueError('Invalid reset vector')
    checksum=sum(int.from_bytes(data[i:i+2],'big') for i in range(512,size,2))&65535
    return {'path':str(path),'sha256':sha(data),'size':size,'reset_pc':pc,'reset_sp':sp,'region_header':data[496:512].decode('ascii','replace').strip(),'checksum_matches':checksum==int.from_bytes(data[398:400],'big'),'header_system':data[256:272].decode('ascii','replace').strip()}
def run(args,**kw):
    print('+',subprocess.list2cmdline([str(x) for x in args]),flush=True)
    return subprocess.run([str(x) for x in args],check=True,**kw)
def cmake():
    import shutil
    value=shutil.which('cmake')
    if not value:raise ValueError('CMake not found: run from a C++ developer shell with CMake and Clang on PATH')
    return value
def compiler_identity(build):
    cache=(build/'CMakeCache.txt').read_text()
    import re
    value=re.search(r'^CMAKE_CXX_COMPILER:[^=]+=(.+)$',cache,re.M)
    if not value:raise ValueError('Missing configured compiler')
    exe=pathlib.Path(value[1].strip())
    return {'path':str(exe),'sha256':sha(exe.read_bytes())}
def validate_variants(directory):
    images=list(directory.glob('z80-*.bin'))
    if len(images)>32:raise ValueError('Discovery limit: more than 32 Z80 variants; review before extending')
    for image in images:
        data=image.read_bytes()
        if len(data)!=8192 or sha(data)!=image.stem[4:]:raise ValueError('Captured Z80 variant hash/size mismatch')
    for image in directory.glob('m68k-*.bin'):
        data=image.read_bytes()
        if len(data)!=65536 or sha(data)!=image.stem[5:]:raise ValueError('Captured 68000 variant hash/size mismatch')
def preparation(path,build):
    content=inspect(path);build=build.resolve()
    run([cmake(),'--build',build,'--target','mdn-codegen','--parallel','4'])
    compiler=compiler_identity(build)
    compiler['sdk_include']=os.environ.get('INCLUDE','');compiler['sdk_lib']=os.environ.get('LIB','')
    compiler['build_flags']=[line for line in (build/'CMakeCache.txt').read_text().splitlines() if line.startswith(('CMAKE_BUILD_TYPE:','CMAKE_CXX_FLAGS','CMAKE_EXE_LINKER_FLAGS','CMAKE_CXX_COMPILER_TARGET:'))]
    files=[ROOT/'CMakeLists.txt',ROOT/'deps.lock.json']+sorted((ROOT/'src').glob('*'))+sorted((ROOT/'scripts').glob('*.py'))
    tools={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in files if p.is_file()}
    key={'schema':1,'rom_sha256':content['sha256'],'sources':tools,'compiler':compiler,'host':sys.platform+'-'+platform.machine(),'profile':'md-ntsc-u-no-tmss','native_abi':1}
    directory=ROOT/'.local/aot'/sha(json.dumps(key,sort_keys=True).encode());directory.mkdir(parents=True,exist_ok=True)
    discovery=ROOT/'.local/discovery'/content['sha256'];discovery.mkdir(parents=True,exist_ok=True)
    generator=build/('mdn-codegen.exe' if os.name=='nt' else 'mdn-codegen')
    if not generator.is_file():raise ValueError('Build mdn-codegen first')
    validate_variants(discovery)
    ops_file=directory/'m68k-ops.cpp';ops_old=ops_file.read_bytes() if ops_file.exists() else None;ops_stamp=ops_file.stat().st_mtime_ns if ops_file.exists() else None
    for name,args in [('m68k.cpp',[generator,content['path'],directory,discovery]),('z80.cpp',[sys.executable,ROOT/'scripts/z80_codegen.py',directory,discovery])]:
        f=directory/name;old=f.read_bytes() if f.exists() else None;stamp=f.stat().st_mtime_ns if f.exists() else None
        run(args)
        if old is not None and old==f.read_bytes():os.utime(f,ns=(stamp,stamp))
    if ops_old is not None and ops_old==ops_file.read_bytes():os.utime(ops_file,ns=(ops_stamp,ops_stamp))
    if inspect(content['path'])['sha256']!=content['sha256']:raise ValueError('ROM changed during preparation')
    receipt={'key':key,'content':content,'generated':{p.name:sha(p.read_bytes()) for p in [directory/'m68k.cpp',directory/'m68k-ops.cpp',directory/'z80.cpp']}}
    tmp=directory/'receipt.pending';tmp.write_text(json.dumps(receipt,indent=2));os.replace(tmp,directory/'receipt.json')
    run([cmake(),'-S',ROOT,'-B',build,'-DMDN_PREPARED='+directory.as_posix()])
    exe=build/('mdn-machine.exe' if os.name=='nt' else 'mdn-machine')
    ledger=build/'native-receipt.json'
    trusted=json.loads(ledger.read_text()) if ledger.exists() else {}
    if exe.exists() and sha(exe.read_bytes())!=trusted.get('binary_sha256'):
        print('Native output absent from verified ledger or changed: relinking',flush=True)
        exe.unlink()
    run([cmake(),'--build',build,'--target','mdn-machine','--parallel','4'])
    receipt['binary_sha256']=sha(exe.read_bytes());(directory/'receipt.json').write_text(json.dumps(receipt,indent=2))
    staged=build/'native-receipt.pending';staged.write_text(json.dumps({'binary_sha256':receipt['binary_sha256'],'key':key},indent=2));os.replace(staged,ledger)
    return directory,receipt,exe
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['import','prepare','run','play']);parser.add_argument('rom',type=pathlib.Path);parser.add_argument('--build',type=pathlib.Path,default=ROOT/'build');parser.add_argument('--headless',action='store_true');parser.add_argument('--frames',type=int,default=0)
    a=parser.parse_args()
    if a.frames<0 or a.frames>36000:raise ValueError('Frame limit must be 0..36000')
    if a.command=='import':
        content=inspect(a.rom);directory=ROOT/'.local/catalog';directory.mkdir(parents=True,exist_ok=True);(directory/(content['sha256']+'.json')).write_text(json.dumps(content,indent=2));print(json.dumps(content,indent=2));return 0
    directory,receipt,exe=preparation(a.rom,a.build)
    print('Prepared:',directory,flush=True)
    if a.command=='prepare':return 0
    if sha(exe.read_bytes())!=receipt['binary_sha256']:raise ValueError('Prepared binary changed')
    if inspect(a.rom)['sha256']!=receipt['content']['sha256']:raise ValueError('ROM changed before launch')
    args=[exe,a.rom.resolve(),directory]
    if a.headless:args+=['--headless']
    if a.frames:args+=['--frames',str(a.frames)]
    return subprocess.run([str(x) for x in args],timeout=900 if a.headless else None).returncode
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,subprocess.SubprocessError) as e:print('Blocked:',e,file=sys.stderr);sys.exit(1)
