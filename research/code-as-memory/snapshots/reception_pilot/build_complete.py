"""Complete object geometry and extend local materials, retaining the approved cameras."""
from pathlib import Path
import bpy,sys,json,math,time
import numpy as np
from mathutils import Vector,Matrix
args=sys.argv[sys.argv.index('--')+1:];name=args[0];mode=args[1] if len(args)>1 else 'preview'
R=Path('/path/to/experiments/Solar-CodeMemo-1377-SCNet1-20261208')/name;S=R/'scene_v001_complete'
c=json.loads((S/'config.json').read_text());K=np.array(c['K']);Ks=np.array(c['source_K']);up=np.array(c['up']);height=1.65
traj=json.loads((R/'inputs/trajectory.json').read_text())['frames']
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
sc.render.engine='BLENDER_EEVEE_NEXT';sc.eevee.taa_render_samples=24
sc.render.resolution_x=1344;sc.render.resolution_y=768;sc.render.resolution_percentage=100;sc.render.pixel_aspect_y=K[0,0]/K[1,1]
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.fps=24
sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.render.film_transparent=False
sc.world=bpy.data.worlds.new('continuous_environment');sc.world.use_nodes=True
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.42,.65,.90,1) if name=='picnic' else (.65,.65,.61,1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.6
right=np.array([1.,0,0]);right-=up*(right@up);right/=np.linalg.norm(right);forward=np.cross(right,up)
if forward[2]<0:forward=-forward
def local(p):return np.array([p@right,p@forward,p@up+height])
def world(x,y,z=0):return right*x+forward*y+up*(z-height)
def ray(u,v):
    xd=(u-Ks[0,2])/Ks[0,0];yd=(v-Ks[1,2])/Ks[1,1];x,y=xd,yd;k1,k2,p1,p2=c['distortion']
    for _ in range(15):
        r=x*x+y*y;rad=1+k1*r+k2*r*r;x,y=(xd-2*p1*x*y-p2*(r+2*x*x))/rad,(yd-p1*(r+2*y*y)-2*p2*x*y)/rad
    return np.array([x,y,1.])
def plane(u,v,h=0):
    r=ray(u,v);return r*(-(height-h)/(r@up))
def srgb(v):return v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4
def material(label,color,texture=None,rough=.75,emission=.55):
    m=bpy.data.materials.new(label);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;b=n.get('Principled BSDF')
    rgb=tuple(srgb(v) for v in color)+(1,);b.inputs['Base Color'].default_value=rgb;b.inputs['Roughness'].default_value=rough
    b.inputs['Emission Color'].default_value=rgb;b.inputs['Emission Strength'].default_value=emission
    if texture:
        t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(S/'assets'/texture),check_existing=True);t.extension='REPEAT'
        l.new(t.outputs['Color'],b.inputs['Base Color']);l.new(t.outputs['Color'],b.inputs['Emission Color'])
    return m
wall=material('painted plaster, every surface',(.73,.73,.70));cream=material('counter and pillar paint',(.80,.79,.74));white=material('pale trim',(.83,.82,.77));dark=material('charcoal',(.16,.17,.17));metal=material('pale tubular metal',(.82,.80,.71),rough=.4)
objects=[]
def mesh(label,verts,faces,mat,uvscale=(1,1)):
    me=bpy.data.meshes.new(label);me.from_pydata([tuple(v) for v in verts],[],faces);me.update();o=bpy.data.objects.new(label,me);sc.collection.objects.link(o);me.materials.append(mat)
    uv=me.uv_layers.new()
    for poly in me.polygons:
        for j,i in enumerate(poly.loop_indices):uv.data[i].uv=[(0,0),(uvscale[0],0),(uvscale[0],uvscale[1]),(0,uvscale[1])][j%4]
    o['geometry_status']='Complete semantic object; unobserved dimensions and surfaces are explicit construction hypotheses.';o['material_rule']='All faces have object-local material; no gray projection fallback.';o.pass_index=len(objects)+1;objects.append(o);return o
def solid(label,quad,thickness,mat,uvscale=(1,1)):
    q=[np.array(p) for p in quad];v=q+[p+np.array(thickness) for p in q]
    return mesh(label,v,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],mat,uvscale)
def box(label,x0,y0,x1,y1,z0,z1,mat):
    return solid(label,[world(x0,y0,z1),world(x1,y0,z1),world(x1,y1,z1),world(x0,y1,z1)],up*(z0-z1),mat)
def rod(label,a,b,r,mat):
    a,b=Vector(a),Vector(b);bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=r,depth=(b-a).length,location=(a+b)/2);o=bpy.context.object;o.name=label;o.rotation_mode='QUATERNION';o.rotation_quaternion=(b-a).to_track_quat('Z','Y');o.data.materials.append(mat);o.pass_index=len(objects)+1;objects.append(o)
    for p in o.data.polygons:p.use_smooth=True
    return o
def light(label,position,energy,size):
    d=bpy.data.lights.new(label,'AREA');d.energy=energy;d.shape='DISK';d.size=size;o=bpy.data.objects.new(label,d);sc.collection.objects.link(o);o.location=position;o.rotation_euler=Vector(-up).to_track_quat('-Z','Y').to_euler()
if name=='reception':
    floor=material('terrazzo continuous surface',(.65,.61,.49),'terrazzo.png',rough=.5,emission=.45)
    brown=material('burgundy floor band',(.36,.23,.19),rough=.43);tan=material('ochre floor band',(.55,.42,.31),rough=.55)
    box('continuous_floor',-14,-14,18,18,-.15,0,floor)
    # Floor stripes are physical surface regions and continue beyond the original field of view.
    box('burgundy_walkway',-5,-2,12,4,.001,.006,brown);box('ochre_walkway',-5,-1.1,12,.1,.007,.009,tan)
    box('reception_floor_inset',-2.5,2.3,3.3,7.8,.01,.014,floor)
    box('back_wall',-2.5,8.0,3.0,8.18,0,4.3,wall)
    box('right_far_wall',3.0,10.0,14,10.18,0,4.3,wall)
    box('wall_step_connector',2.85,8,3.02,10.18,0,4.3,wall)
    box('left_wall',-2.7,-5,-2.5,8.18,0,4.3,wall)
    box('right_room_boundary',14,-5,14.2,10.18,0,4.3,wall)
    box('continuous_ceiling',-2.7,-5,14.2,10.18,4.3,4.44,material('ceiling',(.81,.81,.77),emission=.8))
    for y in [0,2,4,6,8]:box('ceiling_tile_seam_'+str(y),-2.5,y,14,y+.018,4.28,4.30,white)
    # Grounded closed column, extending through the counter area to the ceiling.
    p0=local(ray(654,215)*5.2);p1=local(ray(782,199)*5.2)
    box('complete_pillar',p0[0],p0[1],p1[0],max(p0[1],p1[1])+.85,0,4.3,cream)
    # Counter: three-point curved front approximated by two closed cabinet modules.
    bottoms=[plane(u,v) for u,v in [(427,407),(654,397),(763,373)]]
    tops=[b+up*1.15 for b in bottoms]
    cabinets=[]
    for j in range(2):
        cabinets.append(solid('counter_cabinet_'+str(j),[bottoms[j],bottoms[j+1],tops[j+1],tops[j]],forward*.8,cream))
        solid('counter_worktop_'+str(j),[tops[j]-forward*.05,tops[j+1]-forward*.05,tops[j+1]+forward*.85,tops[j]+forward*.85],up*.065,white)
        solid('counter_plinth_'+str(j),[bottoms[j]-forward*.016,bottoms[j+1]-forward*.016,bottoms[j+1]+up*.08-forward*.016,bottoms[j]+up*.08-forward*.016],forward*.02,white)
    # Original-image detail patches are attached to individual surfaces, never whole-frame cards.
    ref=bpy.data.images.load(str(S/'assets/reference.png'));ref.pack()
    def detail(label,pixels,points,backmat):
        m=material(label+'_detail',(.7,.7,.7),emission=.85);n=m.node_tree.nodes;l=m.node_tree.links;t=n.new('ShaderNodeTexImage');t.image=ref;b=n.get('Principled BSDF');l.new(t.outputs['Color'],b.inputs['Base Color']);l.new(t.outputs['Color'],b.inputs['Emission Color'])
        q=np.asarray(points);normal=np.cross(q[1]-q[0],q[2]-q[0]);normal/=np.linalg.norm(normal)
        if normal@(-q.mean(axis=0))<0:normal=-normal
        o=solid(label,points,-normal*.035,backmat);o.data.materials.append(m);o.data.polygons[0].material_index=1
        for loop,(u,v) in zip(o.data.polygons[0].loop_indices,pixels):
            q=ray(u,v);uu=(q[0]*K[0,0]+K[0,2])/1344;vv=1-(q[1]*K[1,1]+K[1,2])/768;o.data.uv_layers.active.data[loop].uv=(uu,vv)
        return o
    # Preserve the observed cabinet face as an object-local texture, while sides/back stay fully painted.
    for j,o in enumerate(cabinets):
        botpixels=[(427,407),(654,397),(763,373)];toppixels=[(416,220),(655,218),(781,202)]
        m=material('counter_front_texture_'+str(j),(.78,.77,.73),emission=.6);n=m.node_tree.nodes;l=m.node_tree.links;t=n.new('ShaderNodeTexImage');t.image=ref;b=n.get('Principled BSDF');l.new(t.outputs['Color'],b.inputs['Base Color']);l.new(t.outputs['Color'],b.inputs['Emission Color'])
        o.data.materials.append(m);o.data.polygons[0].material_index=1
        for loop,(u,v) in zip(o.data.polygons[0].loop_indices,[botpixels[j],botpixels[j+1],toppixels[j+1],toppixels[j]]):
            q=ray(u,v);o.data.uv_layers.active.data[loop].uv=((q[0]*K[0,0]+K[0,2])/1344,1-(q[1]*K[1,1]+K[1,2])/768)
    # Attach notices/door to the actual full left-wall plane.
    for label,pixels,mat in [('door',[(278,30),(305,42),(326,288),(306,324)],dark),('noticeboards',[(170,29),(256,50),(269,211),(189,251)],dark)]:
        if label=='door':
            pts=[world(-2.465,6.6,2.5),world(-2.465,7.7,2.5),world(-2.465,7.7,.03),world(-2.465,6.6,.03)]
            box('door_jamb_near',-2.44,6.55,-2.39,6.61,0,2.56,white)
            box('door_jamb_far',-2.44,7.69,-2.39,7.75,0,2.56,white)
            box('door_lintel',-2.44,6.55,-2.39,7.75,2.5,2.56,white)
        else:
            # Keep the noticeboard and the complete doorway as separate attached objects.
            pts=[world(-2.465,4.5,2.7),world(-2.465,6.25,2.7),world(-2.465,6.25,.95),world(-2.465,4.5,.95)]
        detail(label,pixels,pts,mat)
    for label,pixels,depth,mat in [('wall_clock',[(534,60),(573,60),(573,103),(534,103)],7.9,white),('counter_screen',[(503,161),(553,161),(559,207),(505,209)],5.05,dark),('counter_brochures',[(466,157),(508,157),(512,216),(465,216)],4.65,white),('counter_stand',[(605,134),(654,137),(655,206),(603,208)],5.15,cream),('pillar_notice',[(675,88),(763,97),(756,187),(665,191)],5.18,cream),('far_poster',[(893,36),(960,37),(960,266),(872,258)],9.8,white)]:
        if label in ['wall_clock','far_poster','pillar_notice']:
            plane_depth={'wall_clock':7.97,'far_poster':9.97,'pillar_notice':p0[1]-.018}[label]
            pts=[ray(u,v)*(plane_depth/(ray(u,v)@forward)) for u,v in pixels]
        else:pts=[ray(u,v)*depth for u,v in pixels]
        detail(label,pixels,pts,mat)
    yellow=material('yellow sign plastic',(.85,.72,.04));q=[plane(145,535),plane(227,535)];h=.6
    detail('caution_sign',[(130,411),(189,402),(227,540),(144,540)],[q[0]+up*h,q[1]+up*h,q[1],q[0]],yellow)
    solid('caution_sign_rear_leg',[q[0]+up*h,q[1]+up*h,q[1]+forward*.3,q[0]+forward*.3],forward*.025,yellow)
    light('room_softbox',world(2,3,4.1),180,8);light('room_fill',world(9,6,4.1),120,7)
else:
    grass=material('continuous_grass',(.36,.42,.22),'grass.png',rough=1,emission=.65)
    mesh('continuous_lawn',[world(-45,-45),world(45,-45),world(45,45),world(-45,45)],[(0,1,2,3)],grass,(45,45))
    wood=[material('weathered_wood_'+str(i),(.48,.46,.40),f'wood{i}.png',rough=.88,emission=.65) for i in range(3)]
    corners=[plane(u,v,.79) for u,v in [(248,208),(539,214),(518,35),(401,32)]]
    across=(corners[1]-corners[0]);length=(corners[3]-corners[0]);origin=corners[0]
    # Table is one shared rectangular construction, not independent depth-warped panels.
    for i in range(3):
        l=i/3+.008;r=(i+1)/3-.008
        solid('table_plank_'+str(i),[origin+across*l,origin+across*r,origin+across*r+length,origin+across*l+length],-up*.055,wood[i])
    for i,(l,r) in enumerate([(-.34,-.10),(1.10,1.34)]):
        q=[origin+across*l-up*.36,origin+across*r-up*.36,origin+across*r+length-up*.36,origin+across*l+length-up*.36]
        solid('bench_'+str(i),q,-up*.055,wood[i])
    for end,t in enumerate([.10,.9]):
        center=origin+across*.5+length*t
        for side in [-1,1]:
            top=center+across*(side*.40)-up*.04;foot=center+across*(side*.12)-up*.77
            rod(f'support_diagonal_{end}_{side}',top,foot,.025,metal)
            elbow=center+across*(side*.83)-up*.70
            rod(f'ground_rail_{end}_{side}',foot,elbow,.025,metal)
            rod(f'bench_support_{end}_{side}',elbow,center+across*(side*.73)-up*.38,.025,metal)
        rod('crossrail_'+str(end),center-across*.77-up*.36,center+across*.77-up*.36,.026,metal)
    bark=material('continuous_bark',(.46,.44,.37),'bark.png',rough=.95,emission=.6)
    bn=bark.node_tree.nodes;bl=bark.node_tree.links;tc=bn.new('ShaderNodeTexCoord');mapping=bn.new('ShaderNodeVectorMath');mapping.operation='MULTIPLY';mapping.inputs[1].default_value=(3,5,1);bl.new(tc.outputs['UV'],mapping.inputs[0]);bl.new(mapping.outputs[0],next(n for n in bn if n.type=='TEX_IMAGE').inputs['Vector'])
    treebase=plane(698,185);rod('complete_tree_trunk',treebase,treebase+up*8,.30,bark)
    # Visible grass/path and tree extend as scene objects; no new furniture or buildings are invented.
    path=material('asphalt_path',(.39,.41,.42),rough=.9,emission=.65)
    box('paved_path',-45,10,45,14,.008,.015,path)
    leaf=material('tree_foliage',(.21,.32,.12),rough=1,emission=.65)
    for i in range(9):
        angle=i*2.399;center=treebase+up*(6+.4*math.sin(i))+right*(1.5*math.cos(angle))+forward*(1.5*math.sin(angle))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=2,location=center);o=bpy.context.object;o.name='tree_crown_'+str(i);o.scale=(1.3,1,1.1);o.data.materials.append(leaf);objects.append(o)
    light('overcast_daylight',world(-4,2,12),800,15)
cd=bpy.data.cameras.new('camera');cd.sensor_fit='HORIZONTAL';cd.sensor_width=36;cd.lens=K[0,0]*36/1344
cd.shift_x=(672-K[0,2])/1344;cd.shift_y=(K[1,2]-384)*(K[0,0]/K[1,1])/1344;cd.clip_start=.03;cd.clip_end=200
cam=bpy.data.objects.new('camera',cd);sc.collection.objects.link(cam);sc.camera=cam
def pose(i):cam.matrix_world=Matrix(traj[i]['c2w_opengl']);bpy.context.view_layer.update()
pose(0)
deps=bpy.context.evaluated_depsgraph_get();hits=[]
for i,row in enumerate(traj[:345]):
    for direction in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]:
        hit,_,_,_,o,_=sc.ray_cast(deps,Vector(np.array(row['c2w_opengl'])[:3,3]),Vector(direction),distance=.08)
        if hit:hits.append(dict(frame=i,object=o.name))
(S/'geometry_check.json').write_text(json.dumps(dict(first_segment_frames=345,camera_point_clearance_hits=hits,scope='Hypothetical geometry only; six-axis point-clearance .08 SfM.',route_unchanged=True,object_count=len(objects)),indent=2))
sc['memory_version']='v001_complete';sc['materials']='Full object-local materials, no per-view gray visibility fallback';sc['geometry_scope']=c['revision']
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(S/'memory.blend'))
(S/'objects.json').write_text(json.dumps([dict(name=o.name,vertices=len(o.data.vertices)) for o in objects if o.type=='MESH'],indent=2))
selected=range(345) if mode=='all' else [0,86,172,258,344]
for f in selected:
    pose(f);sc.frame_set(f);sc.render.filepath=str(S/'proxy'/f'{f:04d}.png');bpy.ops.render.render(write_still=True)
print('COMPLETE_PROXY_RENDERED',name,mode,flush=True)
