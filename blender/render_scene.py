"""Build and render a validated Corner Bot scene plan in Blender."""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector


def fit_camera_to_model(camera, fallback_target):
    bounds_min = Vector((float("inf"), float("inf"), float("inf")))
    bounds_max = Vector((float("-inf"), float("-inf"), float("-inf")))
    found = False
    for obj in bpy.context.scene.objects:
        if obj.name == "Studio ground" or obj.type not in {"MESH", "CURVE", "FONT"}:
            continue
        try:
            corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
        except Exception:
            continue
        for corner in corners:
            found = True
            for axis in range(3):
                bounds_min[axis] = min(bounds_min[axis], corner[axis])
                bounds_max[axis] = max(bounds_max[axis], corner[axis])
    if not found:
        return Vector(fallback_target)
    target = (bounds_min + bounds_max) * 0.5
    radius = max((bounds_max - bounds_min).length * 0.5, 0.5)
    direction = camera.location - Vector(fallback_target)
    if direction.length < 0.001:
        direction = Vector((1.0, -1.3, 0.9))
    direction.normalize()
    half_fov = max(camera.data.angle * 0.5, math.radians(8))
    distance = radius / max(math.sin(half_fov), 0.08) * 1.22
    camera.location = target + direction * distance
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    return target


def arguments():
    argv = sys.argv
    values = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--blend-out", required=True)
    parser.add_argument("--preview-out", required=True)
    parser.add_argument("--glb-out", required=True)
    parser.add_argument("--reference-images", default=None, help="JSON manifest of temporary in-Blender modeling guide photos")
    parser.add_argument("--model-file", default=None, help="Downloaded original public GLB model")
    parser.add_argument("--model-manifest", default=None, help="Source and licence metadata for imported model")
    return parser.parse_args(values)


def add_reference_images(manifest_path):
    """Load real reference photos into Blender as persistent viewport guides."""
    if not manifest_path:
        return None
    manifest = Path(manifest_path)
    if not manifest.is_file():
        raise RuntimeError("Reference image manifest is missing")
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    collection = bpy.data.collections.new("REAL-WORLD PHOTO REFERENCES")
    bpy.context.scene.collection.children.link(collection)
    loaded = 0
    for index, entry in enumerate(entries[:8]):
        image_path = Path(entry.get("path", ""))
        if not image_path.is_file():
            continue
        image = bpy.data.images.load(str(image_path), check_existing=True)
        title = str(entry.get("title", "Photo reference"))[:48]
        label = title.lower()
        # Place the images around the vehicle in the modeling viewport.
        # They remain in the editable .blend as viewport guides, but never render or export.
        if "interior" in label or "dashboard" in label or "cockpit" in label:
            location, rotation = (0.0, 2.8, 2.0), (math.radians(90), 0.0, 0.0)
        elif "rear" in label or "back" in label:
            location, rotation = (-3.0, 0.0, 1.15), (0.0, math.radians(90), 0.0)
        elif "side" in label or "profile" in label:
            location, rotation = (0.0, -3.0, 1.15), (math.radians(90), 0.0, 0.0)
        else:
            location, rotation = (3.0, 0.0, 1.15), (0.0, math.radians(90), 0.0)
        bpy.ops.object.empty_add(type="IMAGE", location=location, rotation=rotation)
        guide = bpy.context.object
        guide.name = "TEMP PHOTO GUIDE %02d · %s" % (index + 1, title)
        guide.data = image
        guide.empty_display_size = 2.4
        guide.show_in_front = True
        guide.hide_render = True
        for owner in list(guide.users_collection):
            owner.objects.unlink(guide)
        collection.objects.link(guide)
        loaded += 1
    print("Loaded", loaded, "temporary photographs into Blender for geometry construction.")
    return collection


def remove_temporary_reference_images(collection):
    """Remove guide empties and their images so the deliverable contains only the model."""
    if collection is None:
        return
    images = []
    for obj in list(collection.objects):
        if obj.type == "EMPTY" and getattr(obj, "data", None) is not None:
            images.append(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.collections.remove(collection)
    for image in images:
        if image.users == 0:
            bpy.data.images.remove(image)
    print("Removed temporary photo guides; no reference images remain in the final scene.")


def make_material(spec, palette=None):
    material_spec = spec.get("material", {})
    color = material_spec.get("color", [0.35, 0.48, 0.7, 1.0])
    role = material_spec.get("role")
    if palette and role == "tertiary" and palette.get("tertiary") is None:
        color = palette.get("secondary") or palette.get("primary") or color
    elif palette and role in palette and palette[role] is not None:
        color = palette[role]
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


def _cross_section_point(axis, along, half_a, half_b, angle, offset_a=0.0, offset_b=0.0, exponent=2.0):
    c, s = math.cos(angle), math.sin(angle)
    a = math.copysign(abs(c) ** (2.0 / exponent), c) * half_a + offset_a
    b = math.copysign(abs(s) ** (2.0 / exponent), s) * half_b + offset_b
    if axis == "x":
        return (along, a, b)
    if axis == "y":
        return (a, along, b)
    return (a, b, along)


def _mesh_object(name, vertices, faces, smooth=False):
    mesh = bpy.data.meshes.new(name + " geometry")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    if bm.faces:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if smooth:
        for polygon in mesh.polygons:
            polygon.use_smooth = True
    return obj


def _build_loft(spec):
    axis, sections = spec.get("axis", "z"), spec["sections"]
    segments = 32
    exponent = 2.0 + 2.2 * float(spec.get("roundness", 0.65))
    vertices, faces = [], []
    for section in sections:
        along, half_a, half_b = section[:3]
        offset_a = section[3] if len(section) > 3 else 0.0
        offset_b = section[4] if len(section) > 4 else 0.0
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            vertices.append(_cross_section_point(axis, along, half_a, half_b, angle, offset_a, offset_b, exponent))
    for ring in range(len(sections) - 1):
        for j in range(segments):
            current = ring * segments + j
            next_ring = (ring + 1) * segments
            faces.append((current, ring * segments + (j + 1) % segments,
                          next_ring + (j + 1) % segments, next_ring + j))
    faces.append(tuple(reversed(range(segments))))
    last = (len(sections) - 1) * segments
    faces.append(tuple(last + j for j in range(segments)))
    return _mesh_object(spec["name"], vertices, faces, smooth=True)


def _build_extrusion(spec):
    axis, outline = spec.get("axis", "z"), spec["outline"]
    half_depth, count, vertices = float(spec["depth"]) * 0.5, len(outline), []
    for depth in (-half_depth, half_depth):
        for a, b in outline:
            if axis == "x":
                vertices.append((depth, a, b))
            elif axis == "y":
                vertices.append((a, depth, b))
            else:
                vertices.append((a, b, depth))
    faces = [tuple(reversed(range(count))), tuple(count + i for i in range(count))]
    for i in range(count):
        nxt = (i + 1) % count
        faces.append((i, nxt, count + nxt, count + i))
    return _mesh_object(spec["name"], vertices, faces, smooth=False)


def _build_lathe(spec):
    axis, profile = spec.get("axis", "z"), spec["profile"]
    segments, vertices, faces = int(spec.get("segments", 48)), [], []
    for along, radius in profile:
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            a, b = radius * math.cos(angle), radius * math.sin(angle)
            if axis == "x":
                vertices.append((along, a, b))
            elif axis == "y":
                vertices.append((a, along, b))
            else:
                vertices.append((a, b, along))
    for ring in range(len(profile) - 1):
        for j in range(segments):
            a = ring * segments + j
            b = ring * segments + (j + 1) % segments
            c = (ring + 1) * segments + (j + 1) % segments
            d = (ring + 1) * segments + j
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(segments))))
    last = (len(profile) - 1) * segments
    faces.append(tuple(last + j for j in range(segments)))
    return _mesh_object(spec["name"], vertices, faces, smooth=True)


def add_object(spec, palette=None):
    kind, location, name = spec["type"], spec["location"], spec["name"]
    rotation = [math.radians(value) for value in spec["rotation_degrees"]]
    if kind == "loft":
        obj = _build_loft(spec)
    elif kind == "extrusion":
        obj = _build_extrusion(spec)
    elif kind == "lathe":
        obj = _build_lathe(spec)
    elif kind == "mesh":
        obj = _mesh_object(name, spec["vertices"], spec["faces"], smooth=bool(spec.get("smooth", False)))
    elif kind == "curve":
        data = bpy.data.curves.new(name + " path", "CURVE")
        data.dimensions, data.resolution_u = "3D", 24
        data.bevel_depth, data.bevel_resolution = float(spec.get("bevel_depth", 0.015)), 5
        spline = data.splines.new("BEZIER")
        spline.bezier_points.add(len(spec["points"]) - 1)
        for point, coordinate in zip(spline.bezier_points, spec["points"]):
            point.co = coordinate
            point.handle_left_type = point.handle_right_type = "AUTO"
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
    else:
        if kind == "cube":
            bpy.ops.mesh.primitive_cube_add(size=1, location=location)
        elif kind == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.5, depth=1, location=location)
        elif kind == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=0.5, location=location)
        elif kind == "cone":
            bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=0.5, radius2=0.0, depth=1, location=location)
        elif kind == "torus":
            bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=24, location=location)
        elif kind == "plane":
            bpy.ops.mesh.primitive_plane_add(size=1, location=location)
        elif kind == "text":
            bpy.ops.object.text_add(location=location)
            bpy.context.object.data.body = spec["text"]
            bpy.context.object.data.extrude = 0.01
            bpy.context.object.data.bevel_depth = 0.002
        obj = bpy.context.object

    obj.name = name
    # Always apply transforms to mesh/curve objects too; previously their
    # location field was silently ignored, displacing custom components.
    obj.location = location
    obj.rotation_euler = rotation
    raw_scale = spec.get("scale", [1.0, 1.0, 1.0])
    if isinstance(raw_scale, (int, float)):
        raw_scale = [raw_scale, raw_scale, raw_scale]
    if not isinstance(raw_scale, (list, tuple)):
        raw_scale = [1.0, 1.0, 1.0]
    safe_scale = []
    for axis_index in range(3):
        try:
            value = float(raw_scale[axis_index])
        except (IndexError, TypeError, ValueError):
            value = 1.0
        if not math.isfinite(value) or value == 0:
            value = 1.0
        safe_scale.append(max(0.01, min(100.0, abs(value))))
    obj.scale = safe_scale
    material_spec = spec.get("material") or {}
    role = material_spec.get("role")
    if role in {"primary", "secondary", "tertiary"}:
        obj["cornerbot_color_role"] = role
    obj.data.materials.append(make_material(spec, palette))
    bevel_width = float(spec.get("bevel", 0))
    if bevel_width > 0 and obj.type == "MESH":
        modifier = obj.modifiers.new(name="Manufactured edge radii", type="BEVEL")
        modifier.width = bevel_width
        modifier.segments = 5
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


def build_curved_car(color, profile=None, request_text="", palette=None):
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
    secondary=tuple((palette or {}).get("secondary")[:3]) if (palette or {}).get("secondary") else (.025,.035,.05)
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

def build_2018_mustang_s550(color, request_text="", palette=None):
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
    stripe_color=tuple((palette or {}).get("secondary")[:3]) if (palette or {}).get("secondary") else (.004,.006,.009)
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




def apply_source_palette(imported, palette):
    """Apply selected palette only to untextured, semantically named materials."""
    if not isinstance(palette, dict):
        return
    roles = {
        "primary": palette.get("primary"),
        "secondary": palette.get("secondary"),
        "tertiary": palette.get("tertiary")
    }
    for obj in imported:
        if obj.type != "MESH":
            continue
        if not obj.data.materials:
            color = roles.get("primary") or (0.65,0.68,0.7,1)
            material = bpy.data.materials.new("Corner Bot Primary")
            material.diffuse_color = tuple(color)
            material.use_nodes = True
            shader = material.node_tree.nodes.get("Principled BSDF")
            if shader:
                shader.inputs["Base Color"].default_value = tuple(color)
            obj.data.materials.append(material)
        for material in obj.data.materials:
            if material is None or not material.use_nodes:
                continue
            name = material.name.lower()
            role = "primary"
            if any(word in name for word in ("trim","tire","rubber","interior","glass","metal")):
                role = "secondary"
            if any(word in name for word in ("accent","stripe","highlight","detail")):
                role = "tertiary"
            color = roles.get(role)
            if color is None:
                continue
            shader = material.node_tree.nodes.get("Principled BSDF")
            if not shader:
                continue
            base = shader.inputs.get("Base Color")
            # Preserve authored image textures; tint only plain material slots.
            if base and not base.is_linked:
                base.default_value = tuple(color)
                material.diffuse_color = tuple(color)

def import_cityjson(filepath):
    """Convert CityJSON city features into editable Blender mesh objects."""
    document=json.loads(Path(filepath).read_text(encoding="utf-8"))
    if document.get("type")!="CityJSON":
        raise RuntimeError("The downloaded city source is not a CityJSON document.")
    raw_vertices=document.get("vertices")
    city_objects=document.get("CityObjects")
    if not isinstance(raw_vertices,list) or not isinstance(city_objects,dict):
        raise RuntimeError("CityJSON is missing its vertices or CityObjects collection.")
    transform=document.get("transform") or {}
    scale=transform.get("scale",[1.0,1.0,1.0])
    translate=transform.get("translate",[0.0,0.0,0.0])
    if len(scale)<3 or len(translate)<3:
        raise RuntimeError("CityJSON coordinate transform is incomplete.")
    world_vertices=[]
    for vertex in raw_vertices:
        if not isinstance(vertex,list) or len(vertex)<3:
            world_vertices.append(None)
            continue
        world_vertices.append(tuple(float(vertex[i])*float(scale[i])+float(translate[i]) for i in range(3)))
    valid=[vertex for vertex in world_vertices if vertex is not None]
    if not valid:
        raise RuntimeError("CityJSON contains no valid 3D vertices.")
    # Rebase projected/geospatial coordinates near the origin. This keeps
    # Blender precision stable while preserving relative dimensions.
    origin=tuple(min(vertex[i] for vertex in valid) for i in range(3))
    local_vertices=[tuple(vertex[i]-origin[i] for i in range(3)) if vertex is not None else None
                    for vertex in world_vertices]

    groups={}
    def geometry_surfaces(geometry):
        kind=str(geometry.get("type",""))
        boundaries=geometry.get("boundaries")
        if not isinstance(boundaries,list):
            return []
        if kind in ("MultiSurface","CompositeSurface"):
            return boundaries
        if kind in ("Solid","CompositeSolid"):
            return [surface for shell in boundaries if isinstance(shell,list)
                    for surface in shell]
        if kind=="MultiSolid":
            return [surface for solid in boundaries if isinstance(solid,list)
                    for shell in solid if isinstance(shell,list)
                    for surface in shell]
        return []

    face_count=0
    for object_id, city_object in city_objects.items():
        if not isinstance(city_object,dict):
            continue
        object_class=str(city_object.get("type","GenericCityObject"))
        geometries=[g for g in city_object.get("geometry",[]) if isinstance(g,dict)]
        supported=[g for g in geometries if g.get("type") in (
            "MultiSurface","CompositeSurface","Solid","CompositeSolid","MultiSolid")]
        if not supported:
            continue
        def lod_value(geometry):
            try:
                return float(geometry.get("lod",0))
            except (TypeError,ValueError):
                return 0.0
        highest_lod=max(lod_value(g) for g in supported)
        # CityJSON can store several LOD versions for one building. Import only
        # the highest published LOD so the same building is not duplicated.
        selected=[g for g in supported if lod_value(g)==highest_lod]
        group=groups.setdefault(object_class,{"vertices":[],"faces":[],"vertex_map":{}})
        for geometry in selected:
            for surface in geometry_surfaces(geometry):
                if not isinstance(surface,list) or not surface or not isinstance(surface[0],list):
                    continue
                ring=surface[0]
                if len(ring)>3 and ring[0]==ring[-1]:
                    ring=ring[:-1]
                if len(ring)<3:
                    continue
                face=[]
                valid_face=True
                for source_index in ring:
                    try:
                        source_index=int(source_index)
                        point=local_vertices[source_index]
                    except (TypeError,ValueError,IndexError):
                        valid_face=False
                        break
                    if point is None:
                        valid_face=False
                        break
                    if source_index not in group["vertex_map"]:
                        group["vertex_map"][source_index]=len(group["vertices"])
                        group["vertices"].append(point)
                    face.append(group["vertex_map"][source_index])
                if valid_face and len(set(face))>=3:
                    group["faces"].append(face)
                    face_count+=1
                    if face_count>2_000_000:
                        raise RuntimeError("CityJSON tile exceeds the safe 3D face limit.")
    if not face_count:
        raise RuntimeError("No supported CityJSON surface geometry could be imported.")

    material_colors={
        "Building":(0.52,0.55,0.59,1.0),
        "BuildingPart":(0.58,0.60,0.63,1.0),
        "Road":(0.105,0.12,0.14,1.0),
        "Railway":(0.18,0.19,0.21,1.0),
        "WaterBody":(0.035,0.19,0.36,1.0),
        "Bridge":(0.39,0.42,0.45,1.0),
        "PlantCover":(0.12,0.25,0.10,1.0),
        "SolitaryVegetationObject":(0.10,0.28,0.11,1.0),
        "LandUse":(0.22,0.29,0.16,1.0)
    }
    imported=[]
    for object_class, data in groups.items():
        if not data["faces"]:
            continue
        mesh=bpy.data.meshes.new("CityJSON "+object_class+" mesh")
        mesh.from_pydata(data["vertices"],[],data["faces"])
        mesh.validate(verbose=False,clean_customdata=True)
        mesh.update(calc_edges=True)
        bm=bmesh.new()
        bm.from_mesh(mesh)
        if bm.faces:
            bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        obj=bpy.data.objects.new("CityJSON "+object_class,mesh)
        bpy.context.collection.objects.link(obj)
        obj["CityJSON class"]=object_class
        obj["Source feature count"]=sum(
            1 for value in city_objects.values()
            if isinstance(value,dict) and str(value.get("type","GenericCityObject"))==object_class
        )
        color=material_colors.get(object_class,(0.48,0.50,0.53,1.0))
        material=bpy.data.materials.new("CityJSON "+object_class+" material")
        material.diffuse_color=color
        material.use_nodes=True
        shader=material.node_tree.nodes.get("Principled BSDF")
        if shader:
            shader.inputs["Base Color"].default_value=color
            shader.inputs["Roughness"].default_value=0.82
        mesh.materials.append(material)
        imported.append(obj)
    if not imported:
        raise RuntimeError("CityJSON geometry could not be converted into Blender meshes.")
    scene=bpy.context.scene
    metadata=document.get("metadata") or {}
    scene["CityJSON source reference system"]=str(metadata.get("referenceSystem","not specified"))
    scene["CityJSON original vertex count"]=len(raw_vertices)
    scene["CityJSON imported surface count"]=face_count
    print("Imported CityJSON features:",len(imported),"mesh groups;",face_count,"surfaces")
    print("CityJSON coordinate origin:",origin)
    return imported


def import_source_model(filepath, model_format):
    """Import a user-supplied model format and return its newly created objects."""
    model_format = str(model_format or Path(filepath).suffix.lstrip(".")).lower()
    bpy.ops.object.select_all(action="DESELECT")

    if model_format in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=filepath)
    elif model_format == "fbx":
        if not hasattr(bpy.ops.import_scene, "fbx"):
            raise RuntimeError("This Blender build does not include the FBX importer.")
        bpy.ops.import_scene.fbx(filepath=filepath)
    elif model_format == "obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=filepath)
        elif hasattr(bpy.ops.import_scene, "obj"):
            bpy.ops.import_scene.obj(filepath=filepath)
        else:
            raise RuntimeError("This Blender build does not include the OBJ importer.")
    elif model_format == "stl":
        if hasattr(bpy.ops.wm, "stl_import"):
            bpy.ops.wm.stl_import(filepath=filepath)
        elif hasattr(bpy.ops.import_mesh, "stl"):
            bpy.ops.import_mesh.stl(filepath=filepath)
        else:
            raise RuntimeError("This Blender build does not include the STL importer.")
    elif model_format == "ply":
        if hasattr(bpy.ops.wm, "ply_import"):
            bpy.ops.wm.ply_import(filepath=filepath)
        elif hasattr(bpy.ops.import_mesh, "ply"):
            bpy.ops.import_mesh.ply(filepath=filepath)
        else:
            raise RuntimeError("This Blender build does not include the PLY importer.")
    elif model_format == "dae":
        if not hasattr(bpy.ops.wm, "collada_import"):
            raise RuntimeError("This Blender build does not include the COLLADA/DAE importer.")
        bpy.ops.wm.collada_import(filepath=filepath)
    else:
        raise RuntimeError("Unsupported uploaded model format: ." + model_format)

    imported = list(bpy.context.selected_objects)
    if not imported:
        imported = [obj for obj in bpy.context.scene.objects if obj.type in {"MESH", "CURVE", "EMPTY"}]
    return imported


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

    # Prefer importing the original licensed model file. Do not silently replace
    # a failed source search with AI-invented geometry.
    reference_collection = None
    if args.model_file and Path(args.model_file).is_file():
        source = json.loads(Path(args.model_manifest).read_text(encoding="utf-8")) if args.model_manifest else {}
        model_format = str(source.get("format") or Path(args.model_file).suffix.lstrip(".")).lower()
        if model_format == "cityjson":
            imported = import_cityjson(args.model_file)
        else:
            imported = import_source_model(args.model_file, model_format)
        if not any(obj.type == "MESH" for obj in imported):
            raise RuntimeError("The downloaded source model imported without editable mesh geometry.")
        scene = bpy.context.scene
        scene["CornerBot source"] = str(source.get("source","Unknown"))
        scene["Source asset"] = str(source.get("title","Downloaded 3D model"))
        scene["Source page"] = str(source.get("assetPage",""))
        scene["Asset licence"] = str(source.get("license","Not supplied"))
        if source.get("attribution"):
            scene["Required attribution"] = str(source.get("attribution"))
        if source.get("sourceNote"):
            scene["Source notes"] = str(source.get("sourceNote"))
        scene["Model match score"] = float(source.get("matchScore",0))
        for obj in imported:
            obj["CornerBot source asset"] = str(source.get("title","Downloaded 3D model"))
        apply_source_palette(imported, plan.get("palette"))
        scene["Corner Bot primary color"] = str(plan.get("palette",{}).get("primary",""))
        scene["Corner Bot secondary color"] = str(plan.get("palette",{}).get("secondary",""))
        scene["Corner Bot tertiary color"] = str(plan.get("palette",{}).get("tertiary",""))
        print("Imported original model:", source.get("title"), "from", source.get("source"))
        print("Licence:", source.get("license"), "| match score:", source.get("matchScore"))
    else:
        raise RuntimeError("No verified public source model was downloaded. Refusing to generate a substitute.")

    # Imported source geometry and its existing materials/textures are preserved.

    floor = None
    # Complete environments already contain their own ground; an added studio
    # plane can cut through a city, beach, terrain or other full scene.
    is_environment = str(source.get("category", "")).lower() == "environment"
    if plan.get("ground", True) and not is_environment:
        bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.02))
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
    camera.data.lens = 50
    camera_target = fit_camera_to_model(camera, camera_target)
    bpy.context.scene.camera = camera

    # Scale the studio rig to the imported asset bounds. Fixed-size lights
    # work for a small prop but barely illuminate a full city or beach scene.
    bounds = []
    for obj in bpy.context.scene.objects:
        if obj.type in {"MESH", "CURVE"} and obj.name != "Studio ground":
            try:
                bounds.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
            except Exception:
                pass
    if bounds:
        span = max((max(v[i] for v in bounds) - min(v[i] for v in bounds) for i in range(3)), default=4.0)
        light_scale = max(1.0, min(18.0, span / 4.0))
    else:
        light_scale = 1.0
    power_scale = light_scale * light_scale
    add_area_light("Key light", (4*light_scale, -5*light_scale, 8*light_scale), min(18000, 1250*power_scale), 6*light_scale, camera_target)
    add_area_light("Fill light", (-5*light_scale, -2*light_scale, 4*light_scale), min(12000, 750*power_scale), 5*light_scale, camera_target)
    add_area_light("Rim light", (1*light_scale, 5*light_scale, 6*light_scale), min(16000, 1100*power_scale), 4*light_scale, camera_target)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 80
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.filepath = args.preview_out

    world = scene.world or bpy.data.worlds.new("Corner Bot world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = tuple(plan.get("background_color", [0.018, 0.022, 0.03, 1]))
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    scene.render.image_settings.color_mode = "RGBA"
    # Imported OBJ/FBX/DAE assets may reference textures extracted beside the
    # source file. Pack them into the .blend so the project stays portable.
    try:
        bpy.ops.file.pack_all()
        print("Packed imported textures and image assets into the .blend project.")
    except Exception as error:
        print("Texture packing warning:", error)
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
