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
    """Purpose-built, low-slung 2018 S550 Mustang GT fastback."""
    paint = mat_new("Ford Triple Yellow Tri-Coat", color, .72, .19)
    black = mat_new("Gloss black", (.012,.014,.018), .22, .25)
    glass = mat_new("Smoked automotive glass", (.008,.018,.026), .28, .12)
    rubber = mat_new("Performance tire rubber", (.012,.013,.015), 0, .82)
    alloy = mat_new("Machined alloy", (.52,.56,.61), .88, .2)
    chrome = mat_new("Bright trim", (.72,.75,.78), .86, .17)
    red = mat_new("Tri-bar tail lamp", (.62,.006,.012), .2, .16)
    led = mat_new("LED", (.86,.94,1.0), .12, .14)

    # A flattened, angular cross-section gives the body real shoulder lines,
    # a broad hood and a low beltline instead of the old oval/capsule shape.
    def loft_angular(name, stations, material, top_fraction=.78):
        verts, faces = [], []
        for x, half_width, bottom, shoulder, top in stations:
            w = half_width
            section = [
                (0,bottom),(-.78*w,bottom+.015),(-.96*w,bottom+.09),
                (-w,shoulder),(-.94*w,shoulder+.075),
                (-.76*w,top-.045),(-top_fraction*w,top),
                (top_fraction*w,top),(.76*w,top-.045),
                (.94*w,shoulder+.075),(w,shoulder),
                (.96*w,bottom+.09),(.78*w,bottom+.015),(0,bottom)
            ]
            for y,z in section:
                verts.append((x,y,z))
        n = 14
        for i in range(len(stations)-1):
            for j in range(n-1):
                a=i*n+j; b=a+1; c=(i+1)*n+j+1; d=(i+1)*n+j
                faces.append((a,b,c,d))
        faces.append(tuple(reversed(range(n))))
        offset=(len(stations)-1)*n
        faces.append(tuple(offset+j for j in range(n)))
        mesh=bpy.data.meshes.new(name+" mesh")
        mesh.from_pydata(verts,[],faces); mesh.materials.append(material); mesh.update()
        obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj)
        for poly in mesh.polygons: poly.use_smooth=True
        sub=obj.modifiers.new("Body surface refinement","SUBSURF")
        sub.levels=1; sub.render_levels=2
        return obj

    body_stations = [
        (-2.36,.62,.34,.78,.96),(-2.20,.78,.31,.86,1.02),
        (-1.92,.88,.30,.91,1.08),(-1.48,.94,.30,.94,1.10),
        (-.95,.93,.30,.94,1.08),(-.30,.91,.30,.93,1.07),
        (.40,.94,.30,.95,1.09),(1.00,.96,.30,.96,1.11),
        (1.55,.91,.31,.92,1.08),(1.98,.82,.34,.86,1.02),
        (2.34,.66,.38,.76,.91)
    ]
    loft_angular("S550 sculpted steel body", body_stations, paint, .78)

    # Fastback roof and cabin are deliberately low and rear-set.
    cabin_stations = [
        (-1.28,.64,1.00,1.18,1.22),(-1.08,.67,1.00,1.32,1.40),
        (-.78,.65,1.00,1.47,1.53),(-.38,.63,1.00,1.51,1.57),
        (.08,.63,1.00,1.49,1.55),(.46,.64,1.00,1.34,1.40),
        (.78,.65,1.00,1.12,1.20)
    ]
    loft_angular("Fastback roof shell", cabin_stations, paint, .76)

    def panel(name, verts, material, thickness=.012):
        mesh=bpy.data.meshes.new(name+" mesh")
        mesh.from_pydata(verts,[],[tuple(range(len(verts)))])
        mesh.materials.append(material)
        obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj)
        solid=obj.modifiers.new("Panel thickness","SOLIDIFY"); solid.thickness=thickness
        bevel=obj.modifiers.new("Rounded panel edge","BEVEL"); bevel.width=.012; bevel.segments=3
        return obj

    def text_badge(label, location, rotation, size, material):
        bpy.ops.object.text_add(location=location,rotation=rotation)
        obj=bpy.context.object; obj.name="Mustang GT badge "+label
        obj.data.body=label; obj.data.size=size; obj.data.extrude=.002
        obj.data.bevel_depth=.001; obj.data.materials.append(material)
        return obj

    # Windscreens and side windows are inset into the fastback shell.
    panel("Raked front windshield",[(.72,-.57,1.20),(.48,-.55,1.39),(.48,.55,1.39),(.72,.57,1.20)],glass,.008)
    panel("Sloping rear windshield",[(-1.22,-.56,1.20),(-.88,-.54,1.43),(-.88,.54,1.43),(-1.22,.56,1.20)],glass,.008)
    for side in (-1,1):
        y=side*.642
        panel("Driver side front window" if side<0 else "Passenger side front window",
              [(.42,y,1.22),(.26,y,1.43),(-.34,y,1.48),(-.34,y,1.20)],glass,.006)
        panel("Rear quarter window",
              [(-.42,y,1.47),(-.79,y,1.42),(-1.08,y,1.23),(-.42,y,1.20)],glass,.006)
        tube("Window belt trim",[(.76,side*.65,1.19),(.40,side*.65,1.43),(-.38,side*.65,1.49),(-.82,side*.65,1.42),(-1.25,side*.65,1.19)],black,.014)
        tube("Door shutline",[(.62,side*.91,1.00),(.55,side*.94,.72),(.48,side*.94,.38),(-.92,side*.93,.36),(-1.02,side*.91,1.00)],black,.008)
        tube("Side rocker blade",[(.92,side*.91,.34),(.25,side*.96,.29),(-.72,side*.94,.30),(-1.02,side*.89,.35)],black,.025)
        sphere_detail("Flush door handle",(-.28,side*.94,.91),(.12,.018,.022),chrome)
        sphere_detail("S550 side mirror",(.66,side*.78,1.27),(.14,.12,.065),paint)

        # Wheel/tire assemblies sit on the studio floor, not suspended above it.
        x_positions=(-1.43,1.42)
        for x in x_positions:
            z=.37
            bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=20,location=(x,side*.88,z))
            tire=bpy.context.object; tire.name="19 inch Michelin-style performance tire"
            tire.rotation_euler[0]=math.radians(90); tire.scale=(.37,.37,.17)
            tire.data.materials.append(rubber)
            for p in tire.data.polygons: p.use_smooth=True
            bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.265,depth=.035,
                location=(x,side*1.045,z),rotation=(math.radians(90),0,0))
            rim=bpy.context.object; rim.name="19 inch GT machined alloy wheel"; rim.data.materials.append(alloy)
            bevel=rim.modifiers.new("Rim edge","BEVEL"); bevel.width=.012; bevel.segments=3
            bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.105,depth=.04,
                location=(x,side*1.07,z),rotation=(math.radians(90),0,0))
            hub=bpy.context.object; hub.name="Wheel centre cap"; hub.data.materials.append(black)
            for k in range(5):
                a=2*math.pi*k/5
                tube("Five spoke GT alloy",[(x+.055*math.cos(a),side*1.08,z+.055*math.sin(a)),
                     (x+.15*math.cos(a+.12),side*1.08,z+.15*math.sin(a+.12)),
                     (x+.245*math.cos(a+.18),side*1.08,z+.245*math.sin(a+.18))],chrome,.018)
        # Wide wheel arches follow the body shoulder.
        for x in x_positions:
            pts=[]
            for i in range(25):
                a=math.radians(8+i*164/24)
                pts.append((x+.435*math.cos(a),side*.952,.37+.435*math.sin(a)))
            tube("Painted flared wheel arch",pts,paint,.022)

        # 2018 GT front fender vent and 5.0 emblem.
        panel("Black front fender vent",[(1.02,side*.953,.83),(1.36,side*.953,.83),
              (1.34,side*.953,1.00),(1.04,side*.953,1.00)],black)
        for k in range(3):
            tube("Fender vent blade",[(1.08+k*.075,side*.968,.85),(1.12+k*.075,side*.968,.98)],chrome,.006)
        text_badge("5.0",(1.27,side*.97,1.015),(math.radians(90),0,math.radians(90*side)),.09,chrome)

        # Triple-bar sequential rear lamps, clearly separated and vertical.
        for k in range(3):
            yy=side*(.35+k*.13)
            panel("2018 vertical tri-bar taillight",[
                (-2.372,yy-.045,.91),(-2.372,yy+.045,.91),
                (-2.372,yy+.045,1.16),(-2.372,yy-.045,1.16)],red,.018)

        # Quad exhaust outlets.
        for off in (-.11,.11):
            bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.055,depth=.10,
                location=(-2.34,side*(.48+off),.40),rotation=(0,math.radians(90),0))
            exhaust=bpy.context.object; exhaust.name="Quad GT exhaust outlet"
            exhaust.data.materials.append(chrome)

    # 2018 GT face: broad trapezoid grille, lower intake and angular LED lamps.
    panel("Wide upper GT grille",[(2.355,-.62,.79),(2.355,.62,.79),
          (2.355,.48,1.045),(2.355,-.48,1.045)],black,.025)
    panel("Deep lower front intake",[(2.365,-.68,.48),(2.365,.68,.48),
          (2.365,.60,.72),(2.365,-.60,.72)],black,.025)
    for side in (-1,1):
        y=side*.55
        panel("Angular LED headlamp housing",[
            (2.37,y-.16,.90),(2.37,y+.16,.90),
            (2.31,y+.14,1.12),(2.31,y-.14,1.12)],black,.018)
        for k in range(3):
            yy=y+side*(k-1)*.065
            tube("Triple LED signature",[(2.39,yy-.018,.92),(2.39,yy,1.00),(2.34,yy+.018,1.09)],led,.012)
    # Hood sculpting, vents, front splitter and rear deck spoiler.
    for side in (-1,1):
        tube("Long hood power bulge",[(2.22,side*.18,.94),(1.72,side*.28,1.08),
             (1.05,side*.34,1.10)],paint,.018)
        panel("Black hood heat extractor",[(1.02,side*.25,1.105),(1.40,side*.25,1.095),
              (1.39,side*.44,1.085),(1.00,side*.44,1.095)],black,.008)
        for k in range(4):
            tube("Hood extractor louver",[(1.08+k*.065,side*.28,1.112),
                 (1.08+k*.065,side*.42,1.102)],chrome,.005)
    tube("Front lower splitter",[(2.31,-.78,.34),(2.43,0,.31),(2.31,.78,.34)],black,.04)
    tube("Rear deck spoiler", [(-2.02,-.72,1.04),(-2.18,0,1.10),(-2.02,.72,1.04)],black,.035)
    tube("Rear diffuser edge",[(-2.31,-.76,.32),(-2.40,0,.28),(-2.31,.76,.32)],black,.035)
    text_badge("GT",(-2.39,-.08,.99),(math.radians(90),0,math.radians(90)),.14,chrome)
    # Front pony emblem.
    sphere_detail("Chrome pony emblem",(2.395,0,.92),(.018,.11,.045),chrome)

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
        bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0.0 if vehicle else -0.62))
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
    camera_target = camera_spec.get("target", [0, 0, 0.72] if vehicle else [0, 0, 0])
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
