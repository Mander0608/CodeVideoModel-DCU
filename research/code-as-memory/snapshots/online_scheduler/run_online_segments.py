"""Render one committed memory version per segment; never reuse stale memory silently."""
from pathlib import Path
import os,json,time,hashlib,subprocess,fcntl,traceback
R=Path(__file__).resolve().parent
lock=(R/'pipeline.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
cfg=json.loads((R/'run_config.json').read_text());devices=cfg['physical_devices']
assert devices==[0,1,2,4] and cfg['window']==2
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def status(state,**kw):
    value=dict(state=state,time_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),**kw)
    tmp=R/'status.tmp';tmp.write_text(json.dumps(value,indent=2));tmp.replace(R/'status.json');print(json.dumps(value),flush=True)
def idle():
    raw=subprocess.check_output(['rocm-smi','--showuse','--showmeminfo','vram','--json'],text=True)
    state=json.loads(raw[raw.index('{'):])
    return all(int(state[f'card{i}']['vram Total Used Memory (MiB)'])<500 and float(state[f'card{i}']['HCU use (%)'])==0 for i in devices),state
try:
    for seg in cfg['segments']:
        i=seg['index'];handoff=R/f'handoff_{i:03d}.json';out=R/'outputs'/f'segment_{i:03d}.mp4';done=Path(str(out)+'.run.json')
        if done.exists() and json.loads(done.read_text()).get('completed'):continue
        if not handoff.exists():
            status('AWAITING_CODE_MEMORY_UPDATE',next_segment=i,completed_frames=seg['start_frame_zero_based']+1,
                   required='Review generated frames; update Blender code and evidence; render and validate next proxy; write handoff last.')
        deadline=time.monotonic()+86400
        while not handoff.exists():
            if (R/'STOP').exists():raise RuntimeError('Stopped before next segment')
            if time.monotonic()>deadline:raise TimeoutError('No new memory version within 24 hours')
            time.sleep(20)
        m=json.loads(handoff.read_text());assert m['memory_version']==i and m['segment']==i
        assert m['proxy_reviewed'] and m['geometry_reviewed']
        for name,h in m['sha256'].items():assert digest(R/name)==h,name
        if i:
            prev=R/'outputs'/f'segment_{i-1:03d}.mp4'
            assert m['source_generated_video_sha256']==digest(prev)
            assert m['source_generated_frames'] and m['code_changes'], 'Real generated observation and documented code update required'
            prev_m=json.loads((R/f'handoff_{i-1:03d}.json').read_text())
            assert m['memory_code_sha256']!=prev_m['memory_code_sha256'], 'No fixed-scene continuation'
        status('WAITING_FOR_DEVICES',segment=i,devices=devices)
        deadline=time.monotonic()+14400
        while True:
            ok,state=idle()
            if ok:break
            if time.monotonic()>deadline:raise TimeoutError('Assigned cards busy for four hours; other jobs untouched')
            time.sleep(30)
        (R/f'preflight_{i:03d}.json').write_text(json.dumps(state,indent=2))
        env=os.environ.copy();env['HIP_VISIBLE_DEVICES']=','.join(map(str,devices))
        for k in ['CUDA_VISIBLE_DEVICES','ROCR_VISIBLE_DEVICES','GPU_DEVICE_ORDINAL']:env.pop(k,None)
        out.parent.mkdir(exist_ok=True)
        cmd=['python','-u',str(R/'render_long.py'),'--causal','--window','2','--frames',str(seg['encoded_frames']),
             '--seed',str(cfg['seed']),'--structure',str(R/m['structure']),'--first',str(R/m['first']),
             '--prompt',str(R/m['prompt']),'--out',str(out)]
        status('RUNNING',segment=i,devices=devices,window=2,memory_version=i,command=cmd)
        with (R/f'segment_{i:03d}.log').open('w') as log:
            result=subprocess.run(cmd,cwd=R,env=env,stdout=log,stderr=subprocess.STDOUT)
        (R/f'segment_{i:03d}.exitcode').write_text(str(result.returncode))
        if result.returncode:raise RuntimeError(f'Segment {i} exited {result.returncode}')
        audit=json.loads(Path(str(out)+'.causal.json').read_text())
        assert audit['completed'] and audit['window']==2 and audit['cache_eviction_checks_passed']
        assert all(len(c['history_chunks'])<=1 for c in audit['chunks'])
        status('SEGMENT_COMPLETE',segment=i,output_sha256=digest(out),next_step='Review and update code memory')
    status('SEGMENTS_COMPLETE_ASSEMBLY_PENDING',target_frames=7681)
except Exception:
    status('FAILED',error=traceback.format_exc());raise
