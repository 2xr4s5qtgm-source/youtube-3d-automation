import bpy, math, json, sys, argparse, random
from mathutils import Vector

def args_after_dashes():
    argv = sys.argv
    argv = argv[argv.index("--")+1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--story", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--duration", type=int, default=18)
    p.add_argument("--fps", type=int, default=12)
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--height", type=int, default=1280)
    return p.parse_args(argv)

def material(name, color, metallic=0.0, roughness=0.6, emission=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Metallic"].default_value = metallic
    bs.inputs["Roughness"].default_value = roughness
    if emission:
        bs.inputs["Emission Color"].default_value = (*color, 1)
        bs.inputs["Emission Strength"].default_value = emission
    return m

def cube(name, loc, scale, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel:
        mod=o.modifiers.new("Soft edges","BEVEL"); mod.width=bevel; mod.segments=3
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o

def sphere(name, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return o

def point_camera(cam, target):
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()

def main():
    a=args_after_dashes()
    story=json.load(open(a.story))
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    # Vertical cinematic scene, stylized 3D noir.
    dark=material("Midnight", (0.012,0.018,0.045), roughness=0.9)
    floor=material("Wet asphalt", (0.035,0.045,0.075), metallic=0.25)
    coat=material("Character coat", (0.025,0.04,0.09), metallic=0.1)
    skin=material("Warm porcelain", (0.55,0.34,0.24))
    eye=material("Eyes", (0.01,0.01,0.015), metallic=0.1)
    glow=material("Neon", (0.12,0.45,0.95), emission=3.0)
    glow2=material("Window glow", (0.9,0.22,0.08), emission=2.0)
    cube("Ground",(0,0,-0.35),(16,18,0.5),floor)
    # Tall simple buildings frame the street.
    for x,y,h,w in [(-5,1,8,2.2),(5,2,10,2.5),(-4,-5,6,2),(4,-6,7,2)]:
        b=cube("City tower",(x,y,h/2-0.1),(w,2.4,h),dark,0.12)
        for z in range(1,int(h)-1,2):
            for xx in [-0.55,0.55]:
                cube("Lit window",(x+xx,y-1.22,z),(0.32,0.04,0.48),glow if (z+int(x))%3 else glow2,0.03)
    # Main stylized character, assembled from 3D primitives.
    torso=cube("Mysterious figure",(0,-1.2,1.35),(0.95,0.55,1.35),coat,0.18)
    head=sphere("Head",(0,-1.2,2.35),(0.42,0.4,0.48),skin)
    hair=sphere("Hood",(0,-1.18,2.62),(0.46,0.43,0.30),coat)
    hair.scale.z=0.55
    for x in [-0.15,0.15]:
        sphere("Eye",(x,-1.57,2.38),(0.045,0.025,0.055),eye)
    # Arms and legs.
    limbs=[]
    for x in [-0.62,0.62]:
        limb=cube("Arm",(x,-1.2,1.35),(0.22,0.28,0.95),coat,0.09)
        limbs.append(limb)
    for x in [-0.27,0.27]:
        leg=cube("Leg",(x,-1.2,0.45),(0.28,0.34,0.9),coat,0.08)
        limbs.append(leg)
    # Floating glowing clue in foreground.
    clue=sphere("Mysterious glowing clue",(1.15,-2.4,1.0),(0.22,0.22,0.22),glow)
    # Camera and cinematic lighting.
    bpy.ops.object.camera_add(location=(0,-10,3.4))
    cam=bpy.context.object; point_camera(cam,(0,-1,1.35))
    bpy.context.scene.camera=cam
    cam.data.lens=42
    bpy.ops.object.light_add(type="AREA", location=(0,-4,7))
    key=bpy.context.object; key.data.energy=950; key.data.shape="DISK"; key.data.size=7
    key.rotation_euler=(math.radians(25),0,0)
    bpy.ops.object.light_add(type="AREA", location=(-4,1,4))
    rim=bpy.context.object; rim.data.energy=1100; rim.data.color=(0.08,0.22,1); rim.data.size=5
    rim.rotation_euler=(math.radians(20),0,math.radians(-35))
    scene=bpy.context.scene
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples=16
    scene.render.resolution_x=a.width; scene.render.resolution_y=a.height; scene.render.resolution_percentage=100
    scene.render.fps=a.fps
    scene.frame_start=1; scene.frame_end=max(2,a.duration*a.fps)
    scene.render.image_settings.file_format="FFMPEG"
    scene.render.ffmpeg.format="MPEG4"; scene.render.ffmpeg.codec="H264"
    scene.render.ffmpeg.constant_rate_factor="MEDIUM"
    scene.render.filepath=a.output
    scene.world.color=(0.008,0.01,0.025)
    scene.view_settings.view_transform="Standard"
    # Slow camera push and subtle clue/character motion.
    start,end=scene.frame_start,scene.frame_end
    cam.location=(0,-12,3.8); point_camera(cam,(0,-1,1.4)); cam.keyframe_insert(data_path="location",frame=start)
    cam.location=(0,-8.4,3.1); point_camera(cam,(0,-1,1.4)); cam.keyframe_insert(data_path="location",frame=end)
    clue.location.z=0.95; clue.keyframe_insert(data_path="location",frame=start)
    clue.location.z=1.2; clue.keyframe_insert(data_path="location",frame=end)
    for f in scene.objects:
        if f.animation_data and f.animation_data.action:
            for fc in f.animation_data.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation="BEZIER"
    # A subtle atmospheric fog volume.
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0,1,3))
    fog=bpy.context.object; fog.name="Atmosphere"; fog.scale=(13,14,7)
    fogmat=bpy.data.materials.new("Atmospheric haze"); fogmat.use_nodes=True
    nodes=fogmat.node_tree.nodes; nodes.clear()
    out=nodes.new("ShaderNodeOutputMaterial"); vol=nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value=(0.08,0.12,0.3,1); vol.inputs["Density"].default_value=0.012
    fogmat.node_tree.links.new(vol.outputs["Volume"],out.inputs["Volume"])
    fog.data.materials.append(fogmat)
    # Render animation.
    bpy.ops.render.render(animation=True)

if __name__=="__main__":
    main()
