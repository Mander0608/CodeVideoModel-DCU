"""Offline strict-gate temporal stabilization; exact round-5 output reproduction."""
import argparse,time,json
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from experiment import blend,encode,flows,validity,warp

def stabilize(base,rgb,flow,alpha=.9):
    passes=[];weights=[]
    for direction in [1,-1]:
        res=np.empty_like(base)
        for step,i in enumerate(range(len(base)) if direction==1 else range(len(base)-1,-1,-1)):
            if step==0:res[i]=base[i];continue
            p=i-direction;k=min(i,p)
            f,b=(flow['bw'][k],flow['fw'][k]) if direction==1 else (flow['fw'][k],flow['bw'][k])
            valid,err=validity(f,b)
            photo=np.abs(rgb[i].astype(np.float32)/255-warp(rgb[p].astype(np.float32)/255,f)).mean(-1)
            hist=warp(res[p],f);delta=np.abs(hist-base[i]).mean(-1)
            w=alpha*(valid&(err<.75)&(photo<.06))*np.clip((.20-delta)/.10,0,1)
            res[i]=base[i]*(1-w[...,None])+hist*w[...,None];weights.append(float(w.mean()))
        passes.append(res)
    return np.rint(np.clip((passes[0]+passes[1])*.5,0,1)*255).astype(np.uint8),float(np.mean(weights))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--attributes',required=True)
    ap.add_argument('--rgb-dir',required=True)
    ap.add_argument('--output',required=True)
    ap.add_argument('--alpha',type=float,choices=[.9,.97],default=.9)
    a=ap.parse_args();cv2.setNumThreads(4)
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False);t=time.time()
    z=np.load(a.attributes)
    # Round 5 starts with saved uint8 base_flat. Preserve that quantization for reproduction.
    base=np.rint(np.clip(blend(z['basecolor'].astype(np.float32)/255,z['starts']),0,1)*255).astype(np.uint8).astype(np.float32)/255
    rgb=[]
    for i in range(len(base)):
        x=np.asarray(Image.open(Path(a.rgb_dir)/f'{i:05d}.png').convert('RGB'))
        rgb.append(x[112:400] if x.shape[0]==512 else x)
    rgb=np.stack(rgb);assert rgb.shape==base.shape
    loadtime=time.time()-t;ft=time.time();flow=flows(rgb,'benchmark_'+out.name);flowtime=time.time()-ft
    pt=time.time();frames,mw=stabilize(base,rgb,flow,a.alpha);posttime=time.time()-pt
    et=time.time();np.savez_compressed(out/'frames.npz',frames=frames);encode(frames,out/'video.mp4');exporttime=time.time()-et
    receipt={'method':'long90' if a.alpha==.9 else 'long97','frames':len(base),'size':[512,288],'load_seconds':loadtime,'flow_seconds':flowtime,'postprocess_seconds':posttime,'export_seconds':exporttime,'total_seconds':time.time()-t,'config':{'alpha':a.alpha,'fb_threshold':.75,'photo_threshold':.06,'attribute_delta_reject':.20,'mean_weight':mw},'note':'CPU 4 threads; offline, uses future frames; excludes original IR inference/download. Fixed input export format.'}
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');print(json.dumps(receipt),flush=True)

if __name__=='__main__':main()
