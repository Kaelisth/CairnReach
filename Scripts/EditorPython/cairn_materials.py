"""Build the Cairn Reach master materials inside Unreal Editor 5.5."""
from collections import defaultdict
from typing import NamedTuple

import unreal


LIB = unreal.MaterialEditingLibrary
FOLDER = "/Game/Cairn/Materials"
TYPE = unreal.CustomMaterialOutputType
F1, F2, F3 = TYPE.CMOT_FLOAT1, TYPE.CMOT_FLOAT2, TYPE.CMOT_FLOAT3
SAMPLER = unreal.MaterialSamplerType
CHANNELS = {"BC": SAMPLER.SAMPLERTYPE_COLOR, "N": SAMPLER.SAMPLERTYPE_NORMAL,
            "ARM": SAMPLER.SAMPLERTYPE_MASKS, "H": SAMPLER.SAMPLERTYPE_LINEAR_COLOR}
SHADER_ROOT = "/CairnReach/"


class Pin(NamedTuple):
    node: object
    name: str = ""


def connect(source, target, input_name):
    if not LIB.connect_material_expressions(source.node, source.name, target, input_name):
        raise RuntimeError(f"Could not wire {source.node.get_name()}.{source.name} "
                           f"to {target.get_name()}.{input_name}")


class Graph:
    def __init__(self, material):
        self.material = material
        self.rows = defaultdict(int)

    def node(self, kind, column, **properties):
        x, y = (column - 15) * 380, self.rows[column] * 270
        self.rows[column] += 1
        expr = LIB.create_material_expression(self.material, kind, x, y)
        if not expr:
            raise RuntimeError(f"{self.material.get_name()}: could not create {kind}")
        for key, value in properties.items():
            expr.set_editor_property(key, value)
        return expr

    def custom(self, label, module, code, inputs, result=F3, extras=(), column=8):
        expr = self.node(unreal.MaterialExpressionCustom, column, description=label,
                         code=code, output_type=result,
                         include_file_paths=[SHADER_ROOT + module + ".ush"])
        sockets = []
        for name in inputs:
            socket = unreal.CustomInput()
            socket.set_editor_property("input_name", name)
            sockets.append(socket)
        expr.set_editor_property("inputs", sockets)
        outputs = []
        for name, value_type in extras:
            output = unreal.CustomOutput()
            output.set_editor_property("output_name", name)
            output.set_editor_property("output_type", value_type)
            outputs.append(output)
        # set_editor_property emits the stock Custom expression's PostEditChangeProperty;
        # 5.5 rebuilds the additional outputs there, before connecting any consumers.
        expr.set_editor_property("additional_outputs", outputs)
        for name, source in inputs.items():
            connect(source, expr, name)
        return Pin(expr)

    def scalar(self, name, value):
        return Pin(self.node(unreal.MaterialExpressionScalarParameter, 0,
                             parameter_name=name, default_value=value))

    def constant(self, value):
        return Pin(self.node(unreal.MaterialExpressionConstant, 1, r=float(value)))

    def weather(self, mpc, name):
        return Pin(self.node(unreal.MaterialExpressionCollectionParameter, 0,
                             collection=mpc, parameter_name=name))

    def write(self, source, name):
        prop = getattr(unreal.MaterialProperty, "MP_" + name)
        if not LIB.connect_material_property(source.node, source.name, prop):
            raise RuntimeError(f"{self.material.get_name()}: missing material property {name}")

    def switch(self, name, on, off, default):
        expr = self.node(unreal.MaterialExpressionStaticSwitchParameter, 12,
                         parameter_name=name, default_value=default)
        connect(on, expr, "True")
        connect(off, expr, "False")
        return Pin(expr)


def projections(g, world, scale, label):
    uv = g.custom(label, "CairnTriplanar",
                  "return CairnProject(WorldCm, TileCm, UVY, UVZ);",
                  {"WorldCm": world, "TileCm": scale}, F2, (("UVY", F2), ("UVZ", F2)), 2)
    return [uv, Pin(uv.node, "UVY"), Pin(uv.node, "UVZ")]


def stochastic_plane(g, scaled_uv, textures, channels):
    # This link order is intentional. DDX/DDY use UV * tiling BEFORE the hex node.
    dx = g.node(unreal.MaterialExpressionDDX, 3)
    dy = g.node(unreal.MaterialExpressionDDY, 3)
    connect(scaled_uv, dx, "")
    connect(scaled_uv, dy, "")
    lattice = g.node(unreal.MaterialExpressionCairnHex, 3)
    connect(scaled_uv, lattice, "ScaledUV")
    result = {}
    for channel in channels:
        taps = {}
        for i, name in enumerate(("A", "B", "C")):
            sample = g.node(unreal.MaterialExpressionTextureSampleParameter2D, 4,
                            parameter_name="Scan_" + channel, texture=textures[channel],
                            sampler_type=CHANNELS[channel],
                            mip_value_mode=unreal.TextureMipValueMode.TMVM_DERIVATIVE,
                            automatic_view_mip_bias=False)
            connect(Pin(lattice, "UV" + str(i)), sample, "UVs")
            connect(Pin(dx), sample, "DDX(UVs)")
            connect(Pin(dy), sample, "DDY(UVs)")
            taps[name] = Pin(sample, "R" if channel == "H" else "")
        taps["W"] = Pin(lattice, "Weights")
        result[channel] = g.custom("Hex blend / " + channel, "CairnHex",
                                   "return A*W.x+B*W.y+C*W.z;", taps,
                                   F1 if channel == "H" else F3, column=5)
    return result


def blend_axes(g, planes, field, weights):
    inputs = {name: plane[field] for name, plane in zip(("XMap", "YMap", "ZMap"), planes)}
    inputs["W"] = weights
    return g.custom("World projection / " + field, "CairnTriplanar",
                    "return XMap*W.x+YMap*W.y+ZMap*W.z;", inputs,
                    F1 if field == "H" else F3, column=7)


def rvt_sample(g, rvt):
    node = g.node(unreal.MaterialExpressionRuntimeVirtualTextureSample, 6, virtual_texture=rvt)
    for key in ("material_type", "single_physical_space", "adaptive"):
        node.set_editor_property(key, rvt.get_editor_property(key))
    return node


def rock_contact(g, world, dry_color, dry_normal, arm, ground_rvt, height_rvt):
    pages = rvt_sample(g, ground_rvt)
    heights = rvt_sample(g, height_rvt)
    weight = g.custom("Contact with landscape / cm", "CairnSurface",
                      "return CairnContact(WorldCm.z, GroundZ, WidthCm, GroundColor);",
                      {"WorldCm": world, "GroundZ": Pin(heights, "WorldHeight"),
                       "WidthCm": g.scalar("ContactBandCm", 22.0),
                       "GroundColor": Pin(pages, "BaseColor")}, F1, column=9)
    weight = g.switch("UseGroundContact", weight, g.constant(0), True)
    surface = g.custom("Ground to rock / dry channels", "CairnSurface",
                       "BlendedNormal=CairnUnit(lerp(RockNormal,GroundNormal,Blend),RockNormal);\n"
                       "BlendedARM=float3(ARM.r,lerp(ARM.g,GroundRoughness,Blend),ARM.b);\n"
                       "return lerp(RockColor,GroundColor,Blend);",
                       {"RockColor": dry_color, "RockNormal": dry_normal,
                        "GroundColor": Pin(pages, "BaseColor"), "GroundNormal": Pin(pages, "Normal"),
                        "GroundRoughness": Pin(pages, "Roughness"), "ARM": arm,
                        "Blend": weight}, F3, (("BlendedNormal", F3), ("BlendedARM", F3)), 13)
    return surface, Pin(surface.node, "BlendedNormal"), Pin(surface.node, "BlendedARM")


def add_wind(g, world, mpc):
    color = g.node(unreal.MaterialExpressionVertexColor, 1)
    bounds = g.node(unreal.MaterialExpressionPreSkinnedLocalBounds, 1)
    local = g.node(unreal.MaterialExpressionPreSkinnedPosition, 1)
    bend = g.custom("Root-locked world wind", "CairnWind",
                    "float stem=saturate((LocalCm.z-MinCm.z)/max(MaxCm.z-MinCm.z,0.1));\n"
                    "return CairnWind(WorldCm,Seconds,Speed,Gust,stem*Red,WindXY.xy,BendCm);",
                    {"WorldCm": world, "Seconds": Pin(g.node(unreal.MaterialExpressionTime, 0)),
                     "Speed": g.weather(mpc, "WindSpeed"), "Gust": g.weather(mpc, "Gust"),
                     "Red": Pin(color, "R"), "MinCm": Pin(bounds, "Min"),
                     "MaxCm": Pin(bounds, "Max"), "LocalCm": Pin(local),
                     "WindXY": Pin(g.node(unreal.MaterialExpressionVectorParameter, 0,
                                          parameter_name="WindDirectionXY",
                                          default_value=unreal.LinearColor(0.92, 0.38, 0, 0))),
                     "BendCm": g.scalar("MaximumBendCm", 12.0)}, column=14)
    if not unreal.CairnMaterialExpressionLibrary.connect_world_position_offset(bend.node):
        raise RuntimeError("Could not connect world-space wind to World Position Offset")


def foliage_graph(g, world, geo, textures, mpc):
    # Leaf silhouettes and vein directions live in the scan atlas UVs. World wind acts
    # only on geometry. The supplied opaque scan can preview deformation before a leaf
    # atlas with coverage in base-color alpha is assigned to the material instance.
    uv = Pin(g.node(unreal.MaterialExpressionTextureCoordinate, 0))
    samples = {}
    for key in ("BC", "N", "ARM"):
        sample = g.node(unreal.MaterialExpressionTextureSampleParameter2D, 4,
                        parameter_name="Scan_" + key, texture=textures[key], sampler_type=CHANNELS[key])
        connect(uv, sample, "UVs")
        samples[key] = Pin(sample)
    normal = g.node(unreal.MaterialExpressionTransform, 6,
                    transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT,
                    transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    connect(samples["N"], normal, "")
    leaf = g.custom("Leaf surface / rain film", "CairnSurface",
                    "return CairnWetSurface(Leaf,ARM,0.65,Geo,WorldCm,Wetness,0,0,Roughness,AO,Film);",
                    {"Leaf": samples["BC"], "ARM": samples["ARM"], "Geo": geo, "WorldCm": world,
                     "Wetness": g.weather(mpc, "Wetness")}, F3, (("Roughness", F1), ("AO", F1), ("Film", F1)))
    transmit = g.custom("Diffuse leaf transmission", "CairnCommon",
                        "return Leaf*saturate(Transmission);",
                        {"Leaf": leaf, "Transmission": g.scalar("Transmission", 0.33)})
    for name, source in (("BASE_COLOR", leaf), ("NORMAL", Pin(normal)), ("ROUGHNESS", Pin(leaf.node, "Roughness")),
                         ("AMBIENT_OCCLUSION", Pin(leaf.node, "AO")), ("OPACITY_MASK", Pin(samples["BC"].node, "A")),
                         ("SUBSURFACE_COLOR", transmit)):
        g.write(source, name)
    add_wind(g, world, mpc)


def build_graph(material, role, textures, mpc, ground_rvt, height_rvt):
    g = Graph(material)
    world = Pin(g.node(unreal.MaterialExpressionWorldPosition, 0, world_position_shader_offset=
                       unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS))
    geo = Pin(g.node(unreal.MaterialExpressionVertexNormalWS, 0))
    if role == "foliage":
        foliage_graph(g, world, geo, textures, mpc)
        return
    weights = g.custom("Axis weights", "CairnTriplanar", "return CairnAxisWeights(N);", {"N": geo}, column=2)
    near_uv = projections(g, world, g.scalar("ScanWidthCm", 300.0), "Scan coordinates, scaled UV")
    near_planes = [stochastic_plane(g, uv, textures, CHANNELS) for uv in near_uv]
    micro = blend_axes(g, near_planes, "BC", weights)
    arm = blend_axes(g, near_planes, "ARM", weights)
    height = blend_axes(g, near_planes, "H", weights)
    normal_inputs = {name: plane["N"] for name, plane in zip(("XMap", "YMap", "ZMap"), near_planes)}
    normal_inputs.update({"W": weights, "Geo": geo, "Strength": g.scalar("NormalStrength", 0.8)})
    dry_normal = g.custom("Scan normals to world", "CairnTriplanar",
                          "return CairnWorldNormal(Geo,XMap,YMap,ZMap,W,Strength);", normal_inputs, column=7)
    far_uv = projections(g, world, g.scalar("MacroWidthCm", 1900.0), "Macro coordinates, scaled UV")
    macro = blend_axes(g, [stochastic_plane(g, uv, textures, ("BC",)) for uv in far_uv], "BC", weights)
    distance = g.node(unreal.MaterialExpressionDistance, 2)
    connect(world, distance, "A")
    connect(Pin(g.node(unreal.MaterialExpressionCameraPositionWS, 0)), distance, "B")
    dry_color = g.custom("Distance and strata", "CairnSurface",
                         "return CairnDistanceBlend(Micro,Macro,WorldCm,EyeCm,NearCm,FarCm,Variation,MicroWeight);",
                         {"Micro": micro, "Macro": macro, "WorldCm": world, "EyeCm": Pin(distance),
                          "NearCm": g.scalar("MicroEndCm", 700.0), "FarCm": g.scalar("MacroStartCm", 5500.0),
                          "Variation": g.scalar("StrataVariation", 0.24)}, F3, (("MicroWeight", F1),), 8)
    final_normal = g.custom("Distance normal detail", "CairnTriplanar",
                            "return CairnUnit(lerp(Geo,Detail,lerp(0.32,1.0,Weight)),Geo);",
                            {"Detail": dry_normal, "Geo": geo, "Weight": Pin(dry_color.node, "MicroWeight")})
    snow = g.scalar("SnowCoverage", 0.0)
    if role == "landscape":
        # Camera distance and weather do not enter these pages. Cached dry attributes
        # remain valid when the player moves or rain starts. Both volumes use this output.
        writer = g.node(unreal.MaterialExpressionRuntimeVirtualTextureOutput, 15)
        color = g.custom("Dry RVT albedo", "CairnCommon",
                         "return CairnAlbedo(Dry,Snow);", {"Dry": micro, "Snow": snow})
        rough = g.custom("Dry RVT roughness", "CairnSurface",
                         "return clamp(ARM.g,0.18,1.0);", {"ARM": arm}, F1)
        z = g.custom("Height RVT / world cm", "CairnCommon", "return WorldCm.z;", {"WorldCm": world}, F1)
        for name, source in (("BaseColor", color), ("Normal", dry_normal), ("Roughness", rough),
                             ("Specular", g.constant(0.5)), ("WorldHeight", z), ("Opacity", g.constant(1))):
            connect(source, writer, name)
    if role == "rock":
        dry_color, final_normal, arm = rock_contact(g, world, dry_color, final_normal, arm,
                                                    ground_rvt, height_rvt)
    wet = g.custom("Rain / pore saturation / standing water", "CairnSurface",
                   "return CairnWetSurface(Dry,ARM,Relief,Geo,WorldCm,Wetness,Puddles,Snow,Roughness,AO,Film);",
                   {"Dry": dry_color, "ARM": arm, "Relief": height, "Geo": geo, "WorldCm": world,
                    "Wetness": g.weather(mpc, "Wetness"), "Puddles": g.weather(mpc, "Puddles"), "Snow": snow},
                   F3, (("Roughness", F1), ("AO", F1), ("Film", F1)), 14)
    normal = g.custom("Water film normal", "CairnCommon", "return CairnUnit(lerp(N,Geo,Film),Geo);",
                      {"N": final_normal, "Geo": geo, "Film": Pin(wet.node, "Film")}, column=15)
    for name, source in (("BASE_COLOR", wet), ("NORMAL", normal), ("ROUGHNESS", Pin(wet.node, "Roughness")),
                         ("AMBIENT_OCCLUSION", Pin(wet.node, "AO")), ("METALLIC", g.constant(0))):
        g.write(source, name)


def build_materials(textures, weather_mpc, rvt_asset, height_rvt):
    """Return named landscape, rock and foliage materials; rebuild only the project-owned masters."""
    missing = [k for k in CHANNELS if not isinstance(textures.get(k), unreal.Texture2D)]
    if missing or not weather_mpc or not rvt_asset or not height_rvt:
        raise ValueError(f"Missing material dependencies. Missing scan channels: {missing}")
    subsystem = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    roles = {"landscape": ("M_CairnLandscape", "Gravel"),
             "rock": ("M_CairnRock", "Rock"), "foliage": ("M_CairnFoliage", "Grass")}
    physics = {role: subsystem.load_asset("/Game/Cairn/Physics/PM_" + surface)
               for role, (_, surface) in roles.items()}
    if not all(physics.values()):
        raise ValueError("Create Cairn physical materials before building the master materials.")
    result = {}
    for role, (name, _) in roles.items():
        path = FOLDER + "/" + name
        material = subsystem.load_asset(path) if subsystem.does_asset_exist(path) else None
        if material is None:
            material = asset_tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        if not isinstance(material, unreal.Material):
            raise RuntimeError(f"Expected a Material at {path}")
        # 5.5.2 DeleteAllMaterialExpressions removes from its own live TConstArrayView.
        # Delete all but the final entry from a stable snapshot before bulk cleanup.
        previous = list(unreal.CairnMaterialExpressionLibrary.snapshot_expressions(material))
        for expression in previous[1:]:
            LIB.delete_material_expression(material, expression)
        LIB.delete_all_material_expressions(material)
        if LIB.get_num_material_expressions(material):
            raise RuntimeError(f"Could not clear the generated graph at {path}")
        material.set_editor_property("tangent_space_normal", False)
        material.set_editor_property("phys_material", physics[role])
        if role == "foliage":
            material.set_editor_property("two_sided", True)
            material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
            material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        if role in ("rock", "foliage"):
            LIB.set_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        if role == "rock":
            LIB.set_material_usage(material, unreal.MaterialUsage.MATUSAGE_NANITE)
        build_graph(material, role, textures, weather_mpc, rvt_asset, height_rvt)
        LIB.recompile_material(material)
        if not subsystem.save_loaded_asset(material, only_if_is_dirty=False):
            raise RuntimeError(f"Saving material failed: {path}")
        result[role] = material
    return result
