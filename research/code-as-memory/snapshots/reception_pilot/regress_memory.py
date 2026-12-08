"""Quantify rendered regression; records a proposal but does not approve it."""
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np,json
R=Path('/path/to/experiments/Solar-CodeMemo-1377-SCNet1-20261208/reception/closed_loop');M=R/'memory_M1'
rows=[];sheet=Image.new('RGB',(1536,640),'white');d=ImageDraw.Draw(sheet)
for col,f in enumerate([0,64,112,128]):
    a=np.asarray(Image.open(R/'round_00/rgb'/f'{f:04d}.png').convert('RGB'),float);b=np.asarray(Image.open(M/'regression'/f'{f:04d}.png').convert('RGB'),float);err=np.abs(a-b);changed=np.max(err,axis=-1)>4
    rows.append(dict(frame=f,MAE_255=float(err.mean()),changed_fraction_gt4=float(changed.mean()),max_error=float(err.max())))
    for row,im in enumerate([a,b]):
        sheet.paste(Image.fromarray(im.astype('uint8')).resize((384,219)),(col*384,row*320+30));d.text((col*384+5,row*320+7),f'{"M0" if row==0 else "M1"} F{f}',fill='black')
    d.text((col*384+5,575),f'MAE={err.mean():.4f} changed={changed.mean():.4%}',fill='black')
sheet.save(M/'regression_comparison.jpg',quality=95)
first=rows[0];gate=dict(approved=False,metrics=rows,initial_view_numeric_pass=first['MAE_255']<1 and first['changed_fraction_gt4']<.01,new_view_material_change_detected=rows[-1]['changed_fraction_gt4']>.0001,reason='Requires visual review before commit.')
(M/'regression_gate_draft.json').write_text(json.dumps(gate,indent=2));print(json.dumps(gate,indent=2))
