"""Build and render a validated Corner Bot scene plan in Blender."""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def arguments():
    argv = sys.argv
    values = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--blend-out", required=True)
    parser.add_argument("--preview-out", required=True)
    parser.add_argument("--glb-out", required=True)
    return parser.parse_args(values)


def make_material(spec):
    material_spec = spec.get("material", {})
    color = material_spec.get("color", [0.35, 0.48, 0.7, 1.0])
    name = str(material_spec.get("name", "Corner Bot material"))[:64]
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = tuple(color)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = tuple(color)
        shader.inputs["Metallic"].default_value = float(material_spec.get("metallic", 0.0))
        shader.inputs["Roughness"].default_value = float(material_spec.get("roughness", 0.45))
    return material


def add_object(spec):
    kind = spec["type"]
    location = spec["location"]
    rotation = [math.radians(value) for value in spec["rotation_degrees"]]
    name = spec["name"]

    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.5, depth=1, location=location)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.5, location=location)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.5, radius2=0.0, depth=1, location=location)
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=16, location=location)
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1, location=location)
    elif kind == "text":
        bpy.ops.object.text_add(location=location)
        bpy.context.object.data.body = spec["text"]
        bpy.context.object.data.extrude = 0.01
        bpy.context.object.data.bevel_depth = 0.002
    else:
        raise ValueError("Unsupported primitive")

    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = rotation
    obj.scale = spec["scale"]
    obj.data.materials.append(make_material(spec))

    if spec["bevel"] > 0 and obj.type == "MESH":
        modifier = obj.modifiers.new(name="Soft edges", type="BEVEL")
        modifier.width = spec["bevel"]
        modifier.segments = 6
        if hasattr(modifier, "affect"):
            modifier.affect = "EDGES"
        normals = obj.modifiers.new(name="Weighted corner normals", type="WEIGHTED_NORMAL")
        normals.keep_sharp = True

    if obj.type == "MESH" and kind in {"sphere", "cylinder", "cone", "torus"}:
        for face in obj.data.polygons:
            face.use_smooth = True

    return obj


def mat_new(name, color, metallic=0.0, roughness=0.4):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color[:3], 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (*color[:3], 1)
        bs.inputs["Metallic"].default_value = metallic
        bs.inputs["Roughness"].default_value = roughness
        if "Coat Weight" in bs.inputs:
            bs.inputs["Coat Weight"].default_value = 0.35
    return m

def loft_surface(name, stations, material, segments=40):
    verts, faces = [], []
    for x, width, bottom, top in stations:
        mid, radius = (bottom + top) / 2, (top - bottom) / 2
        for j in range(segments):
            a = 2 * math.pi * j / segments
            verts.append((x, width * math.cos(a), mid + radius * math.sin(a)))
    for i in range(len(stations)-1):
        for j in range(segments):
            a=i*segments+j; b=i*segments+(j+1)%segments
            c=(i+1)*segments+(j+1)%segments; d=(i+1)*segments+j
            faces.append((a,b,c,d))
    faces.append(tuple(reversed(range(segments))))
    faces.append(tuple((len(stations)-1)*segments+j for j in range(segments)))
    mesh=bpy.data.meshes.new(name+" mesh")
    mesh.from_pydata(verts,[],faces); mesh.materials.append(material); mesh.update()
    obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj)
    for p in mesh.polygons: p.use_smooth=True
    sub=obj.modifiers.new("Smooth continuous surface","SUBSURF")
    sub.levels=2; sub.render_levels=2
    return obj

def tube(name, points, material, radius=0.012):
    data=bpy.data.curves.new(name,"CURVE"); data.dimensions="3D"
    data.resolution_u=16; data.bevel_depth=radius; data.bevel_resolution=4
    sp=data.splines.new("BEZIER"); sp.bezier_points.add(len(points)-1)
    for bp, co in zip(sp.bezier_points,points):
        bp.co=co; bp.handle_left_type="AUTO"; bp.handle_right_type="AUTO"
    obj=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(obj)
    data.materials.append(material)
    return obj

def sphere_detail(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=20,radius=1,location=loc)
    obj=bpy.context.object; obj.name=name; obj.scale=scale; obj.data.materials.append(material)
    for p in obj.data.polygons: p.use_smooth=True
    return obj

def build_curved_car(color, profile=None):
    """Build a reference-guided vehicle from custom lofted surfaces and curved trim."""
    profile = profile or {}
    default_body = [
        (-2.3,.62,.68,1.22),(-2.15,.78,.58,1.35),(-1.85,.88,.52,1.43),
        (-1.45,.92,.50,1.47),(-.95,.89,.51,1.43),(-.3,.86,.52,1.40),
        (.4,.90,.52,1.43),(1.0,.92,.54,1.47),(1.55,.88,.56,1.43),
        (1.98,.8,.60,1.35),(2.24,.66,.69,1.23)]
    default_cabin = [
        (-1.18,.69,1.34,1.43),(-.96,.71,1.35,1.72),(-.64,.68,1.36,1.98),
        (-.25,.65,1.36,2.04),(.22,.65,1.36,2.02),(.59,.68,1.36,1.82),
        (.86,.69,1.36,1.48)]
    body_stations = profile.get("body_stations") or default_body
    cabin_stations = profile.get("cabin_stations") or default_cabin
    wheel_x_positions = profile.get("wheel_x_positions") or [-1.43, 1.43]
    wheel_radius = float(profile.get("wheel_radius", 0.405))
    wheel_width = float(profile.get("wheel_width", 0.155))
    paint=mat_new("Automotive metallic paint",color,0.68,0.2)
    glass=mat_new("Deep tinted glass",(0.012,0.035,0.05),0.25,0.12)
    rubber=mat_new("Tyre rubber",(0.012,0.014,0.017),0,0.84)
    alloy=mat_new("Brushed forged alloy",(0.55,0.59,0.64),0.9,0.22)
    black=mat_new("Satin black trim",(0.018,0.02,0.025),0.2,0.32)
    red=mat_new("Tail lamp lens",(0.65,0.008,0.012),0.25,0.16)
    white=mat_new("LED headlamp lens",(0.8,0.9,1),0.2,0.12)
    leather=mat_new("Interior leather",(0.025,0.02,0.018),0,0.6)
    loft_surface("Sculpted one-piece body", body_stations, paint, 48)
    loft_surface("Tapered curved cabin", cabin_stations, paint, 40)
    # Front and rear windscreen surfaces follow the sloping cabin pillars.
    for glass_name, coords in [
        ("Curved front windscreen",[(.72,-.61,1.47),(.59,-.48,1.76),(.59,.48,1.76),(.72,.61,1.47)]),
        ("Curved rear windscreen",[(-1.16,-.60,1.47),(-.94,-.48,1.75),(-.94,.48,1.75),(-1.16,.60,1.47)])
    ]:
        gm=bpy.data.meshes.new(glass_name); gm.from_pydata(coords,[],[(0,1,2,3)])
        gm.materials.append(glass); go=bpy.data.objects.new(glass_name,gm)
        bpy.context.collection.objects.link(go)
        solid=go.modifiers.new("Laminated glass thickness","SOLIDIFY"); solid.thickness=.01
    for side in (-1,1):
        y=side*.67
        # Separate tinted glass surfaces sit inside the painted window frames.
        for glass_name, coords in [
            ("Front side glass",[(.48,y,1.58),(.31,y,1.87),(-.12,y,1.89),(-.12,y,1.53)]),
            ("Rear quarter glass",[(-.27,y,1.89),(-.58,y,1.84),(-.91,y,1.57),(-.27,y,1.53)])
        ]:
            gm=bpy.data.meshes.new(glass_name)
            gm.from_pydata(coords,[],[(0,1,2,3)])
            gm.materials.append(glass)
            go=bpy.data.objects.new(glass_name,gm)
            bpy.context.collection.objects.link(go)
            thickness=go.modifiers.new("Glass thickness","SOLIDIFY")
            thickness.thickness=.008
        tube("Front side window frame",[(.62,y,1.47),(.43,y,1.83),(.2,y,1.96),(-.2,y,1.96)],black,.022)
        tube("Rear side window frame",[(-.2,y,1.96),(-.57,y,1.9),(-.87,y,1.67),(-1.1,y,1.46)],black,.022)
        tube("Door shutline",[(.72,side*.91,1.34),(.65,side*.91,1.08),(.6,side*.91,.72),(-.72,side*.91,.66),(-.84,side*.91,1.3)],black,.009)
        tube("Lower rocker trim",[(1.0,side*.91,.57),(.35,side*.92,.52),(-.55,side*.92,.52),(-1.0,side*.9,.57)],black,.03)
        sphere_detail("Flush chrome door handle",(-.25,side*.93,1.22),(.13,.025,.023),alloy)
        sphere_detail("Aerodynamic side mirror",(.67,side*.82,1.55),(.16,.12,.07),paint)
        for x in wheel_x_positions:
            y=side*.87; z=.69
            bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=20,location=(x,y,z))
            tire=bpy.context.object; tire.name="Performance tyre"; tire.rotation_euler[0]=math.radians(90)
            tire.scale=(wheel_radius,wheel_radius,wheel_width); tire.data.materials.append(rubber)
            for p in tire.data.polygons: p.use_smooth=True
            bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=12,location=(x,y+side*.11,z))
            rim=bpy.context.object; rim.name="Forged alloy rim"; rim.rotation_euler[0]=math.radians(90)
            rim.scale=(wheel_radius*.72,wheel_radius*.72,.025); rim.data.materials.append(alloy)
            for p in rim.data.polygons: p.use_smooth=True
            bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=wheel_radius*.62,depth=.035,location=(x,y+side*.1,z),rotation=(math.radians(90),0,0))
            disc=bpy.context.object; disc.name="Ventilated brake disc"; disc.data.materials.append(alloy)
            for k in range(5):
                a=2*math.pi*k/5
                tube("Swept alloy wheel spoke",[
                    (x+.055*math.cos(a),y+side*.14,z+.055*math.sin(a)),
                    (x+wheel_radius*.42*math.cos(a+.12),y+side*.14,z+.17*math.sin(a+.12)),
                    (x+wheel_radius*.67*math.cos(a+.2),y+side*.14,z+.27*math.sin(a+.2))],alloy,.02)
            sphere_detail("Wheel hub",(x,y+side*.15,z),(.06,.025,.06),black)
        for x in wheel_x_positions:
            pts=[]
            for i in range(17):
                a=math.radians(15+i*150/16)
                arch_radius = wheel_radius * 1.18
                pts.append((x+arch_radius*math.cos(a),side*.91,.69+arch_radius*math.sin(a)))
            tube("Rolled wheel arch",pts,paint,.022)
        tube("Hood power crease",[(2.0,side*.22,1.25),(1.4,side*.34,1.4),(.9,side*.4,1.43)],paint,.012)
        sphere_detail("LED headlamp",(2.12,side*.59,1.13),(.16,.23,.09),white)
        sphere_detail("Red tail lamp",(-2.12,side*.6,1.16),(.12,.23,.075),red)
        sphere_detail("Exhaust tip",(-2.24,side*.48,.72),(.06,.1,.06),alloy)
        sphere_detail("Sport seat",(-.42,side*.34,1.43),(.25,.22,.38),leather)
        sphere_detail("Seat headrest",(-.42,side*.34,1.77),(.18,.19,.16),leather)
    for z in (.79,.87,.95,1.03):
        tube("Front grille slat",[(2.28,-.38,z),(2.31,0,z),(2.28,.38,z)],alloy,.011)
    tube("Front splitter",[(2.22,-.78,.53),(2.34,0,.49),(2.22,.78,.53)],black,.04)
    tube("Rear diffuser",[(-2.2,-.75,.54),(-2.3,0,.49),(-2.2,.75,.54)],black,.03)


def build_2018_mustang_s550(color):
    """Dedicated 2018 facelift S550 Mustang GT geometry and exterior details."""
    body = [
        (-2.30,.64,.66,1.22),(-2.12,.78,.57,1.34),(-1.82,.88,.51,1.42),
        (-1.42,.93,.49,1.47),(-.95,.91,.49,1.45),(-.35,.88,.50,1.42),
        (.35,.90,.50,1.43),(.95,.92,.51,1.46),(1.48,.89,.54,1.43),
        (1.90,.82,.58,1.36),(2.22,.68,.66,1.24)
    ]
    cabin = [
        (-1.20,.64,1.34,1.45),(-1.02,.68,1.35,1.68),(-.72,.67,1.36,1.91),
        (-.34,.65,1.36,2.00),(.12,.65,1.36,1.99),(.50,.67,1.36,1.82),
        (.78,.68,1.36,1.52)
    ]
    profile={"body_stations":body,"cabin_stations":cabin,
             "wheel_x_positions":[-1.43,1.43],"wheel_radius":.39,"wheel_width":.18}
    build_curved_car(color,profile)

    # Replace the generic coupe's simple lamps and grille with 2018 GT fascia details.
    for obj in list(bpy.data.objects):
        if obj.name.startswith(("LED headlamp","Red tail lamp","Front grille slat","Hood power crease")):
            bpy.data.objects.remove(obj,do_unlink=True)

    paint=mat_new("2018 Triple Yellow Tri-Coat",color,.72,.18)
    black=mat_new("S550 gloss black grille and trim",(.012,.014,.017),.18,.28)
    dark=mat_new("Headlamp dark housing",(.018,.022,.028),.25,.2)
    led=mat_new("White LED signature",(.82,.92,1.0),.15,.16)
    red=mat_new("2018 tri-bar tail lamp red",(.62,.006,.012),.22,.18)
    chrome=mat_new("GT satin chrome",(.58,.62,.66),.85,.2)

    def panel(name, verts, material):
        mesh=bpy.data.meshes.new(name+" mesh")
        mesh.from_pydata(verts,[],[tuple(range(len(verts)))])
        mesh.materials.append(material)
        obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj)
        solid=obj.modifiers.new("Panel thickness","SOLIDIFY"); solid.thickness=.018
        bevel=obj.modifiers.new("Soft panel edge","BEVEL"); bevel.width=.018; bevel.segments=3
        return obj

    def text_badge(body_text, location, rotation, size, material):
        bpy.ops.object.text_add(location=location,rotation=rotation)
        obj=bpy.context.object; obj.name="Mustang GT badge "+body_text
        obj.data.body=body_text; obj.data.size=size; obj.data.extrude=.002
        obj.data.bevel_depth=.001; obj.data.materials.append(material)
        return obj

    # 2018 lower, wider nose: upper trapezoidal grille, pony badge and deep lower intake.
    panel("2018 wide upper honeycomb grille",[
        (2.285,-.62,.91),(2.285,.62,.91),(2.30,.48,1.22),(2.30,-.48,1.22)],black)
    panel("Deep lower front intake",[
        (2.30,-.70,.57),(2.30,.70,.57),(2.30,.61,.84),(2.30,-.61,.84)],black)
    # Grille mesh pattern, small but repeated enough to read as honeycomb.
    for row in range(5):
        z=.96+row*.047
        for col in range(11):
            y=-.50+col*.10+(row%2)*.045
            tube("Upper grille honeycomb rib",[(2.307,y,z),(2.309,y+.035,z+.022),
                 (2.307,y+.07,z)],chrome,.0045)
    # Running-horse badge represented as a crisp chrome pony mark.
    tube("Chrome running horse emblem",[(2.322,-.11,1.08),(2.324,-.03,1.12),
         (2.324,.08,1.10),(2.322,.15,1.13)],chrome,.018)
    tube("Pony emblem legs",[(2.324,-.02,1.10),(2.326,.04,1.04),
         (2.326,.11,1.05)],chrome,.012)

    # 2018 facelift headlamp housings with three LED signature bars on each side.
    for side in (-1,1):
        y=side*.57
        panel("Angular 2018 LED headlamp housing",[
            (2.30,y-.20,1.12),(2.30,y+.20,1.12),
            (2.24,y+.17,1.34),(2.24,y-.17,1.34)],dark)
        for k in range(3):
            yy=y+side*(k-1)*.075
            tube("Triple LED headlight signature",[
                (2.315,yy-.025,1.16),(2.32,yy,1.23),(2.285,yy+.018,1.31)],led,.012)
        # 2018 GT hood extractor vents, one on each side of the centreline.
        panel("Black hood heat extractor",[
            (1.00,side*.28,1.455),(1.43,side*.28,1.445),
            (1.40,side*.48,1.435),(.98,side*.48,1.445)],black)
        for slot in range(4):
            yslot=side*(.31+slot*.045)
            tube("Hood vent louver",[(1.05,yslot,1.458),(1.35,yslot,1.448)],chrome,.006)
        tube("Sculpted hood character crease",[(2.12,side*.18,1.30),
             (1.65,side*.28,1.42),(.98,side*.37,1.455)],paint,.014)
        # Front fender side vent and 5.0 badge.
        panel("GT front fender side vent",[
            (1.05,side*.925,1.08),(1.35,side*.925,1.08),
            (1.31,side*.925,1.24),(1.08,side*.925,1.24)],black)
        for slot in range(3):
            x=1.12+slot*.075
            tube("Fender vent slat",[(x,side*.94,1.10),(x+.035,side*.94,1.22)],chrome,.007)
        text_badge("5.0",(1.30,side*.947,1.26),(math.radians(90),0,math.radians(90*side)),.105,chrome)

        # Rear facelift tri-bar lamps and GT bumper details.
        for bar in range(3):
            yy=side*(.40+bar*.105)
            tube("2018 sequential tri-bar tail lamp",[
                (-2.315,yy,1.22),(-2.32,yy,1.34),(-2.30,yy+side*.035,1.39)],red,.025)
        # Quad GT exhaust outlets, two per side.
        for offset in (-.12,.12):
            bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.065,depth=.10,
                location=(-2.30,side*(.48+offset),.70),rotation=(0,math.radians(90),0))
            exhaust=bpy.context.object; exhaust.name="Polished quad GT exhaust tip"
            exhaust.data.materials.append(chrome)
            bevel=exhaust.modifiers.new("Rolled exhaust lip","BEVEL"); bevel.width=.012; bevel.segments=3

    # Fastback roofline trim, rear deck spoiler and black rear diffuser.
    tube("Fastback roof side trim",[(.72,-.68,1.53),(.48,-.67,1.84),
         (.12,-.65,2.01),(-.34,-.65,2.02),(-.78,-.67,1.88),
         (-1.12,-.65,1.48)],black,.012)
    tube("GT rear spoiler blade",[(-1.88,-.72,1.42),(-2.02,0,1.48),(-1.88,.72,1.42)],black,.045)
    for side in (-1,1):
        tube("Rear spoiler pedestal",[(-1.82,side*.42,1.35),(-1.91,side*.42,1.45)],black,.025)
    tube("Rear diffuser lower edge",[(-2.24,-.78,.52),(-2.34,0,.47),(-2.24,.78,.52)],black,.035)
    text_badge("GT",(-2.325,-.10,1.15),(math.radians(90),0,math.radians(90)),.16,chrome)
    # Triple Yellow has a warm saturated yellow tri-coat appearance.

def add_area_light(name, location, energy, size, target):
    bpy.ops.object.light_add(type="AREA", location=location)
    light = bpy.context.object
    light.name = name
    light.data.energy = energy
    light.data.shape = "DISK"
    light.data.size = size
    direction = Vector(target) - light.location
    light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return light


def main():
    args = arguments()
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))

    # Keep the existing .blend file as the same project, but rebuild its model
    # collection from the new scene plan so iterative edits do not stack junk.
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)

    request_text = " ".join(str(plan.get(key, "")) for key in ("request", "title", "description")).lower()
    vehicle = any(word in request_text for word in ("car", "mustang", "vehicle", "automobile", "coupe", "sports car", "truck"))
    if vehicle:
        body_color = [0.82, 0.035, 0.018, 1.0]
        if "yellow" in request_text or "gold" in request_text:
            body_color = [1.0, 0.62, 0.015, 1.0]
        elif "blue" in request_text:
            body_color = [0.025, 0.12, 0.72, 1.0]
        elif "black" in request_text:
            body_color = [0.018, 0.022, 0.028, 1.0]
        elif "white" in request_text:
            body_color = [0.88, 0.9, 0.92, 1.0]
        elif "green" in request_text:
            body_color = [0.025, 0.34, 0.07, 1.0]
        elif "red" in request_text:
            body_color = [0.72, 0.018, 0.012, 1.0]
        requested_color = any(word in request_text for word in ("yellow", "gold", "blue", "black", "white", "green", "red"))
        if not requested_color:
            for spec in plan.get("objects", []):
                color = spec.get("material", {}).get("color")
                if color and len(color) >= 3:
                    body_color = color
                    break
        is_2018_s550 = "2018" in request_text and "mustang" in request_text
        if is_2018_s550:
            body_color = [1.0, 0.72, 0.025, 1.0]
            build_2018_mustang_s550(body_color)
        else:
            build_curved_car(body_color, plan.get("vehicle_profile"))
    else:
        for spec in plan["objects"]:
            add_object(spec)

    floor = None
    if plan.get("ground", True):
        bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.62))
        floor = bpy.context.object
        floor.name = "Studio ground"
        floor_material = bpy.data.materials.new(name="Studio ground material")
        floor_material.diffuse_color = (0.025, 0.03, 0.042, 1)
        floor_material.use_nodes = True
        floor_shader = floor_material.node_tree.nodes.get("Principled BSDF")
        if floor_shader:
            floor_shader.inputs["Base Color"].default_value = (0.025, 0.03, 0.042, 1)
            floor_shader.inputs["Roughness"].default_value = 0.82
        floor.data.materials.append(floor_material)

    camera_spec = plan.get("camera", {})
    camera_location = camera_spec.get("location", [7, -9, 7])
    camera_target = camera_spec.get("target", [0, 0, 0])
    bpy.ops.object.camera_add(location=camera_location)
    camera = bpy.context.object
    camera.name = "Corner Bot camera"
    camera.rotation_euler = (Vector(camera_target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 48
    bpy.context.scene.camera = camera

    add_area_light("Key light", (4, -5, 8), 1250, 6, camera_target)
    add_area_light("Fill light", (-5, -2, 4), 750, 5, camera_target)
    add_area_light("Rim light", (1, 5, 6), 1100, 4, camera_target)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.filepath = args.preview_out

    world = scene.world or bpy.data.worlds.new("Corner Bot world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = tuple(plan.get("background_color", [0.018, 0.022, 0.03, 1]))
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    scene.render.image_settings.color_mode = "RGBA"
    bpy.ops.wm.save_as_mainfile(filepath=args.blend_out)
    bpy.ops.render.render(write_still=True)

    # Keep the studio floor in the PNG render, but exclude it from the GLB.
    # Otherwise the huge floor makes mobile viewers frame the floor, not the model.
    bpy.ops.object.select_all(action="DESELECT")
    if floor is not None:
        bpy.data.objects.remove(floor, do_unlink=True)
    for obj in bpy.context.scene.objects:
        if obj.type in {"MESH", "CURVE"} and obj.name != "Studio ground":
            obj.select_set(True)
    # Convert bevelled curves (window surrounds, seams and wheel spokes) for GLB compatibility.
    bpy.context.view_layer.objects.active = next((o for o in bpy.context.selected_objects if o.type == "CURVE"), None)
    if bpy.context.view_layer.objects.active is not None:
        bpy.ops.object.convert(target="MESH")
    bpy.ops.export_scene.gltf(filepath=args.glb_out, export_format="GLB", use_selection=True)


if __name__ == "__main__":
    main()
