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
    parser.add_argument("--image-mesh", default=None, help="Optional single-image reconstructed GLB mesh")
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
    # Normalize scale again at the renderer boundary. Old queued jobs and
    # plans created before the Worker-side repair can still reach this script.
    raw_scale = spec.get("scale", [1.0, 1.0, 1.0])
    if isinstance(raw_scale, (int, float)):
        raw_scale = [raw_scale, raw_scale, raw_scale]
    if not isinstance(raw_scale, (list, tuple)):
        raw_scale = [1.0, 1.0, 1.0]
    safe_scale = []
    for axis in range(3):
        try:
            value = float(raw_scale[axis])
        except (IndexError, TypeError, ValueError):
            value = 1.0
        if not math.isfinite(value) or value == 0:
            value = 1.0
        safe_scale.append(max(0.01, min(100.0, abs(value))))
    obj.scale = safe_scale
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
        xmid=(stations[i][0]+stations[i+1][0])*.5
        for j in range(segments):
            # Leave true upper side-window apertures in both the body shell
            # and cabin shell; glazing is added as a separate transparent part.
            upper_side_window = ("cabin" in name.lower()) and (-1.05 <= xmid <= .65) and (3 <= j <= 8 or segments-8 <= j <= segments-3)
            if upper_side_window:
                continue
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

def panel(name, points, material, thickness=0.012):
    """Create a small solid polygon panel from ordered 3D points."""
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(points, [], [tuple(range(len(points)))])
    mesh.materials.append(material)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    solidify = obj.modifiers.new("Panel thickness", "SOLIDIFY")
    solidify.thickness = thickness
    bevel = obj.modifiers.new("Soft panel edges", "BEVEL")
    bevel.width = min(thickness * 0.35, 0.008)
    bevel.segments = 3
    return obj


def build_curved_car(color, profile=None, request_text=""):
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
    is_ssc_aero = ("ssc" in request_text and ("ultimate aero" in request_text or "aero tt" in request_text)) or "ultimate aero tt" in request_text
    ssc_body = [(-2.42,.78,.34,.82),(-2.25,.91,.30,.91),(-1.92,.98,.29,.98),(-1.52,1.00,.29,1.02),(-1.08,.98,.30,1.00),(-.62,.94,.31,.96),(-.12,.91,.32,.94),(.42,.91,.32,.96),(.92,.94,.31,1.00),(1.38,.92,.30,.99),(1.82,.82,.32,.91),(2.18,.68,.36,.78),(2.38,.52,.40,.68)]
    ssc_cabin = [(-1.32,.68,.82,.91),(-1.12,.70,.83,1.12),(-.82,.67,.84,1.38),(-.48,.63,.85,1.49),(-.12,.61,.85,1.51),(.24,.62,.85,1.46),(.57,.66,.84,1.28),(.78,.68,.83,1.02)]
    body_stations = profile.get("body_stations") or (ssc_body if is_ssc_aero else default_body)
    cabin_stations = profile.get("cabin_stations") or (ssc_cabin if is_ssc_aero else default_cabin)
    wheel_x_positions = profile.get("wheel_x_positions") or ([-1.42, 1.42] if is_ssc_aero else [-1.43, 1.43])
    wheel_radius = float(profile.get("wheel_radius", .37 if is_ssc_aero else 0.405))
    wheel_width = float(profile.get("wheel_width", .22 if is_ssc_aero else 0.155))
    primary=color[:3]
    secondary=(.025,.035,.05)
    import re
    color_names={"red":(.72,.018,.012),"blue":(.025,.12,.72),"black":(.018,.022,.028),"white":(.88,.9,.92),"yellow":(1.0,.62,.015),"green":(.025,.34,.07),"orange":(.95,.22,.025),"purple":(.28,.06,.55),"silver":(.55,.58,.62),"gold":(.72,.48,.08)}
    match=re.search(r"secondary\s+(?:color\s+)?(red|blue|black|white|yellow|green|orange|purple|silver|gold)",request_text)
    if match: secondary=color_names[match.group(1)]
    elif "secondary" in request_text and "white" in request_text: secondary=color_names["white"]
    paint=mat_new("Automotive primary metallic paint",primary,0.72,0.24)
    accent=mat_new("Automotive secondary accent paint",secondary,0.62,0.27)
    glass=mat_new("Transparent automotive glazing",(0.12,0.17,0.20),0.05,0.08)
    glass.node_tree.nodes.clear()
    glass_out=glass.node_tree.nodes.new("ShaderNodeOutputMaterial")
    glass_trans=glass.node_tree.nodes.new("ShaderNodeBsdfTransparent")
    glass_surface=glass.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    glass_surface.inputs["Base Color"].default_value=(0.12,0.17,0.20,1)
    glass_surface.inputs["Roughness"].default_value=.08
    glass_mix=glass.node_tree.nodes.new("ShaderNodeMixShader")
    glass_mix.inputs[0].default_value=.025
    glass.node_tree.links.new(glass_trans.outputs["BSDF"],glass_mix.inputs[1])
    glass.node_tree.links.new(glass_surface.outputs["BSDF"],glass_mix.inputs[2])
    glass.node_tree.links.new(glass_mix.outputs["Shader"],glass_out.inputs["Surface"])
    rubber=mat_new("Tyre rubber",(0.012,0.014,0.017),0,0.84)
    alloy=mat_new("Brushed forged alloy",(0.55,0.59,0.64),0.9,0.22)
    black=mat_new("Satin black trim",(0.018,0.02,0.025),0.2,0.32)
    red=mat_new("Tail lamp lens",(0.65,0.008,0.012),0.25,0.16)
    white=mat_new("LED headlamp lens",(0.8,0.9,1),0.2,0.12)
    leather=mat_new("Interior leather",(0.025,0.02,0.018),0,0.6)
    loft_surface("Sculpted one-piece body", body_stations, paint, 48)
    loft_surface("Tapered curved cabin", cabin_stations, paint, 40)
    # Twin subtle secondary-colour aero stripes follow the bonnet and rear deck.
    for stripe_y in (-.19,.19):
        tube("Secondary colour body stripe",[(2.24,stripe_y,.84),(1.72,stripe_y,.99),(.95,stripe_y,1.01),(.35,stripe_y,.99),(-.55,stripe_y,.98),(-1.72,stripe_y,.98),(-2.28,stripe_y,.83)],accent,.026)
    # Fine, restrained paint imperfections catch the studio lights without looking damaged.
    scratch=mat_new("Subtle clearcoat micro-scratch",(.22,.23,.24),.35,.38)
    for side in (-1,1):
        for k in range(7):
            x=-1.35+k*.34
            tube("Fine clearcoat micro scratch",[(x,side*.925,.77+k*.012),(x+.055,side*.927,.775+k*.012)],scratch,.0012)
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
            y=side*.87; z=wheel_radius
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
                pts.append((x+arch_radius*math.cos(a),side*.91,wheel_radius+arch_radius*math.sin(a)))
            tube("Rolled wheel arch",pts,paint,.022)
        tube("Hood power crease",[(2.0,side*.22,1.25),(1.4,side*.34,1.4),(.9,side*.4,1.43)],paint,.012)
        sphere_detail("LED headlamp",(2.12,side*.59,1.13),(.16,.23,.09),white)
        sphere_detail("Red tail lamp",(-2.12,side*.6,1.16),(.12,.23,.075),red)
        sphere_detail("Exhaust tip",(-2.24,side*.48,.72),(.06,.1,.06),alloy)
        sphere_detail("Sport seat cushion",(-.42,side*.29,1.13),(.25,.19,.11),leather)
        sphere_detail("Sport seat back",(-.70,side*.29,1.32),(.15,.17,.27),leather)
        sphere_detail("Seat headrest",(-.76,side*.29,1.52),(.13,.15,.10),leather)
        tube("Seat support rail",[(-.72,side*.29,1.06),(-.28,side*.29,1.06)],black,.018)
    for z in (.79,.87,.95,1.03):
        tube("Front grille slat",[(2.28,-.38,z),(2.31,0,z),(2.28,.38,z)],alloy,.011)
    tube("Front splitter",[(2.22,-.78,.53),(2.34,0,.49),(2.22,.78,.53)],black,.04)
    tube("Rear diffuser",[(-2.2,-.75,.54),(-2.3,0,.49),(-2.2,.75,.54)],black,.03)
    if is_ssc_aero:
        for side in (-1,1):
            panel("SSC Ultimate Aero side intake",[(.12,side*.91,.72),(-.48,side*.96,.70),(-.78,side*.91,.91),(-.16,side*.87,.93)],black,.018)
            for k in range(3):
                x=-.12-k*.13
                tube("SSC side intake louvre",[(x,side*.975,.75),(x-.05,side*.976,.87)],alloy,.009)
        tube("SSC rear wing",[(-1.95,-.78,1.08),(-2.02,0,1.13),(-1.95,.78,1.08)],black,.045)
        for side in (-1,1):
            tube("SSC rear wing support",[(-1.83,side*.42,.88),(-1.98,side*.42,1.10)],alloy,.025)
            sphere_detail("SSC rear deck vent",(-1.68,side*.48,.99),(.26,.12,.018),black)
        bpy.ops.object.text_add(location=(2.365,-.10,.66),rotation=(math.radians(90),0,math.radians(90)))
        ssc_badge=bpy.context.object; ssc_badge.name="SSC nose emblem"
        ssc_badge.data.body="SSC"; ssc_badge.data.size=.095; ssc_badge.data.extrude=.002
        ssc_badge.data.materials.append(alloy)
    sphere_detail("Dashboard",(.42,0,1.28),(.25,.48,.12),black)
    sphere_detail("Centre console",(-.05,0,1.14),(.62,.13,.09),leather)
    bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=12,location=(.27,-.27,1.245),rotation=(0,math.radians(90),0))
    steering=bpy.context.object; steering.name="Steering wheel"; steering.scale=(.13,.13,.02); steering.data.materials.append(leather)
    for side in (-1,1):
        tube("Mirror support",[(.62,side*.66,1.39),(.72,side*.78,1.43)],black,.018)
        sphere_detail("Side mirror",(.74,side*.80,1.44),(.13,.09,.07),paint)
    if "flag" in request_text:
        flag=mat_new("Custom flag fabric",(.025,.12,.72),0,.72)
        tube("Roof flag pole",[(-.10,0,2.02),(-.10,0,2.40)],alloy,.012)
        fm=bpy.data.meshes.new("Optional roof flag mesh")
        fm.from_pydata([(-.10,0,2.38),(-.10,0,2.12),(-.10,-.42,2.20),(-.10,-.42,2.40)],[],[(0,1,2,3)])
        fm.materials.append(flag); fo=bpy.data.objects.new("Optional roof flag",fm); bpy.context.collection.objects.link(fo)
        fs=fo.modifiers.new("Flag fabric thickness","SOLIDIFY"); fs.thickness=.006



def build_ssc_ultimate_aero(color, request_text=""):
    """Dedicated low, long mid-engine SSC Ultimate Aero TT; avoids generic coupe parts."""
    primary = tuple(color[:3])
    paint = mat_new("SSC metallic body paint", primary, .78, .2)
    carbon = mat_new("SSC exposed carbon aero", (.012,.016,.021), .48, .3)
    rubber = mat_new("SSC performance tyre rubber", (.009,.011,.014), 0, .86)
    alloy = mat_new("SSC forged wheel alloy", (.48,.53,.59), .88, .2)
    glass = mat_new("SSC smoked transparent glazing", (.10,.15,.18), .08, .08)
    glass.node_tree.nodes.clear()
    out = glass.node_tree.nodes.new("ShaderNodeOutputMaterial")
    transparent = glass.node_tree.nodes.new("ShaderNodeBsdfTransparent")
    surface = glass.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    surface.inputs["Base Color"].default_value = (.10,.15,.18,1)
    surface.inputs["Roughness"].default_value = .08
    mix = glass.node_tree.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = .10
    glass.node_tree.links.new(transparent.outputs["BSDF"], mix.inputs[1])
    glass.node_tree.links.new(surface.outputs["BSDF"], mix.inputs[2])
    glass.node_tree.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    black = mat_new("SSC satin black trim", (.012,.016,.02), .25, .28)
    lamp = mat_new("SSC LED headlamp", (.78,.88,1), .25, .14)
    tail = mat_new("SSC red tail lamp", (.62,.006,.012), .25, .16)
    cabin = mat_new("SSC dark leather interior", (.025,.022,.02), 0, .62)

    # Front is +X. The long low nose and broad rear haunches define the Aero profile.
    body = [
        (-2.48,.58,.34,.72),(-2.30,.78,.31,.83),(-2.02,.91,.29,.94),
        (-1.68,.98,.29,1.00),(-1.28,1.00,.30,1.02),(-.82,.97,.31,.99),
        (-.30,.94,.32,.96),(.22,.91,.32,.94),(.72,.91,.31,.93),
        (1.18,.88,.30,.91),(1.62,.80,.31,.86),(2.02,.67,.34,.78),
        (2.34,.46,.39,.66),(2.48,.22,.43,.57)
    ]
    roof = [
        (-1.36,.60,.83,.91),(-1.16,.66,.84,1.10),(-.86,.65,.85,1.34),
        (-.48,.61,.86,1.48),(-.08,.59,.86,1.51),(.30,.60,.85,1.46),
        (.62,.63,.84,1.25),(.84,.62,.83,1.02)
    ]
    loft_surface("SSC Ultimate Aero continuous sculpted body", body, paint, 64)
    loft_surface("SSC cabin shell with open side-window apertures", roof, paint, 48)

    # Front and rear glazing fitted to the canopy, plus true open side apertures.
    panel("SSC front windscreen",[(.80,-.55,1.12),(.62,-.48,1.39),(.62,.48,1.39),(.80,.55,1.12)],glass,.008)
    panel("SSC rear glass", [(-1.27,-.55,1.12),(-1.02,-.48,1.37),(-1.02,.48,1.37),(-1.27,.55,1.12)],glass,.008)
    for side in (-1,1):
        y=side*.625
        panel("SSC side window glass",[(.55,y,1.17),(.37,y,1.40),(-.32,y,1.43),(-.91,y,1.17)],glass,.006)
        tube("SSC A pillar",[(.82,side*.56,1.03),(.61,side*.48,1.40)],black,.027)
        tube("SSC roof side rail",[(.61,side*.48,1.40),(-.35,side*.58,1.47),(-.91,side*.61,1.17)],black,.025)
        tube("SSC lower window sill",[(.82,side*.62,1.02),(-1.12,side*.68,.98)],black,.022)
        tube("SSC door seam",[(.72,side*.91,.92),(.64,side*.94,.70),(.35,side*.94,.48),(-.82,side*.94,.47),(-1.02,side*.91,.91)],black,.009)
        # Wheel centers align to the body arches; tyre, rim and brake are concentric.
        for x in (-1.58,1.55):
            z=.39
            bpy.ops.mesh.primitive_torus_add(major_segments=72,minor_segments=24,location=(x,side*.91,z))
            tyre=bpy.context.object; tyre.name="SSC wide low-profile tyre"
            tyre.rotation_euler[0]=math.radians(90); tyre.scale=(.39,.39,.17); tyre.data.materials.append(rubber)
            for face in tyre.data.polygons: face.use_smooth=True
            bpy.ops.mesh.primitive_torus_add(major_segments=72,minor_segments=16,location=(x,side*1.075,z))
            rim=bpy.context.object; rim.name="SSC multi-spoke forged rim"
            rim.rotation_euler[0]=math.radians(90); rim.scale=(.285,.285,.025); rim.data.materials.append(alloy)
            for face in rim.data.polygons: face.use_smooth=True
            bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.245,depth=.035,location=(x,side*1.065,z),rotation=(math.radians(90),0,0))
            disc=bpy.context.object; disc.name="SSC ventilated brake rotor"; disc.data.materials.append(black)
            for k in range(10):
                a=2*math.pi*k/10
                tube("SSC wheel spoke",[(x+.035*math.cos(a),side*1.105,z+.035*math.sin(a)),(x+.25*math.cos(a),side*1.105,z+.25*math.sin(a))],alloy,.012)
        for x in (-1.58,1.55):
            pts=[]
            for k in range(19):
                a=math.radians(12+k*156/18)
                pts.append((x+.47*math.cos(a),side*.965,.39+.47*math.sin(a)))
            tube("SSC integrated wheel arch",pts,paint,.025)
        # Side intake is a recessed dark opening with attached horizontal vanes.
        panel("SSC deep side air intake",[(.04,side*.936,.55),(-.58,side*.982,.54),(-.86,side*.965,.82),(-.12,side*.94,.85)],carbon,.022)
        for k in range(3):
            z=.60+k*.075
            tube("SSC side intake vane",[(-.10-k*.025,side*1.002,z),(-.66,side*1.005,z+.025)],alloy,.012)
        sphere_detail("SSC aerodynamic mirror",(.73,side*.73,1.18),(.13,.105,.065),paint)
        tube("SSC mirror stalk",[(.72,side*.62,1.10),(.77,side*.72,1.17)],black,.018)
        # Low, inset headlamp and rear lamp sit on the corresponding body ends.
        sphere_detail("SSC front projector headlamp",(2.22,side*.43,.69),(.18,.22,.055),lamp)
        sphere_detail("SSC rear LED lamp",(-2.27,side*.62,.84),(.10,.24,.055),tail)
        sphere_detail("SSC exhaust outlet",(-2.34,side*.48,.48),(.055,.11,.055),alloy)

    # Front splitter, functional-looking grille apertures and rear diffuser.
    panel("SSC front lower splitter",[(2.18,-.78,.42),(2.49,-.50,.40),(2.49,.50,.40),(2.18,.78,.42)],carbon,.035)
    panel("SSC front central grille",[(2.39,-.32,.53),(2.46,-.24,.65),(2.46,.24,.65),(2.39,.32,.53)],black,.012)
    for side in (-1,1):
        panel("SSC front brake duct",[(2.20,side*.72,.52),(2.38,side*.53,.55),(2.37,side*.49,.67),(2.19,side*.70,.65)],carbon,.012)
    panel("SSC rear diffuser", [(-2.43,-.78,.36),(-2.48,-.52,.31),(-2.48,.52,.31),(-2.43,.78,.36)],carbon,.035)
    # Rear deck vents and raised wing on short, supported pylons.
    for side in (-1,1):
        for k in range(4):
            tube("SSC rear deck cooling vent",[(-1.98+k*.10,side*.34,.91),(-1.88+k*.10,side*.68,.91)],black,.014)
        tube("SSC wing support",[(-2.00,side*.48,.82),(-2.02,side*.48,1.18)],carbon,.035)
    panel("SSC high rear aerofoil",[(-2.20,-.94,1.20),(-2.12,-.94,1.28),(-2.12,.94,1.28),(-2.20,.94,1.20)],carbon,.055)
    # Interior is kept below the canopy line: dashboard, seats, console and wheel.
    sphere_detail("SSC dashboard",(.55,0,1.08),(.20,.46,.09),black)
    sphere_detail("SSC center console",(-.10,0,1.00),(.55,.13,.075),cabin)
    for side in (-1,1):
        sphere_detail("SSC racing seat base",(-.36,side*.27,.98),(.22,.19,.09),cabin)
        sphere_detail("SSC racing seat back",(-.72,side*.27,1.15),(.13,.17,.22),cabin)
    bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=12,location=(.37,-.25,1.10),rotation=(0,math.radians(90),0))
    steering=bpy.context.object; steering.name="SSC steering wheel"; steering.scale=(.105,.105,.018); steering.data.materials.append(black)
    bpy.ops.object.text_add(location=(2.455,-.085,.57),rotation=(math.radians(90),0,math.radians(90)))
    badge=bpy.context.object; badge.name="SSC nose badge"; badge.data.body="SSC"; badge.data.size=.075; badge.data.extrude=.002; badge.data.materials.append(alloy)

def build_2018_mustang_s550(color, request_text=""):
    """Build a recognizable 2018 S550 Mustang GT fastback with modern proportions."""
    paint=mat_new("S550 Triple Yellow Metallic",color,.72,.19)
    black=mat_new("Gloss black",(.008,.01,.014),.18,.24)
    glass=mat_new("Transparent lightly tinted Mustang glass",(.42,.50,.56),0,.045)
    glass.node_tree.nodes.clear()
    glass_out=glass.node_tree.nodes.new("ShaderNodeOutputMaterial")
    glass_trans=glass.node_tree.nodes.new("ShaderNodeBsdfTransparent")
    glass_surface=glass.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    glass_surface.inputs["Base Color"].default_value=(.42,.50,.56,1)
    glass_surface.inputs["Roughness"].default_value=.045
    glass_mix=glass.node_tree.nodes.new("ShaderNodeMixShader")
    glass_mix.inputs[0].default_value=.025
    glass.node_tree.links.new(glass_trans.outputs["BSDF"],glass_mix.inputs[1])
    glass.node_tree.links.new(glass_surface.outputs["BSDF"],glass_mix.inputs[2])
    glass.node_tree.links.new(glass_mix.outputs["Shader"],glass_out.inputs["Surface"])
    leather=mat_new("Premium black leather interior",(.018,.021,.025),0,.34)
    interior_black=mat_new("Soft touch black cabin trim",(.008,.010,.013),0,.48)
    carbon=mat_new("Satin carbon interior trim",(.025,.029,.034),.35,.3)
    rubber=mat_new("Tire rubber",(.009,.01,.012),0,.84)
    alloy=mat_new("Machined alloy",(.48,.52,.57),.88,.2)
    chrome=mat_new("Chrome",(.72,.76,.8),.9,.16)
    red=mat_new("LED tail lamp red",(.65,.006,.012),.22,.16)
    white=mat_new("LED white",(.9,.96,1),.1,.14)

    # Coordinates: nose +X, tail -X, width along Y, road at Z=0.
    # Stations follow the long hood, broad shoulders, short rear deck and
    # low planted stance of the S550 platform.
    def body_loft(name,stations,material):
        verts=[]; faces=[]; n=16
        for x,w,bottom,shoulder,top,roofw in stations:
            sec=[(0,bottom),(-.78*w,bottom+.015),(-.96*w,bottom+.10),(-w,shoulder),(-.97*w,shoulder+.07),(-.84*w,top-.12),(-roofw,top),(-.55*roofw,top+.015),(.55*roofw,top+.015),(roofw,top),(.84*w,top-.12),(.97*w,shoulder+.07),(w,shoulder),(.96*w,bottom+.10),(.78*w,bottom+.015),(0,bottom)]
            verts.extend((x,y,z) for y,z in sec)
        for i in range(len(stations)-1):
            xmid=(stations[i][0]+stations[i+1][0])*.5
            for j in range(n-1):
                side_band=(-.98<=xmid<=.48 and j in (3,4,5,9,10,11))
                if name=="2018 Mustang GT one-piece body" and side_band: continue
                if name=="S550 fastback roof and greenhouse" and j in (3,4,5,9,10,11): continue
                k=i*n+j; faces.append((k,k+1,k+n+1,k+n))
        faces.extend([tuple(reversed(range(n))),tuple((len(stations)-1)*n+j for j in range(n))])
        me=bpy.data.meshes.new(name+" mesh"); me.from_pydata(verts,[],faces); me.materials.append(material); me.update()
        ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob)
        for p in me.polygons: p.use_smooth=True
        sub=ob.modifiers.new("Sculpted body smoothing","SUBSURF"); sub.levels=1; sub.render_levels=2
        return ob

    def panel(name,verts,material,thick=.012):
        me=bpy.data.meshes.new(name+" mesh"); me.from_pydata(verts,[],[tuple(range(len(verts)))])
        me.materials.append(material); ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob)
        sol=ob.modifiers.new("Panel thickness","SOLIDIFY"); sol.thickness=thick
        bev=ob.modifiers.new("Soft panel edge","BEVEL"); bev.width=.008; bev.segments=3
        return ob

    def badge(label,loc,rot,size,material):
        bpy.ops.object.text_add(location=loc,rotation=rot)
        ob=bpy.context.object; ob.name="GT badge "+label; ob.data.body=label
        ob.data.size=size; ob.data.extrude=.002; ob.data.bevel_depth=.001
        ob.data.materials.append(material); return ob

    # Main body: long nose, deep front fascia, muscular rear haunches.
    body_loft("2018 Mustang GT one-piece body",[
        (-2.62,.68,.34,.78,.96,.58),(-2.48,.82,.30,.87,1.02,.68),
        (-2.18,.94,.29,.94,1.10,.75),(-1.78,1.00,.28,.98,1.14,.78),
        (-1.35,.99,.28,.99,1.15,.78),(-.85,.98,.28,.98,1.14,.78),
        (-.25,.98,.28,.98,1.14,.78),(.45,1.00,.28,1.00,1.16,.79),
        (1.05,1.02,.29,1.01,1.17,.80),(1.58,.99,.30,.98,1.14,.78),
        (2.05,.91,.32,.91,1.08,.72),(2.42,.78,.36,.83,1.00,.62),
        (2.58,.62,.40,.74,.91,.50)
    ],paint)

    # Distinct low fastback greenhouse, with a swept windshield and rear glass.
    body_loft("S550 fastback roof and greenhouse",[
        (-1.42,.69,1.02,1.17,1.23,.57),(-1.20,.69,1.02,1.34,1.43,.57),
        (-.92,.67,1.02,1.48,1.56,.55),(-.52,.65,1.02,1.53,1.61,.53),
        (-.10,.65,1.02,1.52,1.60,.53),(.30,.66,1.02,1.43,1.51,.54),
        (.62,.67,1.02,1.28,1.37,.56),(.83,.68,1.02,1.15,1.25,.58)
    ],paint)

    # Glass is dark and clearly divided by the B-pillar.
    panel("Panoramic raked windshield",[(.87,-.53,1.25),(.40,-.51,1.53),(.40,.51,1.53),(.87,.53,1.25)],glass,.008)
    panel("Fastback rear glass",[(-1.43,-.53,1.24),(-.99,-.51,1.54),(-.99,.51,1.54),(-1.43,.53,1.24)],glass,.008)
    for side in (-1,1):
        y=side*.545
        panel("Front door glass",[(.42,side*.685,1.28),(.22,side*.685,1.48),(-.38,side*.685,1.50),(-.38,side*.685,1.24)],glass,.008)
        panel("Rear quarter glass",[(-.47,side*.685,1.49),(-.90,side*.685,1.45),(-1.26,side*.685,1.27),(-.47,side*.685,1.26)],glass,.008)
        tube("Black window surround",[(.88,side*.69,1.22),(.44,side*.69,1.49),(-.45,side*.69,1.53),(-.93,side*.69,1.47),(-1.45,side*.69,1.22)],black,.018)
        tube("B pillar",[( -.40,side*.695,1.25),(-.40,side*.695,1.50)],black,.022)
        tube("Door seam",[(.72,side*.98,1.02),(.66,side*1.00,.72),(.56,side*1.00,.36),(-.98,side*.99,.34),(-1.08,side*.96,1.02)],black,.008)
        tube("Side skirt",[(.96,side*.99,.34),(.25,side*1.01,.29),(-.72,side*1.00,.29),(-1.12,side*.96,.35)],black,.028)
        sphere_detail("Flush door handle",(-.34,side*1.005,.93),(.12,.018,.022),chrome)
        tube("Mirror mounting stalk",[(.72,side*.70,1.20),(.75,side*.79,1.26),(.76,side*.86,1.29)],black,.025)
        sphere_detail("S550 mirror",(.76,side*.91,1.31),(.14,.13,.085),paint)

        # Large 19-inch wheels and visible five-spoke GT rims.
        for x in (-1.52,1.48):
            z=.43
            bpy.ops.mesh.primitive_torus_add(major_segments=72,minor_segments=24,location=(x,side*.94,z))
            tire=bpy.context.object; tire.name="Low profile 19 inch tire"
            tire.rotation_euler[0]=math.radians(90); tire.scale=(.43,.43,.20)
            tire.data.materials.append(rubber)
            for p in tire.data.polygons:p.use_smooth=True
            bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.315,depth=.045,location=(x,side*1.075,z),rotation=(math.radians(90),0,0))
            rim=bpy.context.object; rim.name="19 inch five spoke alloy"; rim.data.materials.append(alloy)
            bevel=rim.modifiers.new("Machined rim edge","BEVEL"); bevel.width=.012; bevel.segments=3
            for k in range(5):
                a=2*math.pi*k/5
                tube("Five spoke wheel",[(x+.07*math.cos(a),side*1.105,z+.07*math.sin(a)),
                     (x+.20*math.cos(a+.12),side*1.105,z+.20*math.sin(a+.12)),
                     (x+.29*math.cos(a+.18),side*1.105,z+.29*math.sin(a+.18))],chrome,.022)
            sphere_detail("Wheel centre cap",(x,side*1.09,z),(.075,.025,.075),black)
            # Brake rotor and red caliper behind the spokes.
            bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.27,depth=.018,location=(x,side*1.035,z),rotation=(math.radians(90),0,0))
            rotor=bpy.context.object; rotor.name="Ventilated brake rotor"; rotor.data.materials.append(chrome)
            sphere_detail("Red brake caliper",(x+.19,side*1.055,z+.04),(.055,.025,.14),red)
            arch=[]
            for i in range(31):
                a=math.radians(5+i*170/30)
                arch.append((x+.49*math.cos(a),side*1.015,.43+.49*math.sin(a)))
            tube("Pronounced Mustang wheel arch",arch,paint,.028)

        # 2018 GT side vent behind the front wheel and 5.0 badge.
        panel("GT fender vent",[(1.02,side*1.018,.85),(1.38,side*1.018,.85),
             (1.38,side*1.018,1.04),(1.04,side*1.018,1.04)],black,.008)
        for k in range(3):
            tube("Fender vent louver",[(1.08+k*.085,side*1.03,.87),(1.11+k*.085,side*1.03,1.02)],chrome,.008)
        badge("5.0",(1.34,side*1.035,1.055),(math.radians(90),0,math.radians(90*side)),.10,chrome)

        # Rear quarter panel side marker.
        sphere_detail("Amber side marker",(-2.18,side*.965,.78),(.045,.018,.035),red)


    # Detailed black leather cabin visible through the glazing.
    def cabin_box(name, loc, dims, material, bevel=.035):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        ob=bpy.context.object; ob.name=name; ob.dimensions=dims
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        ob.data.materials.append(material)
        mod=ob.modifiers.new("Soft upholstered edges","BEVEL")
        mod.width=bevel; mod.segments=4
        ob.modifiers.new("Weighted cabin normals","WEIGHTED_NORMAL")
        return ob

    cabin_box("Black carpet floor",(-.25,0,1.055),(1.8,1.02,.07),interior_black)
    cabin_box("Leather transmission tunnel",(-.02,0,1.105),(1.12,.17,.12),leather)
    cabin_box("Rear parcel shelf",(-1.16,0,1.16),(.38,.90,.055),interior_black)
    for side in (-1,1):
        y=side*.22
        cabin_box("GT leather seat cushion",(-.43,y,1.085),(.48,.32,.11),leather,.045)
        back=cabin_box("Sculpted bucket seat back",(-.70,y,1.255),(.13,.28,.30),leather,.045)
        back.rotation_euler[1]=math.radians(-8)
        cabin_box("Integrated leather headrest",(-.77,y,1.42),(.13,.23,.105),leather,.04)
        cabin_box("Seat centre insert",(-.70,y,1.255),(.016,.12,.20),carbon,.008)
    cabin_box("S550 dashboard",(.27,0,1.205),(.22,.94,.13),interior_black,.035)
    cabin_box("Leather dashboard brow",(.20,0,1.265),(.12,.90,.03),leather,.012)
    cabin_box("Infotainment display",(.12,0,1.235),(.018,.21,.095),carbon,.006)
    cabin_box("Centre console",(-.08,0,1.15),(.68,.24,.09),leather,.025)
    cabin_box("Gear selector",(.12,0,1.22),(.07,.07,.09),interior_black,.012)
    for side in (-1,1):
        cabin_box("Black leather door card",(-.18,side*.49,1.14),(.88,.04,.17),leather,.02)
        cabin_box("Door armrest",(-.15,side*.515,1.22),(.34,.045,.03),interior_black,.01)
    for y in (-.25,0,.25):
        bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=.05,depth=.018,location=(.19,y,1.285),rotation=(0,math.radians(90),0))
        bpy.context.object.name="Mustang instrument gauge"
        bpy.context.object.data.materials.append(black)
    bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=16,location=(.19,-.25,1.235),rotation=(0,math.radians(90),0))
    steering=bpy.context.object; steering.name="Leather GT steering wheel"
    steering.scale=(.13,.13,.022); steering.data.materials.append(leather)
    sphere_detail("Steering wheel centre",(.19,-.25,1.235),(.028,.032,.032),chrome)

    # Twin broad satin-black over-the-top stripes. Their height follows the
    # sculpted center crown of each body section so they sit on the paint,
    # rather than floating above or cutting through the hood and fastback.
    stripe_color=(.004,.006,.009)
    import re
    stripe_names={"red":(.72,.018,.012),"blue":(.025,.12,.72),"black":(.018,.022,.028),"white":(.88,.9,.92),"yellow":(1.0,.62,.015),"green":(.025,.34,.07),"orange":(.95,.22,.025),"purple":(.28,.06,.55),"silver":(.55,.58,.62),"gold":(.72,.48,.08)}
    stripe_match=re.search(r"secondary\s+(?:color\s+)?(red|blue|black|white|yellow|green|orange|purple|silver|gold)",request_text)
    if stripe_match: stripe_color=stripe_names[stripe_match.group(1)]
    stripe_mat=mat_new("Secondary colour wide GT racing stripes",stripe_color,.48,.25)
    def add_stripes(name, stations, crown_offset=.015):
        for side in (-1,1):
            verts=[]
            for x,z in stations:
                center=side*.205
                half_width=.082
                surface_z=z+crown_offset+.012
                verts.extend([(x,center-half_width,surface_z),(x,center+half_width,surface_z)])
            faces=[]
            for i in range(len(stations)-1):
                a=i*2
                faces.append((a,a+1,a+3,a+2))
            me=bpy.data.meshes.new(name+" mesh")
            me.from_pydata(verts,[],faces)
            me.materials.append(stripe_mat)
            me.update()
            ob=bpy.data.objects.new(name,me)
            bpy.context.collection.objects.link(ob)
            sol=ob.modifiers.new("Painted stripe clearcoat","SOLIDIFY")
            sol.thickness=.004
            bevel=ob.modifiers.new("Soft painted stripe edges","BEVEL")
            bevel.width=.006
            bevel.segments=2
    add_stripes("Wide black hood racing stripes",[
        (2.48,.955),(2.28,1.05),(2.05,1.105),(1.75,1.135),
        (1.40,1.15),(1.05,1.17),(.88,1.17)],.015)
    add_stripes("Wide black fastback roof stripes",[
        (.72,1.34),(.62,1.40),(.48,1.49),(.30,1.51),
        (-.10,1.60),(-.52,1.61),(-.92,1.56),
        (-1.18,1.43),(-1.38,1.27)],.015)
    add_stripes("Wide black rear deck stripes",[
        (-1.48,1.15),(-1.72,1.14),(-2.05,1.12),
        (-2.35,1.05),(-2.48,1.02)],.015)

    # 2018 facelift front end: broad hexagonal upper grille, lower intake,
    # narrow swept-back headlamps, and sculpted lower splitter.
    panel("Large hexagonal upper grille",[(2.575,-.70,.73),(2.575,.70,.73),
        (2.575,.53,1.015),(2.575,-.53,1.015)],black,.035)
    panel("Wide lower trapezoid intake",[(2.59,-.76,.43),(2.59,.76,.43),
        (2.59,.67,.70),(2.59,-.67,.70)],black,.035)
    for side in (-1,1):
        # Headlights sit at the outer corners, narrow and swept toward fenders.
        panel("2018 swept LED headlight",[(2.59,side*.47,.88),(2.59,side*.75,.86),
             (2.49,side*.72,1.075),(2.49,side*.52,1.09)],black,.018)
        for k in range(3):
            yy=side*(.54+k*.065)
            tube("Triple LED headlight bar",[(2.61,yy,.89),(2.61,yy,1.02)],white,.012)
        # Fog/DRL pockets and front fender sculpting.
        panel("Outer bumper air curtain",[(2.56,side*.73,.48),(2.56,side*.88,.50),
             (2.48,side*.86,.78),(2.48,side*.74,.78)],black,.025)
        tube("Hood character crease",[(2.48,side*.16,.98),(1.95,side*.27,1.14),
             (1.25,side*.37,1.16),(.95,side*.40,1.13)],paint,.022)
        panel("Hood heat extractor",[(1.10,side*.25,1.17),(1.48,side*.25,1.16),
             (1.48,side*.47,1.14),(1.10,side*.47,1.15)],black,.009)
        for k in range(4):
            tube("Hood vent louver",[(1.16+k*.07,side*.27,1.18),(1.16+k*.07,side*.45,1.16)],chrome,.006)

    # Grille honeycomb plus an original Corner Bot shield emblem.
    for row in range(4):
        z=.77+row*.055
        for col in range(11):
            y=-.48+col*.096+(row%2)*.045
            if abs(y)<.51:
                tube("Grille honeycomb cell",[(2.603,y-.025,z),(2.603,y,z+.022),(2.603,y+.025,z)],chrome,.006)
    shield_points=[(2.612,-.105,.94),(2.612,.105,.94),(2.612,.09,.82),
                   (2.612,0,.785),(2.612,-.09,.82),(2.612,-.105,.94)]
    tube("Original Corner Bot shield outline",shield_points,chrome,.012)
    badge("CB",(2.616,-.065,.845),(math.radians(90),0,math.radians(90)),.105,white)
    tube("Front lower splitter",[(2.53,-.86,.34),(2.68,-.58,.31),(2.70,0,.30),(2.68,.58,.31),(2.53,.86,.34)],black,.045)

    # Rear fascia, sequential tri-bar lamps, GT diffuser and quad exhaust.
    panel("Rear black valance",[(-2.625,-.72,.39),(-2.625,.72,.39),(-2.625,.66,.68),(-2.625,-.66,.68)],black,.025)
    for side in (-1,1):
        panel("2018 tri-bar rear lamp",[
            (-2.63,side*.35,.79),(-2.63,side*.60,.79),
            (-2.63,side*.60,1.105),(-2.63,side*.35,1.105)],black,.018)
        for k in range(3):
            y=side*(.39+k*.065)
            tube("Red sequential tri-bar", [(-2.65,y,.82),(-2.65,y,1.075)],red,.018)
        for off in (-.13,.13):
            bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.075,depth=.12,
                location=(-2.60,side*(.43+off),.40),rotation=(0,math.radians(90),0))
            ex=bpy.context.object; ex.name="Quad exhaust polished tip"; ex.data.materials.append(chrome)
    tube("GT decklid spoiler",[(-2.12,-.70,1.05),(-2.30,-.40,1.10),(-2.32,0,1.11),(-2.30,.40,1.10),(-2.12,.70,1.05)],black,.035)
    tube("Rear diffuser lower edge",[(-2.62,-.80,.30),(-2.70,0,.26),(-2.62,.80,.30)],black,.04)
    badge("CB",(-2.66,-.13,.95),(math.radians(90),0,math.radians(90)),.15,chrome)
    if "flag" in request_text:
        flag_mat=mat_new("Custom flag fabric",(.025,.12,.72),0,.72)
        tube("Roof flag pole",[(-.10,0,1.60),(-.10,0,2.02)],chrome,.012)
        panel("Optional roof flag",[(-.10,0,1.98),(-.10,0,1.72),(-.10,-.42,1.82),(-.10,-.42,2.04)],flag_mat,.006)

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



def build_city(request_text):
    """Create a coherent procedural city block with roads, towers and facade detail."""
    import random
    rng = random.Random(62828)
    road = mat_new("Asphalt",(.045,.052,.061),0,.92)
    concrete = mat_new("Sidewalk concrete",(.28,.29,.30),0,.82)
    glass = mat_new("Tower curtain-wall glass",(.035,.12,.19),.38,.19)
    steel = mat_new("Facade steel",(.16,.19,.22),.72,.3)
    warm = mat_new("Lit office windows",(.95,.62,.22),.12,.28)
    white = mat_new("Road markings",(.82,.83,.78),0,.7)
    def cube(name,loc,scale,mat,bevel=0):
        bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
        ob=bpy.context.object; ob.name=name; ob.dimensions=scale
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        ob.data.materials.append(mat)
        if bevel:
            mod=ob.modifiers.new("Architectural edge bevel","BEVEL"); mod.width=bevel; mod.segments=2
        return ob
    cube("City asphalt avenue",(0,0,-.12),(92,18,.24),road)
    for y in (-10.5,10.5):
        cube("Raised city sidewalk",(0,y,.02),(92,3,.28),concrete,.06)
    for x in range(-40,45,10):
        cube("Lane divider",(x,0,.012),(4,.16,.025),white)
    for side in (-1,1):
        for index,x in enumerate(range(-30,31,20)):
            width=rng.uniform(6,9); depth=rng.uniform(7,11)
            height=rng.uniform(14,38)
            y=side*rng.uniform(17,21)
            base=.1
            cube("Skyscraper structural core",(x,y,base+height/2),(width,depth,height),steel,.12)
            # Four facade faces are tiled with inset window panels, attached to the tower envelope.
            floors=max(4,int(height/4.5))
            cols=max(3,int(width/1.8))
            for floor in range(floors):
                z=base+2.0+floor*4.2
                for col in range(cols):
                    wx=x-width/2+.65+col*(width-1.3)/max(1,cols-1)
                    for face_y in (y-depth/2-.012,y+depth/2+.012):
                        cube("Skyscraper facade window",(wx,face_y,z),(.95,.035,2.25),warm if rng.random()<.035 else glass)
            for floor in range(floors):
                z=base+1.5+floor*3.0
                for col in range(2):
                    wy=y-depth/2+.8+col*(depth-1.6)
                    for face_x in (x-width/2-.012,x+width/2+.012):
                        cube("Tower side window",(face_x,wy,z),(.035,.95,2.25),glass)
            cube("Skyscraper rooftop crown",(x,y,base+height+.45),(width+.35,depth+.35,.9),steel,.08)
            if height>30:
                cube("Rooftop antenna mast",(x,y,base+height+2.2),(.12,.12,3.5),steel)
    # Streetlights are built from poles and attached lamp heads.
    for x in range(-35,36,14):
        for side in (-1,1):
            y=side*9.2
            tube("Streetlight pole",[(x,y,.1),(x,y,5.2),(x,y-side*1.1,5.5)],steel,.065)
            sphere_detail("Streetlight lamp",(x,y-side*1.1,5.5),(.24,.12,.09),warm)



def add_photo_collection(plan):
    """Download and pack verified source photographs as large image cards."""
    import urllib.request
    from urllib.parse import urlsplit
    photos=plan.get("photos",[])
    if not photos: raise RuntimeError("Photo collection contains no images")
    positions=[(-4.25,6.25),(0,6.25),(4.25,6.25),(-4.25,2.05),(0,2.05),(4.25,2.05)]
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,.28,4.15))
    board=bpy.context.object;board.name="Photo collection gallery board";board.scale=(13.0,.22,9.25)
    board.data.materials.append(mat_new("Gallery matte background",(.018,.023,.032),.12,.58))
    frame_mat=mat_new("Photo frame",(.12,.15,.19),.55,.28)
    label_mat=mat_new("Photo label text",(.88,.91,.96),0,.5)
    source_mat=mat_new("Photo attribution text",(.58,.64,.72),0,.7)
    loaded=0
    for index,photo in enumerate(photos[:6]):
        url=photo.get("imageUrl","")
        parsed=urlsplit(url)
        if parsed.scheme!="https" or parsed.hostname not in {"upload.wikimedia.org","commons.wikimedia.org","thumb.wikimedia.org"}:
            print("Skipping unapproved photo host:",parsed.hostname);continue
        try:
            request=urllib.request.Request(url,headers={"User-Agent":"CornerBotAI/1.0 (photo collection)"})
            with urllib.request.urlopen(request,timeout=35) as response:
                final_url=urlsplit(response.geturl())
                if final_url.scheme!="https" or final_url.hostname not in {"upload.wikimedia.org","thumb.wikimedia.org"}:
                    print("Skipping photograph redirected to unapproved host:",final_url.hostname);continue
                payload=response.read(8*1024*1024+1)
            if len(payload)>8*1024*1024 or len(payload)<4096:
                print("Skipping photograph with invalid file size:",photo.get("title"));continue
            image_path=Path("/tmp")/("cornerbot-photo-%02d"%index);image_path.write_bytes(payload)
            image=bpy.data.images.load(str(image_path),check_existing=False)
            if min(image.size)<300:
                bpy.data.images.remove(image)
                print("Skipping tiny or invalid image:",photo.get("title"));continue
            image.name=str(photo.get("title","Photograph"))[:100];image.pack()
        except Exception as error:
            print("Skipping unreadable photograph",photo.get("title"),str(error));continue
        x,z=positions[loaded];loaded+=1
        mw,mh=3.72,2.12;aspect=image.size[0]/max(1,image.size[1])
        if aspect>=mw/mh:width,height=mw,mw/aspect
        else:width,height=mh*aspect,mh
        mesh=bpy.data.meshes.new("Photograph image mesh")
        mesh.from_pydata([(-width/2,0,-height/2),(width/2,0,-height/2),(width/2,0,height/2),(-width/2,0,height/2)],[],[(0,1,2,3)])
        uv=mesh.uv_layers.new(name="UVMap")
        for li,coord in zip(mesh.polygons[0].loop_indices,[(0,0),(1,0),(1,1),(0,1)]):uv.data[li].uv=coord
        card=bpy.data.objects.new("Photograph · "+str(photo.get("view","Photo")),mesh);bpy.context.collection.objects.link(card);card.location=(x,.12,z)
        material=bpy.data.materials.new("Photograph texture "+str(loaded));material.use_nodes=True;nodes=material.node_tree.nodes;nodes.clear()
        out=nodes.new("ShaderNodeOutputMaterial");emission=nodes.new("ShaderNodeEmission");texture=nodes.new("ShaderNodeTexImage");texture.image=image
        material.node_tree.links.new(texture.outputs["Color"],emission.inputs["Color"]);material.node_tree.links.new(emission.outputs["Emission"],out.inputs["Surface"]);mesh.materials.append(material)
        for name,loc,scale in [("top",(x,-.015,z+height/2+.035),(width+.09,.045,.07)),("bottom",(x,-.015,z-height/2-.035),(width+.09,.045,.07)),("left",(x-width/2-.035,-.015,z),(.07,.045,height)),("right",(x+width/2+.035,-.015,z),(.07,.045,height))]:
            bpy.ops.mesh.primitive_cube_add(size=1,location=loc);bar=bpy.context.object;bar.name="Photo frame "+name;bar.scale=scale;bar.data.materials.append(frame_mat)
        bpy.ops.object.text_add(location=(x-width/2,-.09,z-height/2-.24),rotation=(math.radians(90),0,0))
        label=bpy.context.object;label.name="Photo label";label.data.body=(str(photo.get("view","Photo"))+" · "+str(photo.get("title","")))[:62];label.data.size=.13;label.data.extrude=.001;label.data.materials.append(label_mat)
        bpy.ops.object.text_add(location=(x-width/2,-.09,z-height/2-.40),rotation=(math.radians(90),0,0))
        source=bpy.context.object;source.name="Photo source and license";source.data.body=(str(photo.get("license","See source page"))+" · "+str(photo.get("author","")))[:78];source.data.size=.065;source.data.materials.append(source_mat)
    if loaded==0: raise RuntimeError("None of the selected source photographs could be decoded as valid images")
    print("Photo gallery contains",loaded,"verified photographs")


def import_reconstructed_mesh(mesh_path):
    """Import an image-to-3D mesh, normalize it, and return its dimensions."""
    path = Path(mesh_path)
    if not path.is_file() or path.stat().st_size < 1024:
        raise RuntimeError("Image-to-3D output mesh is missing or empty")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = [obj for obj in bpy.data.objects if obj not in before]
    meshes = [obj for obj in imported if obj.type == "MESH" and len(obj.data.vertices)]
    for obj in imported:
        if obj not in meshes:
            bpy.data.objects.remove(obj, do_unlink=True)
    if not meshes:
        raise RuntimeError("Image-to-3D output contained no mesh geometry")
    bpy.context.view_layer.update()
    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    mins = [min(point[axis] for point in points) for axis in range(3)]
    maxs = [max(point[axis] for point in points) for axis in range(3)]
    dimensions = [maxs[i] - mins[i] for i in range(3)]
    longest = max(dimensions)
    if not math.isfinite(longest) or longest < 1e-5:
        raise RuntimeError("Image-to-3D mesh has invalid dimensions")
    scale = 4.8 / longest
    root = bpy.data.objects.new("Image-to-3D reconstructed mesh", None)
    bpy.context.collection.objects.link(root)
    for obj in meshes:
        world_matrix = obj.matrix_world.copy()
        obj.parent = root
        obj.matrix_world = world_matrix
        obj.name = "Reconstructed geometry · " + obj.name[:54]
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    root.scale = (scale, scale, scale)
    root.location = (-((mins[0] + maxs[0]) * .5) * scale,
                     -((mins[1] + maxs[1]) * .5) * scale,
                     -mins[2] * scale)
    bpy.context.view_layer.update()
    normalized = [value * scale for value in dimensions]
    print("Imported image-to-3D mesh with", sum(len(obj.data.vertices) for obj in meshes),
          "vertices; normalized dimensions:", normalized)
    return {"root": root, "dimensions": normalized}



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
    vehicle_words = ("car","mustang","vehicle","automobile","coupe","sports car","truck","sedan","suv","pickup","convertible","ssc","ultimate aero","aero tt","nissan","volvo","bmw","audi","toyota","honda","mercedes","porsche","ferrari","lamborghini","hyundai","kia","mazda","subaru","tesla","lexus","skoda","škoda","renault","peugeot","opel","fiat")
    city = any(word in request_text for word in ("city","skyline","skyscraper","downtown","urban district","cityscape","metropolis"))
    vehicle = any(word in request_text for word in vehicle_words)
    is_2018_s550 = "mustang" in request_text and ("2018" in request_text or "s550" in request_text)
    is_ssc_aero = ("ssc" in request_text and ("ultimate aero" in request_text or "aero tt" in request_text)) or "ultimate aero tt" in request_text
    image_mesh_info = None
    if args.image_mesh:
        try:
            image_mesh_info = import_reconstructed_mesh(args.image_mesh)
        except Exception as error:
            print("Image-to-3D mesh import failed; using the vision-guided Blender geometry fallback:", str(error))
    if image_mesh_info is None:
        # Legacy photo-board jobs are routed to real geometry, never picture cards.
        if city:
            build_city(request_text)
        elif vehicle:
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
            if is_2018_s550:
                if "yellow" not in request_text and "gold" not in request_text:
                    body_color = [1.0, 0.72, 0.025, 1.0]
                build_2018_mustang_s550(body_color, request_text)
            else:
                build_curved_car(body_color, plan.get("vehicle_profile"), request_text)
        else:
            for spec in plan.get("objects", []):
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
    if image_mesh_info:
        dims = image_mesh_info["dimensions"]
        camera_target = [0, 0, max(.35, dims[2] * .46)]
        camera_location = [6.8, -8.8, max(2.5, dims[2] * 1.15)]
    elif city:
        camera_location = [58,-72,58]
        camera_target = [0,0,10]
    elif is_ssc_aero:
        camera_location = [7.2,-9.4,4.0]
        camera_target = [0,0,.78]
    elif is_2018_s550:
        camera_location = [7.4, -8.8, 3.65]
        camera_target = [0, 0, 0.82]
    else:
        camera_location = camera_spec.get("location", [7, -9, 7])
        camera_target = camera_spec.get("target", [0, 0, 0.72] if vehicle else [0, 0, 0])
    bpy.ops.object.camera_add(location=camera_location)
    camera = bpy.context.object
    camera.name = "Corner Bot camera"
    camera.rotation_euler = (Vector(camera_target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 54 if (image_mesh_info or is_2018_s550 or is_ssc_aero) else 48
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
