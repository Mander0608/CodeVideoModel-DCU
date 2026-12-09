"""Read-only remote audit: no model load, no GPU work, no inference rerun."""
from pathlib import Path
import json,hashlib,zipfile,math,re,datetime,importlib.util,argparse
import numpy as np

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--model',type=Path,required=True,help='Installed L3G-World source directory')
parser.add_argument('--runs',type=Path,required=True,help='Parent directory containing the three completed case runs')
args=parser.parse_args()
MODEL=args.model
RUNS=args.runs
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def arrays(p):
    out=[]
    with zipfile.ZipFile(p) as z:
        for entry in z.infolist():
            with z.open(entry) as f:
                version=np.lib.format.read_magic(f)
                shape,fortran,dtype=np.lib.format._read_array_header(f,version)
            out.append(dict(name=entry.filename,shape=list(shape),dtype=str(dtype),array_bytes=math.prod(shape)*dtype.itemsize,zip_member_bytes=entry.compress_size))
    return out
source_names=['scripts/generate.py','l3g_world/src/l3g_gen/history.py','l3g_world/src/l3g_gen/model.py','l3g_world/src/l3g_mem/runtime.py','l3g_world/src/l3g_mem/components/update/causal_memory.py','l3g_world/src/l3g_mem/components/update/refinement.py','l3g_world/src/l3g_mem/components/update/retrieval.py','l3g_world/src/l3g_mem/components/latent/lifting.py']
report=dict(audited_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),units='MiB=1048576 bytes; logical file bytes, not filesystem allocated blocks',source_hashes={x:sha(MODEL/x) for x in source_names},cases=[])
assert report['source_hashes']['scripts/generate.py']=='cfe2cc3356d44bca0e995d67b0ae7be36c65b6a8fc1c9ff36a339cd7b81104c9'
for case in ['case_0119','case_0178','case_0339']:
    run=RUNS/case;out=run/'output';snapshots=[]
    for p in sorted((out/'memory').glob('*.npz')):
        a=arrays(p)
        snapshots.append(dict(frame=int(p.stem),filename=p.name,bytes=p.stat().st_size,arrays=a,array_bytes=sum(x['array_bytes'] for x in a),sha256=sha(p)))
    assert len(snapshots)==18 and snapshots[-1]['frame']==1360
    status=json.loads((run/'status.json').read_text())
    log=(run/'inference.log').read_text(errors='replace')
    peaks=re.findall(r'"peak_gpu_allocated_gib"\s*:\s*([0-9.]+)',log)
    auxiliary=[dict(file=n,bytes=(out/n).stat().st_size,sha256=sha(out/n)) for n in ['input.png','cameras.npz','prompt.txt']]
    report['cases'].append(dict(case=case,completed_chunks=status['completed_chunks'],gaussians=status['gaussians'],
       snapshots=snapshots,archive_bytes=sum(x['bytes'] for x in snapshots),final_snapshot_bytes=snapshots[-1]['bytes'],
       final_array_bytes=snapshots[-1]['array_bytes'],input_files=auxiliary,input_file_bytes=sum(x['bytes'] for x in auxiliary),
       output_video_bytes=(out/'generated.mp4').stat().st_size,
       process_peak_gpu_allocated_gib=float(peaks[-1]) if peaks else None))

# Reconstruct only the history container on CPU using the exact installed function.
# Values are synthetic; shapes, FP32 dtype and number of calls follow the completed run.
import torch
torch.set_num_threads(1)
spec=importlib.util.spec_from_file_location('audit_history',MODEL/'l3g_world/src/l3g_gen/history.py')
history_mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(history_mod)
with np.load(RUNS/'case_0178/output/cameras.npz',allow_pickle=False) as z:
    poses=z['c2w_metric'] if 'c2w_metric' in z.files else z['c2w'];K=z['K']
history={};curve=[]
for chunk in range(17):
    generated=torch.zeros((16,21,60,104),dtype=torch.float32)
    history_mod.record_history(history,poses,K,chunk,generated)
    storages={}
    for v in history.values():
        s=v['latent'].untyped_storage();storages[s.data_ptr()]=s.nbytes()
    logical=sum(v['latent'].numel()*v['latent'].element_size() for v in history.values())
    metadata=sum(v['pose'].nbytes+v['K'].nbytes for v in history.values())
    curve.append(dict(chunk=chunk+1,frame=(chunk+1)*80,entries=len(history),logical_latent_bytes=logical,unique_backing_storage_bytes=sum(storages.values()),metadata_array_bytes=metadata))
report['history_reconstruction']=dict(kind='CPU reconstruction from installed source with synthetic FP32 values; not live process measurement',latent_shape_per_frame=[16,60,104],dtype='float32',curve=curve,final=curve[-1],notes=['Each frame is a view retaining its chunk backing storage. Deduplicated storage counts 17 chunks of 21 latent frames, while dictionary has 341 unique frame keys.','Excludes Python object overhead, allocator overhead, first-frame latent, boundary anchor, text context and other temporary or persistent tensors.','Gaussian memory save() exports only gaussians and vae_features; it omits temporal KV, parent indices and learned parent-token state.'])
print(json.dumps(report,indent=2))
