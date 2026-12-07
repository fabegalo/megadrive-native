"""Bounded end-to-end check using an already prepared native machine and a user ROM."""
import argparse,hashlib,json,pathlib,subprocess,tempfile,wave
ROOT=pathlib.Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('machine',type=pathlib.Path);p.add_argument('rom',type=pathlib.Path);p.add_argument('--frames',type=int,default=600);a=p.parse_args()
    if not 60<=a.frames<=3600:raise ValueError('Use 60..3600 frames')
    machine=a.machine.resolve();rom=a.rom.resolve();original=digest(rom)
    scratch=ROOT/'.local/validation';scratch.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='native-smoke-',dir=scratch) as tmp:
        out=pathlib.Path(tmp).resolve()
        if out.parent!=scratch.resolve():raise ValueError('Unexpected scratch location')
        result=subprocess.run([str(machine),str(rom),str(out),'--headless','--frames',str(a.frames)],capture_output=True,text=True,timeout=180)
        if result.returncode:raise AssertionError(result.stdout+result.stderr)
        stats=json.loads((out/'session-result.json').read_text())
        assert stats['blocked'] is False and stats['frames']==a.frames,stats
        assert stats['m68k_native']>0 and stats['z80_native']>0,stats
        assert stats['audio_samples']>0 and stats['nonzero_audio']>0,stats
        frame=out/'last-frame.ppm';audio=out/'last-audio.wav'
        assert frame.read_bytes().startswith(b'P6\n')
        with wave.open(str(audio)) as w:assert w.getnchannels()==2 and w.getframerate()==48000 and w.getnframes()>0
        changed=out/'changed.md';data=bytearray(rom.read_bytes());data[-1]^=1;changed.write_bytes(data)
        negative=subprocess.run([str(machine),str(changed),str(out),'--headless','--frames','1'],capture_output=True,text=True,timeout=10)
        assert negative.returncode==1 and 'ROM hash differs' in negative.stderr,negative
        assert digest(rom)==original,'Original input changed'
        print(json.dumps({'stats':stats,'frame_sha256':digest(frame),'audio_sha256':digest(audio),'changed_rom_rejected':True,'original_unchanged':True}))
if __name__=='__main__':main()
