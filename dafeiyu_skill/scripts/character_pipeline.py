"""Procedural humanoid blockout, armature, deterministic skinning and starter actions.
Runs only inside the user's BlenderDA build via its bundled bpy.
"""
import math
import bpy
from mathutils import Vector

def _mat(name, color):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color=(*color,1.0); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    if bs: bs.inputs["Base Color"].default_value=(*color,1.0); bs.inputs["Roughness"].default_value=0.62
    return m

def _ellipsoid(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for p in o.data.polygons: p.use_smooth=True
    if material: o.data.materials.append(material)
    return o

def _rig(name):
    data=bpy.data.armatures.new(name+"_RigData"); arm=bpy.data.objects.new(name+"_Rig",data)
    bpy.context.collection.objects.link(arm); bpy.context.view_layer.objects.active=arm; arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    specs=[
      ("root",(0,0,0),(0,0,.12),None),("pelvis",(0,0,.88),(0,0,1.12),"root"),
      ("spine",(0,0,1.12),(0,0,1.55),"pelvis"),("chest",(0,0,1.55),(0,0,1.78),"spine"),
      ("neck",(0,0,1.78),(0,0,1.92),"chest"),("head",(0,0,1.92),(0,0,2.22),"neck")]
    for side,s in (("L",1),("R",-1)):
      specs += [
       ("clavicle."+side,(0,0,1.68),(s*.22,0,1.68),"chest"),
       ("upper_arm."+side,(s*.22,0,1.68),(s*.48,0,1.43),"clavicle."+side),
       ("forearm."+side,(s*.48,0,1.43),(s*.68,0,1.18),"upper_arm."+side),
       ("hand."+side,(s*.68,0,1.18),(s*.75,0,1.12),"forearm."+side),
       ("thigh."+side,(s*.12,0,.98),(s*.14,0,.53),"pelvis"),
       ("shin."+side,(s*.14,0,.53),(s*.14,0,.12),"thigh."+side),
       ("foot."+side,(s*.14,0,.12),(s*.14,-.18,.06),"shin."+side)]
    made={}
    for n,h,t,parent in specs:
      b=data.edit_bones.new(n); b.head=h; b.tail=t
      if parent: b.parent=made[parent]
      made[n]=b
    bpy.ops.object.mode_set(mode="OBJECT"); arm.show_in_front=True
    return arm

def _bind(obj, arm, bone):
    group=obj.vertex_groups.new(name=bone)
    group.add(list(range(len(obj.data.vertices))),1.0,'REPLACE')
    mod=obj.modifiers.new("Armature_Deform","ARMATURE"); mod.object=arm; obj.parent=arm

def build_character(spec):
    name=spec.get("name","Dafeiyu_Humanoid"); height=float(spec.get("height",1.8))
    if not 1.2<=height<=2.4: raise ValueError("character.height must be 1.2..2.4 metres")
    k=height/1.8
    skin=_mat(name+"_Skin",spec.get("skin_color",[.72,.48,.36]))
    cloth=_mat(name+"_Cloth",spec.get("clothing_color",[.12,.22,.42]))
    hair=_mat(name+"_Hair",spec.get("hair_color",[.08,.055,.04]))
    shoe=_mat(name+"_Shoes",spec.get("shoe_color",[.06,.06,.07]))
    parts=[]
    def add(part,loc,scale,mat,bone):
      obj=_ellipsoid(name+"_"+part,loc,scale,mat)
      parts.append((obj,bone))
    add("Pelvis",(0,0,.99),(.20,.13,.18),cloth,"pelvis")
    add("Torso",(0,0,1.48),(.27,.145,.42),cloth,"spine")
    add("Chest",(0,0,1.68),(.30,.15,.22),cloth,"chest")
    add("Neck",(0,0,1.85),(.075,.075,.12),skin,"neck")
    add("Head",(0,0,2.04),(.145,.135,.205),skin,"head")
    add("HairCap",(0,.005,2.17),(.15,.14,.10),hair,"head")
    for side,sgn in (("L",-1),("R",1)):
      add("Eye_"+side,(sgn*.055,-.128,2.075),(.022,.012,.016),hair,"head")
      add("Ear_"+side,(sgn*.15,0,2.04),(.035,.045,.06),skin,"head")
      add("UpperArm_"+side,(sgn*.36,0,1.54),(.105,.11,.25),cloth,"upper_arm."+side)
      add("Forearm_"+side,(sgn*.53,0,1.30),(.082,.085,.23),skin,"forearm."+side)
      add("Hand_"+side,(sgn*.63,-.005,1.12),(.075,.045,.095),skin,"hand."+side)
      add("Thigh_"+side,(sgn*.14,0,.76),(.115,.13,.29),cloth,"thigh."+side)
      add("Shin_"+side,(sgn*.14,0,.32),(.082,.095,.25),skin,"shin."+side)
      add("Shoe_"+side,(sgn*.14,-.075,.09),(.105,.19,.075),shoe,"foot."+side)
    # Facial structure: nose bridge/tip, brows, mouth and cheek volume.
    add("NoseBridge",(0,-.139,2.045),(.025,.035,.065),skin,"head")
    add("NoseTip",(0,-.166,2.025),(.032,.026,.025),skin,"head")
    add("Mouth",(0,-.139,1.985),(.047,.012,.012),hair,"head")
    for side,sgn in (("L",-1),("R",1)):
      add("Brow_"+side,(sgn*.055,-.139,2.112),(.035,.014,.012),hair,"head")
      add("Cheek_"+side,(sgn*.075,-.118,2.015),(.042,.025,.035),skin,"head")
      # Five visible tapered finger forms per hand; separate meshes keep them editable.
      for finger in range(4):
        x=sgn*(.63 + (finger-1.5)*.026)
        add("Finger_%s_%d"%(side,finger),(x,-.018,1.065),(.012,.025,.052),skin,"hand."+side)
      add("Thumb_"+side,(sgn*.685,-.035,1.105),(.018,.035,.045),skin,"hand."+side)
      # Shoe sole and cuff add readable silhouette detail.
      add("ShoeSole_"+side,(sgn*.14,-.085,.045),(.108,.195,.018),hair,"foot."+side)
      add("SockCuff_"+side,(sgn*.14,0,.205),(.087,.098,.035),cloth,"shin."+side)
    arm=_rig(name)
    for obj,bone in parts: _bind(obj,arm,bone)
    arm.scale=(k,k,k)
    return arm,[obj.name for obj,_ in parts]

def animate_character(arm, animation):
    action=animation.get("action","idle").lower()
    start=int(animation.get("frame_start",1)); end=int(animation.get("frame_end",48))
    if end<=start: raise ValueError("animation.frame_end must be greater than frame_start")
    scene=bpy.context.scene; scene.frame_start=start; scene.frame_end=end; scene.render.fps=int(animation.get("fps",24))
    bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode="POSE")
    for p in arm.pose.bones: p.rotation_mode="XYZ"
    def key(frame,values):
      scene.frame_set(frame)
      for bone,rot in values.items():
        p=arm.pose.bones.get(bone)
        if p: p.rotation_euler=rot; p.keyframe_insert(data_path="rotation_euler",frame=frame,group=bone)
    if action in ("walk","run"):
      amp=.48 if action=="walk" else .85
      for f,phase in ((start,0),(start+(end-start)//2,math.pi),(end,2*math.pi)):
        s=math.sin(phase)
        key(f,{"thigh.L":(s*amp,0,0),"thigh.R":(-s*amp,0,0),
          "upper_arm.L":(-s*amp*.67,0,0),"upper_arm.R":(s*amp*.67,0,0),
          "shin.L":(max(0,-s)*amp,0,0),"shin.R":(max(0,s)*amp,0,0)})
    elif action=="wave":
      key(start,{"upper_arm.R":(0,0,-.9),"forearm.R":(0,0,-.5)})
      key((start+end)//2,{"upper_arm.R":(0,0,-1.35),"forearm.R":(0,0,-1.15)})
      key(end,{"upper_arm.R":(0,0,-.9),"forearm.R":(0,0,-.5)})
    else:
      key(start,{}); key(end,{})
    bpy.ops.object.mode_set(mode="OBJECT")
    if arm.animation_data and arm.animation_data.action:
      for fc in arm.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation="BEZIER"
    return action
