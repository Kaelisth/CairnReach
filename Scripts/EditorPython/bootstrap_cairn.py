"""Run as a Python file in the UE 5.5 level editor; run again after R16 import."""
import json
import math
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import unreal

PROJECT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
SCRIPTS = str(PROJECT / "Scripts" / "EditorPython")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from cairn_audio import ensure_footstep_audio, ensure_surface_materials
from cairn_materials import build_materials

MAP = "/Game/Cairn/Maps/L_CairnReach"
TEMPLATE = "/Engine/Maps/Templates/OpenWorld"
MATS = "/Game/Cairn/Materials"
BIOMES = ("CirqueForest", "BraidedValley", "BasaltGorge", "HeathMeadow", "CoastalCliffs")
WEATHER = {"Wetness": 0.08, "Puddles": 0.0, "WindSpeed": 2.0, "Gust": 0.12}
TEXTURE_ID = "mossy_rock"
GRID = {(254 * x, 254 * y) for x in range(32) for y in range(8)}
IMPORT_STEPS = (
    "1. 在新建项目地图的 World Partition 窗口加载示例地形区域；仅在项目地图中移除模板 Landscape 和它的 proxies。",
    "2. Landscape → Manage → New → Import from File：选择 ContentSource/dem/cairn_reach.r16；"
    "输入 8129×2033、127 quads、每轴 2 sections、32×8 components；Enable Edit Layers 开，Flip Y 关。"
    "XY Scale = 98.42519685，旋转归零，Z Scale 与中心 Location 取同名 JSON 的 ue_import 字段。",
    "3. 点击 Import，保存地图及外部 Actor，然后再次运行本脚本。"
)


def prop(obj, name, value):
    if obj.get_editor_property(name) != value:
        obj.modify()
        obj.set_editor_property(name, value)


def asset(folder, name, asset_class, factory_class):
    path = f"{folder}/{name}"
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    if assets.does_asset_exist(path):
        item = assets.load_asset(path)
    else:
        item = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, asset_class, factory_class()
        )
    if not isinstance(item, asset_class):
        raise RuntimeError(f"Expected {asset_class.__name__} at {path}, got {item}")
    return item


def save_asset(item):
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    if not assets.save_loaded_asset(item, only_if_is_dirty=True):
        raise RuntimeError(f"Could not save {item.get_path_name()}")


def open_world(editor, levels):
    current = editor.get_editor_world()
    if not current:
        raise RuntimeError("Open the UE 5.5 level editor and run this script outside PIE.")
    current_path = current.get_path_name().split(".", 1)[0]
    if current_path != MAP:
        # Both level loading calls can discard the open map without a dialog.
        files = unreal.EditorLoadingAndSavingUtils
        actors_dirty = [p for p in files.get_dirty_content_packages()
                        if "/__ExternalActors__/" in p.get_name() or "/__ExternalObjects__/" in p.get_name()]
        if files.get_dirty_map_packages() or actors_dirty:
            raise RuntimeError("Save the open level and its external actors before switching to Cairn Reach.")
        if (PROJECT / "Content/Cairn/Maps/L_CairnReach.umap").exists():
            ok = levels.load_level(MAP)
        else:
            ok = levels.new_level_from_template(MAP, TEMPLATE)
        if not ok:
            raise RuntimeError(f"Could not open/create {MAP} using {TEMPLATE}")
    world = editor.get_editor_world()
    if not world or world.get_path_name().split(".", 1)[0] != MAP:
        raise RuntimeError(f"Expected current map {MAP}")
    if unreal.WorldPartitionBlueprintLibrary.get_actor_descs() is None:
        raise RuntimeError(f"{MAP} must be a World Partition map copied from {TEMPLATE}")
    return world


def weather_collection():
    mpc = asset(MATS, "MPC_CairnWeather", unreal.MaterialParameterCollection,
                unreal.MaterialParameterCollectionFactoryNew)
    entries = list(mpc.get_editor_property("scalar_parameters"))
    existing = {str(item.get_editor_property("parameter_name")) for item in entries}
    vector_names = {str(name) for name in mpc.get_vector_parameter_names()}
    if set(WEATHER) & vector_names:
        raise RuntimeError("MPC_CairnWeather has a vector with the name of a required scalar.")
    # Preserve each existing parameter GUID: shaders bind MPC entries by identity.
    pending = [(name, value) for name, value in WEATHER.items() if name not in existing]
    if pending:
        for name, value in pending:
            item = unreal.CollectionScalarParameter()
            item.set_editor_property("parameter_name", name)
            item.set_editor_property("default_value", value)
            entries.append(item)
        prop(mpc, "scalar_parameters", entries)
    save_asset(mpc)
    return mpc


def virtual_texture(name, layout):
    rvt = asset(MATS, name, unreal.RuntimeVirtualTexture, unreal.RuntimeVirtualTextureFactory)
    prop(rvt, "material_type", layout)
    prop(rvt, "tile_count", 8)  # 2^8 tiles along the long side.
    save_asset(rvt)
    return rvt


def scan_textures():
    folder = f"{MATS}/Scans/{TEXTURE_ID}"
    source = PROJECT / "ContentSource/CC0/PolyHaven" / TEXTURE_ID / "4k"
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    compression = unreal.TextureCompressionSettings
    settings = {"BC": compression.TC_DEFAULT, "N": compression.TC_NORMALMAP,
                "ARM": compression.TC_MASKS, "H": compression.TC_DISPLACEMENTMAP}
    result = {}
    for channel, preset in settings.items():
        name = f"T_{TEXTURE_ID}_{channel}"
        path = f"{folder}/{name}"
        if not assets.does_asset_exist(path):
            filename = source / f"{name}.png"
            with filename.open("rb") as handle:
                if handle.read(8) != b"\x89PNG\r\n\x1a\n":
                    raise ValueError(f"Missing PNG payload in {filename}. Run git lfs pull.")
            task = unreal.AssetImportTask()
            task.filename = str(filename)
            task.destination_path = folder
            task.automated = True
            task.replace_existing = False
            task.save = False
            unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            task.get_objects()  # Wait for an Interchange import before resolving the object.
        texture = assets.load_asset(path)
        if not isinstance(texture, unreal.Texture2D):
            raise RuntimeError(f"Expected imported Texture2D at {path}")
        prop(texture, "compression_settings", preset)
        prop(texture, "srgb", channel == "BC")
        prop(texture, "virtual_texture_streaming", False)  # Regular Texture2D SampleGrad inputs.
        if channel == "N":
            prop(texture, "flip_green_channel", False)
        save_asset(texture)
        result[channel] = texture
    return result


def ensure_data_layers():
    subsystem = unreal.get_editor_subsystem(unreal.DataLayerEditorSubsystem)
    for biome in BIOMES:
        item = asset("/Game/Cairn/DataLayers", f"DL_{biome}", unreal.DataLayerAsset,
                     unreal.DataLayerFactory)
        prop(item, "data_layer_type", unreal.DataLayerType.RUNTIME)
        save_asset(item)
        instance = subsystem.get_data_layer_instance(item)
        if not instance:
            params = unreal.DataLayerCreationParameters(data_layer_asset=item)
            instance = subsystem.create_data_layer_instance(params)
            if not instance:
                raise RuntimeError(f"Could not instantiate {item.get_path_name()}")
            prop(instance, "initial_runtime_state", unreal.DataLayerRuntimeState.ACTIVATED)


@contextmanager
def loaded_terrain_and_services(world):
    library = unreal.WorldPartitionBlueprintLibrary
    types = (unreal.LandscapeProxy, unreal.RuntimeVirtualTextureVolume, unreal.WaterZone, unreal.PlayerStart)
    prefix = world.get_path_name() + ":PersistentLevel."

    def loaded_actors():
        return [actor for t in types for actor in unreal.GameplayStatics.get_all_actors_of_class(world, t)
                if actor.get_path_name().startswith(prefix)]

    current = loaded_actors()
    loaded = {a.get_path_name() for a in current}
    # The descriptor list can include nested Level Instances. Only operate on this map.
    wanted = [d for d in library.get_actor_descs() if str(d.actor_path).startswith(prefix)
              and str(d.actor_path) not in loaded and d.native_class
              and any(unreal.MathLibrary.class_is_child_of(d.native_class, t) for t in types)]
    guids = [d.guid for d in wanted]
    try:
        if guids:
            library.load_actors(guids)
            current = loaded_actors()
            loaded = {a.get_path_name() for a in current}
            missing = [str(d.actor_path) for d in wanted if str(d.actor_path) not in loaded]
            if missing:
                raise RuntimeError(f"World Partition could not load actor descriptors: {missing[:4]}")
        yield current
    finally:
        if guids:
            library.unload_actors(guids)


def target_terrain(all_actors, metadata):
    proxies = [a for a in all_actors if isinstance(a, unreal.LandscapeProxy)]
    roots = [a for a in proxies if isinstance(a, unreal.Landscape)]
    matches = []
    for root in roots:
        group = [p for p in proxies if p == root or p.get_landscape_actor() == root]
        components = [c for p in group for c in p.get_components_by_class(unreal.LandscapeComponent)]
        indices = {(c.section_base_x, c.section_base_y) for c in components}
        if len(components) == len(GRID) and indices == GRID:
            matches.append((root, group))
    if not matches:
        unreal.log_warning(f"Target 32×8 Landscape not found. Loaded roots: {len(roots)}.")
        for step in IMPORT_STEPS:
            unreal.log(step)
        return None
    if len(roots) != 1 or len(matches) != 1:
        raise RuntimeError("Keep one imported project Landscape; remove the template Landscape and its proxies.")
    root, _ = matches[0]
    loc, rot, scale = root.get_actor_location(), root.get_actor_rotation(), root.get_actor_scale3d()
    contract = metadata["ue_import"]
    if (any(abs(a - b) > 1.0 for a, b in zip((loc.x, loc.y, loc.z), contract["actor_origin_cm"]))
            or any(abs(a - b) > 0.001 for a, b in zip((scale.x, scale.y, scale.z), contract["scale_xyz"]))
            or max(abs(rot.pitch), abs(rot.yaw), abs(rot.roll)) > 0.001):
        raise RuntimeError(f"Landscape grid matches but transform differs from metadata: {contract}")
    if not root.get_editor_property("can_have_layers_content"):
        raise RuntimeError("Import the project Landscape with Enable Edit Layers checked.")
    return matches[0]


def service_actor(actors, all_actors, actor_class, tag, label, position):
    candidates = [a for a in all_actors if isinstance(a, actor_class)]
    selected = [a for a in candidates if a.actor_has_tag(tag)]
    if len(selected) > 1:
        raise RuntimeError(f"Multiple actors tagged {tag}; keep one owner of this service.")
    if selected:
        return selected[0]
    if actor_class == unreal.PlayerStart and len(candidates) == 1:
        actor = candidates[0]  # Adopt the template's solitary, otherwise unused spawn.
    else:
        actor = actors.spawn_actor_from_class(actor_class, position)
    if not actor:
        raise RuntimeError(f"Failed to create {label}")
    actor.modify()
    prop(actor, "tags", [*actor.get_editor_property("tags"), unreal.Name(tag)])
    actor.set_actor_label(label)
    return actor


def spawn_location(proxies, zmin, zmax):
    # Actual Landscape collision includes any later edits to the imported heightfield.
    # Trailhead candidates are on the western cirque terrace and face east along the valley.
    places = [(55000, 4500), (38000, -10500), (70000, -1500), (88000, 4500)]
    for x, y in places:
        start = unreal.Vector(x, y, zmax + 10000)
        end = unreal.Vector(x, y, zmin - 10000)
        for proxy in proxies:
            center, extents = proxy.get_actor_bounds(True)
            if abs(x - center.x) > extents.x + 1 or abs(y - center.y) > extents.y + 1:
                continue
            for comp in proxy.get_components_by_class(unreal.LandscapeHeightfieldCollisionComponent):
                hit = comp.line_trace_component(start, end, False, False, False)
                if hit and hit[1].z >= math.cos(math.radians(22)):
                    return unreal.Vector(x, y, hit[0].z + 125.0), proxy
    raise RuntimeError("No walkable Landscape collision at the cirque trailhead. Build Landscape collision, then rerun.")


def configure_world(actors, all_actors, terrain, metadata, mats, rvts, gravel):
    root, proxies = terrain
    # Propagate to every verified proxy, including overrides saved in external actor packages.
    for proxy in proxies:
        prop(proxy, "landscape_material", mats["landscape"])
        prop(proxy, "default_phys_material", gravel)
        prop(proxy, "enable_nanite", False)
        textures = list(proxy.get_editor_property("runtime_virtual_textures"))
        missing = [rvt for rvt in rvts if rvt not in textures]
        if missing:
            prop(proxy, "runtime_virtual_textures", textures + missing)

    zs = []
    for proxy in proxies:
        for comp in proxy.get_components_by_class(unreal.LandscapeComponent):
            center, extent, _ = unreal.SystemLibrary.get_component_bounds(comp)
            zs.extend((center.z - extent.z, center.z + extent.z))
    zmin, zmax = min(zs) - 500, max(zs) + 500
    origin = metadata["ue_import"]["actor_origin_cm"]
    sx, sy, _ = metadata["ue_import"]["scale_xyz"]
    width, depth = sx * (metadata["width"] - 1), sy * (metadata["height"] - 1)
    corner = unreal.Vector(origin[0], origin[1], zmin)
    center = unreal.Vector(origin[0] + width / 2, origin[1] + depth / 2, 0)
    zero_rotation = unreal.Rotator()
    for rvt in rvts:
        suffix = rvt.get_name().removeprefix("RVT_Cairn")
        label = f"Cairn {suffix} RVT"
        volume = service_actor(actors, all_actors, unreal.RuntimeVirtualTextureVolume,
                               f"Cairn.{suffix}RVT", label, corner)
        # The UE 5.5 RVT volume is a [0,1]^3 box with its pivot at the minimum corner.
        volume.modify()
        volume.set_actor_location_and_rotation(corner, zero_rotation, False, True)
        volume.set_actor_scale3d(unreal.Vector(width, depth, zmax - zmin))
        prop(volume, "is_spatially_loaded", False)
        component = volume.get_component_by_class(unreal.RuntimeVirtualTextureComponent)
        prop(component, "virtual_texture", rvt)
        prop(component, "bounds_align_actor", root)

    zone = service_actor(actors, all_actors, unreal.WaterZone, "Cairn.WaterZone",
                         "Cairn Valley Water Zone", center)
    zone.modify()
    zone.set_actor_location_and_rotation(center, zero_rotation, False, True)
    zone.set_actor_scale3d(unreal.Vector(1, 1, 1))
    prop(zone, "is_spatially_loaded", False)
    prop(zone, "zone_extent", unreal.Vector2D(width, depth))  # Full diameters in cm.
    prop(zone, "auto_include_landscapes_as_terrain", True)

    stand, spawn_proxy = spawn_location(proxies, zmin, zmax)
    # Guarantee collision under the capsule before a first player supplies a WP streaming source.
    prop(spawn_proxy, "is_spatially_loaded", False)
    player = service_actor(actors, all_actors, unreal.PlayerStart, "Cairn.Start",
                           "Cairn Cirque Trailhead", stand)
    player.modify()
    player.set_actor_location_and_rotation(stand, zero_rotation, False, True)
    prop(player, "is_spatially_loaded", False)
    prop(player, "player_start_tag", unreal.Name("Cairn.Start"))
    return stand


def save_world(levels):
    # External Actors/Objects are separate packages; saving the .umap alone is insufficient.
    if not levels.save_current_level():
        raise RuntimeError(f"Could not save {MAP}")
    files = unreal.EditorLoadingAndSavingUtils
    prefixes = ("/game/__externalactors__/cairn/maps/l_cairnreach/",
                "/game/__externalobjects__/cairn/maps/l_cairnreach/")
    packages = [p for p in (*files.get_dirty_content_packages(), *files.get_dirty_map_packages())
                if p.get_name().lower().startswith(prefixes)]
    if packages and not files.save_packages(packages, only_dirty=True):
        raise RuntimeError("Could not save external packages of the project map.")


def select_generated_map():
    """Promote only this project's bootstrap defaults after the .umap and external actors saved."""
    ini = PROJECT / "Config/DefaultEngine.ini"
    original = ini.read_bytes()
    lines = original.decode("utf-8").splitlines(keepends=True)
    settings = unreal.GameMapsSettings.get_game_maps_settings()
    keys = {"editorstartupmap": "editor_startup_map", "gamedefaultmap": "game_default_map"}
    target = f"{MAP}.L_CairnReach"
    old = f"{TEMPLATE}.OpenWorld"
    # SoftObjectPath is a reflected struct; compare its serialized value, not wrapper identity.
    owned_paths = {unreal.SoftObjectPath(path).export_text() for path in (old, target, TEMPLATE, MAP)}
    eligible = {key for key, field in keys.items()
                if settings.get_editor_property(field).export_text() in owned_paths}
    active = False
    owned = set()
    change = re.compile(r"^(\s*)(GameDefaultMap|EditorStartupMap)(\s*=\s*)([^\r\n;]*?)([ \t]*(?:;[^\r\n]*)?)(\r?\n)?$", re.I)
    matches = {}
    for i, line in enumerate(lines):
        stripped = line.strip().lstrip("\ufeff")
        if stripped.startswith("["):
            active = stripped.lower() == "[/script/enginesettings.gamemapssettings]"
        match = change.match(line) if active else None
        if match:
            # Scalar config keys use the last declaration in this layer.
            matches[match[2].lower()] = (i, match)
    for key, (i, match) in matches.items():
        value = match[4].strip().strip('"')
        if key in eligible and value in (old, TEMPLATE, target, MAP):
            quoted = '"' + target + '"' if match[4].lstrip().startswith('"') else target
            lines[i] = f"{match[1]}{match[2]}{match[3]}{quoted}{match[5]}{match[6] or ''}"
            owned.add(key)
    data = "".join(lines).encode("utf-8")
    if data != original:
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=ini.parent, delete=False) as stream:
                temp = Path(stream.name)
                stream.write(data)
            temp.chmod(ini.stat().st_mode)
            if ini.read_bytes() != original:
                raise RuntimeError("DefaultEngine.ini changed during setup. Rerun the bootstrap.")
            os.replace(temp, ini)
        finally:
            if temp:
                temp.unlink(missing_ok=True)
    for key in owned:
        settings.set_editor_property(keys[key], unreal.SoftObjectPath(target))
    unreal.log(f"Startup map settings for {MAP}: updated or verified {sorted(owned)}; custom selections preserved.")


def main():
    if not unreal.SystemLibrary.get_engine_version().startswith("5.5."):
        raise RuntimeError("Cairn Reach requires Unreal Editor 5.5.x")
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if levels.is_in_play_in_editor():
        raise RuntimeError("End PIE before running the editor bootstrap.")
    metadata = json.loads((PROJECT / "ContentSource/dem/cairn_reach.json").read_text(encoding="utf-8"))
    world = open_world(editor, levels)
    game_mode = unreal.load_class(None, "/Script/CairnReach.CairnGameMode")
    if not game_mode:
        raise RuntimeError("Compile the CairnReachEditor target before running the bootstrap.")
    prop(world.get_world_settings(), "default_game_mode", game_mode)
    ensure_data_layers()
    surfaces = ensure_surface_materials()
    ensure_footstep_audio()
    layouts = unreal.RuntimeVirtualTextureMaterialType
    ground_rvt = virtual_texture("RVT_CairnGround", layouts.BASE_COLOR_NORMAL_SPECULAR)
    height_rvt = virtual_texture("RVT_CairnHeight", layouts.WORLD_HEIGHT)
    materials = build_materials(textures=scan_textures(), weather_mpc=weather_collection(),
                                rvt_asset=ground_rvt, height_rvt=height_rvt)
    with loaded_terrain_and_services(world) as all_actors:
        terrain = target_terrain(all_actors, metadata)
        if terrain:
            stand = configure_world(actors, all_actors, terrain, metadata, materials,
                                    (ground_rvt, height_rvt), surfaces["Gravel"])
        save_world(levels)
    if terrain:
        select_generated_map()
        unreal.log(f"{MAP} ready; 256 terrain components, surface and height RVTs, WaterZone and PlayerStart at {stand}.")
    else:
        unreal.log("Project world and material assets saved. Import the R16 following the three steps above.")


if __name__ == "__main__":
    main()
