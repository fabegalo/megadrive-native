"""Original 32X boot and first-fight A/B regression; requires the user's originals."""
import argparse,hashlib,importlib.util,json,os,pathlib,struct,subprocess,tempfile,wave

ROOT=pathlib.Path(__file__).resolve().parents[1]
ROM_SHA256='2cb563914f6187f0f97588c46ccb112c7de2194b346a33992f5c69ca7611a65b'
FIRMWARE_SHA256={
    'vector':'a2d6b6e1544467e27d404634de6e6b0a54ed4b3babb6b71739a260e1be04ebfc',
    'master':'4c6128229bd24dae5f11d3f569ca592665f141bef26cef937e2ce4d9b548cc3b',
    'slave':'7bde4245ce00c51a23a1ce73a881752e7b14dc12416e175352a3807338e04745',
}
spec=importlib.util.spec_from_file_location('pipeline',ROOT/'scripts/megadrive.py')
pipeline=importlib.util.module_from_spec(spec);spec.loader.exec_module(pipeline)

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('machine',type=pathlib.Path);parser.add_argument('rom',type=pathlib.Path)
    parser.add_argument('--firmware-dir',type=pathlib.Path,default=ROOT/'content/bios/32x')
    args=parser.parse_args();machine=args.machine.resolve();rom=args.rom.resolve()
    firmware=pipeline.inspect_32x_firmware(args.firmware_dir)
    assert digest(rom)==ROM_SHA256,'Requires the supplied Mortal Kombat II Japan/USA revision'
    assert {r:e['sha256'] for r,e in firmware.items()}==FIRMWARE_SHA256,'Requires the qualified original 32X boot ROMs'
    scratch=pipeline.LOCAL/'validation';scratch.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='32x-smoke-',dir=scratch) as tmp:
        out=pathlib.Path(tmp).resolve();assert out.parent==scratch.resolve()
        inputs=out/'buttons.input'
        common='1200 1202 Start\n1400 1402 Start\n1600 1602 A\n'
        # The reference hashes were recorded with controller port 2 empty; MK II reads port 2 too.
        base=[str(machine),str(rom),str(out),'--headless','--frames','3000','--audio-start-frame','2400','--input-script',str(inputs),'--pad2','none']
        firmware_args=[]
        for role in ('vector','master','slave'):firmware_args+=['--firmware-'+role,firmware[role]['path']]
        equivalence=[]
        for enabled in ('0','1'):
            probe=[str(machine),str(rom),str(out),'--headless','--frames','600','--pad2','none']+firmware_args
            process=subprocess.run(probe,capture_output=True,text=True,timeout=120,
                env=os.environ|{'MDN_POLL_ACCELERATION':enabled})
            assert process.returncode==0,process.stdout+process.stderr
            stats=json.loads((out/'session-result.json').read_text())
            assert not stats['blocked'] and stats['frames']==600,stats
            equivalence.append({'state':{k:v for k,v in stats.items() if k not in
                ('elapsed_ms','recent_fps','sh2_poll_iterations','sh2_cached_poll_instructions','sh2_fused_poll_instructions')},
                'frame':digest(out/'last-frame.ppm'),'audio':digest(out/'last-audio.wav')})
        assert equivalence[0]==equivalence[1],'Native block optimization changed guest behavior'
        assert equivalence[1]['state']['sh2_state_sha256']=='563ae13f891629f75b1c514540e615a523ef9f4099eb8b7b9ee76c7da0c26522'
        print('600-frame native block equivalence passed',flush=True)
        results={}
        for name,extra in [('idle',''),('move_attack','2700 2750 Right\n2780 2790 X\n2820 2830 B\n')]:
            inputs.write_text(common+extra)
            process=subprocess.run(base+firmware_args,capture_output=True,text=True,timeout=300,
                env=os.environ|{'MDN_POLL_ACCELERATION':'1'})
            assert process.returncode==0,process.stdout+process.stderr
            stats=json.loads((out/'session-result.json').read_text())
            assert not stats['blocked'] and stats['frames']==3000,stats
            for counter in ('m68k_native','z80_native','sh2_master_native','sh2_slave_native'):assert stats[counter]>1000000,stats
            assert stats['sub68k_native']==0 and stats['pwm_nonzero']>50000,stats
            assert stats['sh2_cached_poll_instructions']>1000000,'Cached native blocks were not exercised'
            with wave.open(str(out/'last-audio.wav')) as audio:
                assert audio.getnchannels()==2 and audio.getframerate()==48000 and audio.getnframes()==480000
                samples=struct.unpack('<'+'h'*(audio.getnframes()*2),audio.readframes(audio.getnframes()))
            assert max(map(abs,samples))>512 and len(set(samples))>1024,'No varying original game audio'
            results[name]={'stats':stats,'frame_sha256':digest(out/'last-frame.ppm'),'audio_sha256':digest(out/'last-audio.wav')}
            print(name,json.dumps(results[name]),flush=True)
        assert results['idle']['frame_sha256']=='acdd93a8d62aa0997622a5d9e5819c7b56723dae91ece036ae025026a288446e','Unexpected first-fight rendering'
        assert results['idle']['stats']['sh2_state_sha256']=='9ca770f543b4f4b22f4b877a33cfe1e93558e93552099314d8c6f16075a9cc66','Unexpected first-fight CPU/device state'
        assert results['idle']['audio_sha256']=='a0b3b5c477ee05a1ce4b2b23badf0f2a0531b5463f74d7e79fac38786ceb2519','Unexpected original fight audio'
        assert results['move_attack']['frame_sha256']=='28b4b9421340286f858662d0aa98aab3c7fd1d3731a568da67d4fe605116e9e9','Unexpected movement/attack rendering'
        assert results['move_attack']['stats']['sh2_state_sha256']=='f9232b744dd71c169cdc7267b3a7bf4e8680d2af6a844351ffa8fad1da6c465f','Unexpected movement/attack CPU/device state'
        assert results['move_attack']['audio_sha256']=='02bce27f7178146676b6fcfcae379e8fa06131aebc36cebcf85745516ec57673','Unexpected movement/attack audio'
        assert results['idle']['frame_sha256']!=results['move_attack']['frame_sha256'],'Original video did not respond to gameplay input'
        assert results['idle']['audio_sha256']!=results['move_attack']['audio_sha256'],'Original audio did not respond to gameplay input'
        changed=out/'changed-vector.bin';data=bytearray(pathlib.Path(firmware['vector']['path']).read_bytes());data[-1]^=1;changed.write_bytes(data)
        negative_args=firmware_args.copy();negative_args[1]=str(changed)
        negative=subprocess.run(base+negative_args,capture_output=True,text=True,timeout=10)
        assert negative.returncode==1 and 'boot ROM hash differs' in negative.stderr,negative
        assert digest(rom)==ROM_SHA256 and pipeline.inspect_32x_firmware(args.firmware_dir)==firmware,'Original content changed'
        print(json.dumps({'results':results,'changed_firmware_rejected':True,'originals_unchanged':True}))

if __name__=='__main__':main()
