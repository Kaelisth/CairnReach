"""Build Cairn's physical surfaces and import the mono footstep takes in UE 5.5."""
from pathlib import Path
import wave

import unreal

SURFACES = ("Gravel", "WetMud", "Grass", "ShallowWater", "Wood", "Snow", "Rock", "PineLitter")


def ensure_surface_materials():
    """Slot numbers are part of the saved-game/asset contract in DefaultEngine.ini."""
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    result = {}
    folder = "/Game/Cairn/Physics"
    for slot, surface in enumerate(SURFACES, start=1):
        name = f"PM_{surface}"
        path = f"{folder}/{name}"
        if assets.does_asset_exist(path):
            material = assets.load_asset(path)
        else:
            factory = unreal.PhysicalMaterialFactoryNew()
            factory.set_editor_property("physical_material_class", unreal.PhysicalMaterial.static_class())
            material = tools.create_asset(name, folder, unreal.PhysicalMaterial, factory)
        if not isinstance(material, unreal.PhysicalMaterial):
            raise RuntimeError(f"Expected PhysicalMaterial at {path}")
        # Project-defined EPhysicalSurface names differ between Python installations.
        if not unreal.CairnFootstepComponent.assign_cairn_surface(material, slot):
            raise RuntimeError(f"Could not set physical surface {slot} on {path}")
        if not assets.save_loaded_asset(material, only_if_is_dirty=True):
            raise RuntimeError(f"Could not save {path}")
        result[surface] = material
    return result


def ensure_footstep_audio():
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
    source = project / "ContentSource/CC0/Footsteps"
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for surface in SURFACES:
        folder = f"/Game/Cairn/Audio/Footsteps/{surface}"
        for take in (1, 2):
            name = f"SW_{surface}_{take:02d}"
            path = f"{folder}/{name}"
            if not assets.does_asset_exist(path):
                filename = source / surface / f"{name}.wav"
                with wave.open(str(filename), "rb") as stream:
                    if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (1, 2, 48000):
                        raise ValueError(f"Expected mono 48 kHz PCM16 in {filename}")
                task = unreal.AssetImportTask()
                task.filename = str(filename)
                task.destination_path = folder
                task.destination_name = name
                task.factory = unreal.SoundFactory()
                task.automated = True
                task.replace_existing = False
                task.save = True
                tools.import_asset_tasks([task])
                task.get_objects()
            if not isinstance(assets.load_asset(path), unreal.SoundWave):
                raise RuntimeError(f"Expected imported SoundWave at {path}")
