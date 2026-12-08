"""Reproducible CPU postprocessing ablations; existing predictions are read-only."""
from pathlib import Path
import argparse,json,time,hashlib,sys
import cv2,numpy as np,imageio_ffmpeg
from PIL import Image
ROOT=Path(__file__).resolve().parent;WS=ROOT.parent
EX=WS/'Data-Stylization-Expansion-20261130';OLD=WS/'Data-Stylization-Plan-20261125'
KEYS=['street_00','supermarkets_02','botanical_gardens_02','street_01','furniture_00','furniture_01','botanical_gardens_01','supermarkets_01','supermarkets_03','electorical_store_01']
VARIANTS=['baseline','base_flat','hard_flat','base_strong','base_weak','soft_flat','aligned_flat','aligned_weak','temporal_flat','aligned_temporal_flat','aligned_temporal_weak','aligned_temporal_soft']
BOUND=[15,23,31,39,47,55,56,71]
cv2.setNumThreads(4)
def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inputs(key):
    proj=OLD if key.startswith(('street','furniture')) else EX
    src=np.stack([np.asarray(Image.open(proj/'inputs'/key/'target'/f'{i:05d}.png').convert('RGB'))[112:400] for i in range(81)])
    return src,proj
def normal(x):x=x.astype(np.float32)/255*2-1;return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-6)
def blend(windows,starts):
    acc=np.zeros((81,288,512,3),np.float32);total=np.zeros(81,np.float32)
    ramp=np.sin((np.arange(8,dtype=np.float32)+1)/9*np.pi/2)**2
    for x,start in zip(windows,starts):
        w=np.ones(24,np.float32)
        if start>0:w[:8]=ramp
        if start+24<81:w[-8:]=ramp[::-1]
        acc[start:start+24]+=x*w[:,None,None,None];total[start:start+24]+=w
    return acc/total[:,None,None,None]
def align_windows(windows,starts):
    # Joint additive fit, global zero-mean gauge; all overlapping frame pairs.
    equations=[];rhs=[];pairs=[]
    for i,s in enumerate(starts):
        for j,t in enumerate(starts):
            if j<=i or t>=s+24:continue
            a=windows[i,t-s:24,::6,::6];b=windows[j,:s+24-t,::6,::6]
            delta=np.median((a-b).reshape(-1,3),axis=0)
            row=np.zeros(len(starts));row[i]=1;row[j]=-1
            equations.append(row);rhs.append(-delta);pairs.append({'i':i,'j':j,'median_difference':delta.tolist(),'before_mae':float(np.abs(a-b).mean())})
    equations.append(np.ones(len(starts)));rhs.append(np.zeros(3))
    for i in range(len(starts)):
        row=np.zeros(len(starts));row[i]=.2;equations.append(row);rhs.append(np.zeros(3))
    offsets=np.clip(np.linalg.lstsq(equations,rhs,rcond=None)[0],-.12,.12).astype(np.float32)
    out=np.clip(windows+offsets[:,None,None,None,:],0,1)
    for p in pairs:
        i,j=p['i'],p['j'];s,t=starts[i],starts[j]
        p['after_mae']=float(np.abs(out[i,t-s:24,::6,::6]-out[j,:s+24-t,::6,::6]).mean())
    return out,{'offsets':offsets.tolist(),'pairs':pairs,'fit':'joint robust median additive offsets, zero-mean gauge, L2 .2, clip +/-.12'}
def flows(rgb,key):
    path=ROOT/'cache'/key/'flow.npz';path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        z=np.load(path);return {k:z[k] for k in z.files}
    dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM);gray=[cv2.cvtColor(x,cv2.COLOR_RGB2GRAY) for x in rgb];fs=[];bs=[]
    for i in range(80):
        fs.append(dis.calc(gray[i],gray[i+1],None));bs.append(dis.calc(gray[i+1],gray[i],None))
    data={'fw':np.array(fs,dtype=np.float32),'bw':np.array(bs,dtype=np.float32)}
    np.savez_compressed(path,fw=data['fw'].astype(np.float16),bw=data['bw'].astype(np.float16))
    # Both first execution and re-runs use the same stored float16 precision.
    z=np.load(path);return {k:z[k] for k in z.files}
YY,XX=np.mgrid[:288,:512].astype(np.float32)
def warp(x,f):return cv2.remap(x.astype(np.float32),XX+f[...,0].astype(np.float32),YY+f[...,1].astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
def validity(f,b):
    f=f.astype(np.float32);mx=XX+f[...,0];my=YY+f[...,1]
    err=np.linalg.norm(f+warp(b,f),axis=-1)
    valid=(mx>=1)&(mx<511)&(my>=1)&(my<287)&(err<1.5)
    return valid,err
def temporal(colors,rgb,flow,alpha=.8):
    outputs=[];valids=[];mean_weights=[]
    # Forward and reverse recurrence reduces one-sided lag. Confidence uses source RGB only.
    for direction in [1,-1]:
        out=np.empty_like(colors);seq=range(81) if direction==1 else range(80,-1,-1)
        for j,i in enumerate(seq):
            if j==0:out[i]=colors[i];continue
            p=i-direction;k=min(i,p)
            f,b=(flow['bw'][k],flow['fw'][k]) if direction==1 else (flow['fw'][k],flow['bw'][k])
            valid,err=validity(f,b);photo=np.abs(rgb[i].astype(np.float32)/255-warp(rgb[p].astype(np.float32)/255,f)).mean(-1)
            w=alpha*valid*np.exp(-photo/.06)*np.clip(1-err/1.5,0,1)
            history=warp(out[p],f)
            # Reject gross attribute mismatch; avoids dragging a newly exposed different material.
            mismatch=np.abs(history-colors[i]).mean(-1)
            w*=np.clip((.25-mismatch)/.12,0,1)
            out[i]=colors[i]*(1-w[...,None])+history*w[...,None]
            mean_weights.append(float(w.mean()))
        outputs.append(out)
    return (outputs[0]+outputs[1])*.5,{'alpha':alpha,'photo_tau':.06,'fb_threshold':1.5,'mismatch_reject':.25,'weight_mean':float(np.mean(mean_weights)),'offline_bidirectional':True}
def quantize(x,palette,soft=False):
    output=np.empty_like(x)
    for i in range(len(x)):
        c=x[i].reshape(-1,3);o=np.empty_like(c)
        for s in range(0,len(c),8192):
            block=c[s:s+8192];d=((block[:,None]-palette[None])**2).sum(-1)
            if soft:
                ids=np.argpartition(d,3,axis=1)[:,:3];dd=np.take_along_axis(d,ids,axis=1)
                weights=np.exp(-(dd-dd.min(1,keepdims=True))/.01);weights/=weights.sum(1,keepdims=True)
                o[s:s+8192]=(palette[ids]*weights[...,None]).sum(1)
            else:o[s:s+8192]=palette[d.argmin(1)]
        output[i]=o.reshape(x[i].shape)
    return output
def render(colors,normals,shade=0):return np.rint(np.clip(colors*((1-shade)+shade*np.maximum(normals[...,2:3],0)),0,1)*255).astype(np.uint8)
def anchor_chroma(colors,rgb,amount):
    out=np.empty_like(colors)
    for i in range(81):
        guide=cv2.bilateralFilter(rgb[i].astype(np.float32)/255,7,.08,5)
        lab=cv2.cvtColor(colors[i],cv2.COLOR_RGB2LAB);source=cv2.cvtColor(guide,cv2.COLOR_RGB2LAB)
        lab[...,1:]=(1-amount)*lab[...,1:]+amount*source[...,1:]
        out[i]=np.clip(cv2.cvtColor(lab,cv2.COLOR_LAB2RGB),0,1)
    return out
def metrics(frames,rgb,base,flow):
    arr=frames.astype(np.float32)/255;rows=[];grads=[];edges=[];lab=[cv2.cvtColor(x,cv2.COLOR_RGB2LAB) for x in frames]
    for i in range(81):
        g=cv2.cvtColor(frames[i],cv2.COLOR_RGB2GRAY).astype(np.float32)/255
        gx=cv2.Sobel(g,cv2.CV_32F,1,0,ksize=3)/8;gy=cv2.Sobel(g,cv2.CV_32F,0,1,ksize=3)/8
        grad=np.hypot(gx,gy);grads.append(float(grad.mean()))
        source_edges=cv2.Canny(rgb[i],80,160)>0
        if source_edges.any():edges.append(float(grad[source_edges].mean()))
    for i in range(80):
        f,b=flow['fw'][i],flow['bw'][i];mask,_=validity(f,b)
        d=np.abs(arr[i]-warp(arr[i+1],f)).mean(-1)
        c=np.abs(lab[i].astype(np.float32)[...,1:]-warp(lab[i+1].astype(np.float32),f)[...,1:]).mean(-1)/255
        rows.append({'i':i,'valid':float(mask.mean()),'rgb':float(d[mask].mean()),'rgb_p95':float(np.quantile(d[mask],.95)),'chroma':float(c[mask].mean())})
    return {'warp':float(np.mean([r['rgb'] for r in rows])),'boundary':float(np.mean([rows[i]['rgb'] for i in BOUND])),'chroma':float(np.mean([r['chroma'] for r in rows])),'p95':float(np.mean([r['rgb_p95'] for r in rows])),'gradient':float(np.mean(grads)),'source_edge_gradient':float(np.mean(edges)),'contrast':float(np.mean(np.std(arr,axis=(1,2)))),'base_mae':float(np.abs(arr-base).mean()),'per_pair':rows}
def encode(frames,p):
    writer=imageio_ffmpeg.write_frames(str(p),(512,288),fps=16,codec='libx264',pix_fmt_in='rgb24',pix_fmt_out='yuv420p',quality=8,macro_block_size=2)
    writer.send(None)
    for f in frames:writer.send(f)
    writer.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--clips',nargs='+',default=KEYS[:3]);ap.add_argument('--variants',nargs='+',default=VARIANTS);a=ap.parse_args()
    for key in a.clips:
        start=time.time();path=ROOT/'inputs'/(key+'.npz');receipt=json.loads((ROOT/'inputs'/(key+'.json')).read_text());assert sha(path)==receipt['export_sha256']
        z=np.load(path);wc=z['basecolor'].astype(np.float32)/255;wn=normal(z['normal']);starts=z['starts'];palette=z['palette'];rgb,proj=inputs(key)
        c=blend(wc,starts);n=blend(wn,starts);n/=np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-6)
        aligned,aligninfo=align_windows(wc,starts);ca=blend(aligned,starts);del aligned,wc,wn
        flow=flows(rgb,key);results=ROOT/'runs'/key;results.mkdir(parents=True,exist_ok=True);dump(results/'alignment.json',aligninfo)
        temporal_cache={};allmetrics={}
        for variant in a.variants:
            out=results/variant;out.mkdir(exist_ok=True)
            if (out/'metrics.json').exists():allmetrics[variant]=json.loads((out/'metrics.json').read_text());continue
            t=time.time();color=ca if variant.startswith('aligned') else c;info={}
            if variant.startswith('anchor'):
                amount=.5 if '50' in variant else 1.
                color=anchor_chroma(c,rgb,amount);info={'source_chroma_amount':amount}
            if 'temporal' in variant:
                tag='aligned' if variant.startswith('aligned') else 'base'
                if variant.startswith('anchor'):tag=variant.split('_')[0]
                if 'strong' in variant:tag+='_strong'
                if tag not in temporal_cache:temporal_cache[tag]=temporal(color,rgb,flow,alpha=.95 if 'strong' in variant else .8)
                color,ti=temporal_cache[tag];info.update(ti)
            if variant in ['baseline','hard_flat']:color=quantize(color,palette)
            elif 'soft' in variant:color=quantize(color,palette,True)
            shade=.35 if variant in ['baseline','base_strong'] else .1 if 'weak' in variant else 0
            frames=render(color,n,shade);proc=time.time()-t
            np.savez_compressed(out/'frames.npz',frames=frames);encode(frames,out/'video.mp4')
            for i in [0,16,24,40,57,80]:Image.fromarray(frames[i]).save(out/f'frame{i:02}.jpg',quality=95)
            m=metrics(frames,rgb,c,flow);m.update(clip=key,variant=variant,postprocess_seconds=proc,source_sha256=receipt['export_sha256'],code_sha256=sha(Path(__file__)),temporal=info,shade=shade)
            if variant=='baseline':
                prev=EX/'runs'/f'IRsmooth_{key}_attempt001'/'frames' if proj==EX else next((OLD/'runs').glob(f'R004_IRblend_{key}_seed0_attempt*/frames'))
                original=np.stack([np.asarray(Image.open(prev/f'{i:05d}.png'))[112:400] for i in range(81)])
                m['baseline_reproduction_max_abs_uint8']=int(np.abs(frames.astype(np.int16)-original.astype(np.int16)).max())
            dump(out/'metrics.json',m);allmetrics[variant]=m
            print(json.dumps({'clip':key,'variant':variant,'warp':m['warp'],'chroma':m['chroma'],'boundary':m['boundary'],'gradient':m['gradient'],'seconds':time.time()-t}),flush=True)
        dump(results/'summary.json',allmetrics);print('CLIP_DONE',key,time.time()-start,flush=True)
if __name__=='__main__':main()
