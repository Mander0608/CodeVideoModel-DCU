"""Render only F128-256 after M1 has passed its regression gate."""
from pathlib import Path
import bpy,json,numpy as np
from mathutils import Matrix
R=Path('/path/to/experiments/Solar-CodeMemo-1377-SCNet1-20261208/reception');M=R/'closed_loop/memory_M1';S=R/'closed_loop/round_01'
gate=json.loads((M/'regression_gate.json').read_text());assert gate['approved'] is True
bpy.ops.wm.open_mainfile(filepath=str(M/'memory.blend'));sc=bpy.context.scene
for d in ['rgb','unknown_mask','logs']:(S/d).mkdir(parents=True,exist_ok=True)
for node in sc.node_tree.nodes:
    if node.type=='OUTPUT_FILE':node.base_path=str(S/'unknown_mask')
trajectory=json.loads((R/'inputs/trajectory.json').read_text())['frames']
for f in range(128,257):
    sc.camera.matrix_world=Matrix(trajectory[f]['c2w_opengl']);sc.frame_set(f);sc.render.filepath=str(S/'rgb'/f'{f:04d}.png');bpy.ops.render.render(write_still=True)
(S/'memory_dependency.json').write_text(json.dumps(dict(memory='M1',global_frames=[128,256],gate=gate),indent=2))
print('NEXT_PROXY_FROM_M1_COMPLETE',flush=True)
