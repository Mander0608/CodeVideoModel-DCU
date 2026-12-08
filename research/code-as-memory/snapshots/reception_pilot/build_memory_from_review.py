"""Commit reviewed object-local UV patches; no implicit promotion of generated images."""
from pathlib import Path
import bpy,json,hashlib,sys,numpy as np
from mathutils import Matrix
R=Path('/path/to/experiments/Solar-CodeMemo-1377-SCNet1-20261208/reception');loop=R/'closed_loop';source=loop/'round_00';M=loop/'memory_M1';review=json.loads((source/'evidence_review.json').read_text())
assert review['approved'] is True and review['source_round']==0
assert review['scope']=='reviewed_object_surfaces_only'
bpy.ops.wm.open_mainfile(filepath=str(source/'memory.blend'));sc=bpy.context.scene;trajectory=json.loads((R/'inputs/trajectory.json').read_text())['frames']
M.mkdir(exist_ok=True);(M/'regression').mkdir(exist_ok=True);(M/'assets').mkdir(exist_ok=True)
changes=[]
for patch in review['patches']:
    p=Path(patch['image']);assert hashlib.sha256(p.read_bytes()).hexdigest()==patch['sha256']
    assert patch['frame']<=128 and patch['initial_visibility']<.4
    o=bpy.data.objects[patch['object']];poly=o.data.polygons[patch['face']];assert len(poly.loop_indices)==4
    m=bpy.data.materials.new('M1_'+patch['object']+'_face_'+str(patch['face']));m.use_nodes=True;n=m.node_tree.nodes;n.clear();l=m.node_tree.links
    tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(p),check_existing=True);tex.image.pack();tex.extension='EXTEND'
    emit=n.new('ShaderNodeEmission');l.new(tex.outputs['Color'],emit.inputs['Color']);out=n.new('ShaderNodeOutputMaterial');l.new(emit.outputs[0],out.inputs['Surface'])
    # The surface-local image includes observed illumination, not a recovered relightable BRDF.
    m['evidence']=json.dumps(patch);m['representation']='Object-local UV patch on a real solid face; other faces retain their complete materials.'
    o.data.materials.append(m);poly.material_index=len(o.data.materials)-1
    for i,uv in zip(poly.loop_indices,[(0,0),(1,0),(1,1),(0,1)]):o.data.uv_layers.active.data[i].uv=uv
    changes.append(dict(object=o.name,face=poly.index,evidence_frame=patch['frame'],material=m.name))
# Geometry edits are explicit evidence-backed operations; an empty list means geometry was reviewed and retained.
for op in review.get('geometry_operations',[]):
    if op['kind']=='bevel':
        assert 0<op['width']<=.03
        o=bpy.data.objects[op['object']];b=o.modifiers.new('reviewed_edge_rounding','BEVEL');b.width=op['width'];b.segments=3
    elif op['kind']=='add_side_plinth':
        parent=bpy.data.objects[op['object']];face=parent.data.polygons[op['face']];v=np.array([parent.matrix_world@parent.data.vertices[i].co for i in face.vertices])
        cfg=json.loads((R/'scene_v002_surfacefix/config.json').read_text());up=np.array(cfg['up']);normal=np.cross(v[1]-v[0],v[2]-v[0]);normal/=np.linalg.norm(normal)
        center=np.mean([parent.matrix_world@v.co for v in parent.data.vertices],axis=0)
        if normal@(v.mean(0)-center)<0:normal=-normal
        assert 0<op['height']<=.12 and 0<op['depth']<=.03
        q=[v[0]+normal*.003+up*.01,v[1]+normal*.003+up*.01,v[1]+normal*.003+up*(.01+op['height']),v[0]+normal*.003+up*(.01+op['height'])]
        verts=q+[p+normal*op['depth'] for p in q];me=bpy.data.meshes.new(op['name']);me.from_pydata(verts,[],[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]);me.update()
        o=bpy.data.objects.new(op['name'],me);sc.collection.objects.link(o);me.materials.append(bpy.data.materials['pale trim']);o['generated_evidence']=json.dumps(op);o['geometry_confidence']='Single-view scale prior, repeated visual support at two generated frames.'
    else:raise ValueError(op['kind'])
    changes.append(op)
for node in sc.node_tree.nodes:
    if node.type=='OUTPUT_FILE':node.base_path=str(M/'regression'/'unknown_mask')
sc['code_memory_version']='M1';sc['evidence_review_sha256']=hashlib.sha256((source/'evidence_review.json').read_bytes()).hexdigest();sc['code_memory_changes']=json.dumps(changes)
sc.camera.matrix_world=Matrix(trajectory[0]['c2w_opengl']);sc.frame_set(0);bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(M/'memory.blend'))
(M/'changes.json').write_text(json.dumps(dict(review=review,changes=changes,geometry_changed=bool(review.get('geometry_operations'))),indent=2))
for f in [0,64,112,128]:
    sc.camera.matrix_world=Matrix(trajectory[f]['c2w_opengl']);sc.frame_set(f);sc.render.filepath=str(M/'regression'/f'{f:04d}.png');bpy.ops.render.render(write_still=True)
print('M1_REQUIRES_REGRESSION_REVIEW',json.dumps(changes),flush=True)
