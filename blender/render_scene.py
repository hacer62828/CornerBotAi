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
        if obj.type == "MESH" and obj.name != "Studio ground":
            obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=args.glb_out, export_format="GLB", use_selection=True)


if __name__ == "__main__":
    main()
