"""Select generated stable keyframes at a memory-review checkpoint.

No source-video fallback, no future frames, no approval inferred from a score.
Indices are zero-based and follow the stable streaming decoder's file names.
"""
import argparse,hashlib,json
from pathlib import Path
import cv2,numpy as np

def select(frames_dir,camera_path,start,stable_count,output,anchor=None):
 if not 0<=start<stable_count:raise ValueError('Invalid stable-frame interval')
 cams=np.load(camera_path)['c2w_opengl']
 if stable_count>len(cams):raise ValueError('Stable frame count exceeds route')
 candidates=sorted(set(range(start,stable_count,8))|{stable_count-1})
 items=[]
 for frame in candidates:
  path=frames_dir/f'{frame:04d}.png'
  if not path.is_file():raise FileNotFoundError(f'Missing committed stable frame: {path}')
  im=cv2.imread(str(path))
  if im is None:raise ValueError(f'Unreadable frame: {path}')
  gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
  items.append({'frame':frame,'path':str(path.resolve()),
   'sharpness':float(cv2.Laplacian(gray,cv2.CV_64F).var()),
   'mean_luma':float(gray.mean()),'near_black_fraction':float((gray<3).mean()),
   'clipped_fraction':float((gray>252).mean()),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
 chosen=[]
 def novelty(frame):
  if not chosen:return 1.
  values=[]
  for other in chosen:
   p,q=cams[frame],cams[other['frame']]
   distance=np.linalg.norm(p[:3,3]-q[:3,3])
   angle=np.arccos(np.clip((np.trace(p[:3,:3].T@q[:3,:3])-1)/2,-1,1))
   values.append(float(distance+angle))
  return min(values)
 # Temporal coverage first; sharpness and camera diversity choose within bins.
 cuts=np.linspace(start,stable_count,5)
 for lo,hi in zip(cuts[:-1],cuts[1:]):
  pool=[x for x in items if lo<=x['frame']<hi and x['near_black_fraction']<.8]
  if not pool:continue
  scale=max(np.median([x['sharpness'] for x in pool]),1)
  best=max(pool,key=lambda x:min(x['sharpness']/scale,2)+min(novelty(x['frame']),2))
  chosen.append(best)
 latest=items[-1]
 if latest['frame'] not in [x['frame'] for x in chosen]:chosen.append(latest)
 remaining=[x for x in items if x['frame'] not in [y['frame'] for y in chosen] and x['near_black_fraction']<.8]
 if remaining:
  extra=max(remaining,key=lambda x:novelty(x['frame']))
  if novelty(extra['frame'])>.2 and len(chosen)<6:chosen.append(extra)
 chosen.sort(key=lambda x:x['frame'])
 anchor_record=None
 if anchor is not None:
  if not 0<=anchor<start:raise ValueError('Regression anchor must precede this interval')
  p=frames_dir/f'{anchor:04d}.png'
  anchor_record={'frame':anchor,'path':str(p.resolve()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 result={'status':'candidate_keyframes_pending_visual_review','stable_frame_count':stable_count,
  'source_max_frame':stable_count-1,'new_evidence_interval':[start,stable_count-1],
  'selection':chosen,'regression_anchor':anchor_record,'camera_file_sha256':hashlib.sha256(camera_path.read_bytes()).hexdigest(),
  'automatic_memory_promotion':False,'notes':'RGB/camera heuristics do not verify geometry, novel content or absence of hallucination. Reject bad evidence before modelling.'}
 output.parent.mkdir(parents=True,exist_ok=True)
 output.write_text(json.dumps(result,indent=2),encoding='utf-8')
 return result

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--frames-dir',type=Path,required=True);p.add_argument('--camera',type=Path,required=True)
 p.add_argument('--start',type=int,required=True);p.add_argument('--stable-count',type=int,required=True)
 p.add_argument('--output',type=Path,required=True);p.add_argument('--anchor',type=int)
 a=p.parse_args();r=select(a.frames_dir,a.camera,a.start,a.stable_count,a.output,a.anchor)
 print(json.dumps({'selected_frames':[x['frame'] for x in r['selection']],'status':r['status']}))
