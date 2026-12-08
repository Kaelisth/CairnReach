# Cairn Reach · 全仓库工程约定

本作是第一人称纯风景漫游。沿 8 km 峡湾行走时，玩家应当从坡折、河声、积雪线、林缘和天光识别方向。所有系统为这个体验服务。工程严格锁定 **Unreal Engine 5.5.x**，`EngineAssociation` 保持 `5.5`。核实接口时查 5.5 引擎头文件、插件源码、反射属性或带版本的 Epic 文档。高版本实验 API 不得进入代码、配置、脚本或操作指南。[Epic 5.5 发行说明][ue55]

## 上游技能的采用依据

已核读 `gamedev-skills/awesome-gamedev-agent-skills` 提交 `38c4a0267b7fc7e454a53186992ba30d209f04ac`。该快照的 Unreal 示例面向 5.8。本项目将其中的方法落实为下列工作约定，API、引擎默认值和工具链以 5.5 为准。上游采用 Apache-2.0。本表为本项目的独立归纳。[目录快照][upstream] · [上游许可证][license]

| 工作 | Cairn Reach 的具体做法 | 已核读的原文 |
| --- | --- | --- |
| UE C++ 与输入 | 区分 Character、PlayerController 和世界级服务的生命周期。反射头的 `.generated.h` 放在最后一个 include。输入动作表达意图，在本地玩家被控制后注册 Mapping Context。重新占有或退出摄影模式时核对映射。 | [C++][cpp] · [Enhanced Input][input] |
| 打包 | 显式指定可解析的启动地图。分别编译编辑器和游戏目标。Cook 后在独立进程启动，再判定运行时依赖是否完整。 | [Packaging][pack] |
| HLSL | 说明采样的着色阶段、坐标系、法线基底和输入单位。在运动镜头下看导数、UV 接缝与远距离闪烁。 | [Shader programming][shader] |
| 程序化生成 | 先在可读的高程、遮罩与距离场中计算，再导入引擎。记录种子、输入与单位，使地形与布景可复现。以关键河谷剖面、海陆边界和路线可达性验收。 | [Procedural generation][proc] |
| 镜头 | 鼠标位移和手柄角速度分别处理。随帧时间平滑坡度与镜头反馈，比较 30、60、120 fps 下的转头与停止。 | [Camera systems][cam] |
| 关卡 | 用实际胶囊体、高度、步速、台阶和坡度走通白盒，再装饰遮挡、转折与观景点。分别记录前进和回望的构图。 | [Level design][level] |
| 音频 | 脚步、近场环境与远场底噪分组混录。同材质轮换真实录音，避免紧邻两步命中同一条，检查峰值余量和环线接点。 | [Audio design][audio] |
| 性能 | 在同一构建、设备、视点和相同天气下重走路线，分别取 Game、Draw、GPU 毫秒与帧时间 P95/P99。用 Insights 定位尖峰，一次更改一项并复测。 | [Performance optimization][perf] |
| 文档 | 写明适用版本、前置输入、执行命令、可观察的通过条件。把症状、原因与修复步骤放在同一处。 | [Skill authoring standard][doc] |

## 地形、生态和美术

- Landscape 使用 **127 quads/section、每轴 2 sections（2×2）、每组件每轴 254 quads、32×8 个组件**，共 256 个组件。共享边界顶点只计一次，尺寸为 `32×254+1=8129` 和 `8×254+1=2033`。真实跨度为 800,000 × 200,000 cm，XY Scale 均为 `800000/8128` cm。开启 Edit Layers，组件上限配置为 512。高度图为无头、行优先的小端 uint16 R16。按随图 JSON 设置 Z Scale、Z 位置和朝向，重导入时保持一致。[5.5 Landscape 技术指南][landscape]
- 西端冰斗的冰蚀肩和 U 形谷约束融水路径，下游辫状河在玄武岩峡谷内收束，离开峡口后越过草甸阶地流入海岸。河道、崖脚碎石、滩肩与海平面先于装饰。五区依靠地貌和过渡带衔接。第一块 1 km × 1 km 苔藓峡谷切片应覆盖入峡、贴壁、临水和回望的视点。沿步道每 100–200 m 标记可辨认的地质变化或独有锚点。
- 开放世界使用 World Partition、Data Layers 与 HLOD。PCG 按坡度、海拔、曲率、距河样条、日照和大树冠层排斥计算栖息地权重，接受 Exclusion Volume 和英雄样条覆盖。湿苔观察背阴和渗水，枯枝沿低凹堆积，碎石粒径沿崖脚与河床变化。保留实例种子、世界坐标与排斥掩膜，便于复查误植。
- 核心地表和模型采用实景摄影测量与物理可信 PBR，禁止 AI 生成贴图与模型。4K PNG/JPG 为近景默认规格。底色 sRGB，粗糙度、位移、法线与掩膜按数据贴图导入。材质在线性空间约束反照率 0.02–0.90，雪允许到 0.92。保持层理、纹理实物尺度、接触阴影与湿干边缘连续。
- 方向光以 lux、曝光以 EV100 标定。晴天正午约 120,000 lux，用 Sunny 16 作参照。保持 UE 默认 ACES Filmic 响应，谨慎控制雾消光、相机白平衡、Bloom、景深与暗角。比较晴雨或材质时记录白平衡及曝光，先锁曝光匹配参考实拍，再检查自动曝光从峡底走到开阔海岸的适应过程。

## Runtime、渲染与材料

- 主模块为 Runtime，`LoadingPhase=PostConfigInit`。在 `StartupModule()` 注册项目 `Shaders/` 到虚拟根 `/CairnReach`。Build.cs 根据头文件的可见性选依赖。`UnrealEd`、`MaterialEditor` 等必须置于 `if (Target.bBuildEditor)` 内。运行时持有的 Enhanced Input `UInputMappingContext` 和 `UInputAction` 使用 `UPROPERTY()` 修饰的 `TObjectPtr<...>`。
- D3D12/SM6 为主要路径，保留 D3D11/SM5 回退。SM5 需单独检查可启动性。Nanite 用于静态岩体、树干与崖壁，英雄岩石的 displacement 按资产单独评估。项目保留传统 Landscape + Edit Layers + RVT。崖壁挑檐由独立 Nanite 网格实现。
- 保持 Lumen 硬件光追优先及距离场软件后备、VSM、VT/RVT、TSR、Sky Atmosphere、Volumetric Clouds/Fog。流送池默认 8192 MiB，`r.Streaming.LimitPoolSizeToVRAM=1`。禁用静态光照与 MegaLights。配置开关与关卡中灯光、天空、云雾及 RVT Actor 的实际存在需分别核查。
- 三角晶格／六边形随机贴图对连续的 `UV * Tiling` **先**求 `DDX` / `DDY`，再偏移各胞元取样坐标。主材质的 TextureSample 选择 `MipValueMode = Derivative`，连接上述显式梯度。HLSL 用等价的梯度采样。有旋转或镜像时，对两条梯度施加相同的线性变换。三平面各轴单独计算未偏移投影的梯度。验证贴地斜视与缓慢横移时的 1 像素 mip 闪缝。
- 三平面、宏微距离混合、湿润度、孔隙积水与世界风场使用统一的世界尺度。通过 RVT 在岩脚、根缘、碎石和 Landscape 上匹配底色、粗糙度与法线，避免采写反馈。
- `UMaterialExpressionCustom` 派生类属于 Runtime 模块，`Compile` / `GetCaption` 由 `#if WITH_EDITOR` 保护，编辑器属性初始化由 `#if WITH_EDITORONLY_DATA` 保护。构建 `AdditionalOutputs` 后显式调用 `RebuildOutputs()`，以实际节点引脚顺序及 Cook 日志验收。

## 编辑器自动化、体验和交付

- World Partition 地图通过复制 `/Engine/Maps/Templates/OpenWorld` 创建，复制后核查外部 Actors、模板地形及 Data Layers。用 UE 5.5 的 `UnrealEditorSubsystem`、`LevelEditorSubsystem` 操作当前世界。Data Layer 资产、RVT 资产分别传 `DataLayerFactory`、`RuntimeVirtualTextureFactory` 给 `AssetTools.create_asset`。通过 `DataLayerEditorSubsystem.create_data_layer_instance(parameters)` 创建实例，参数为 `DataLayerCreationParameters`。[Data Layer 工厂][dlf] · [RVT 工厂][rvtf] · [Data Layer 子系统][dls]
- Landscape 导入遵循 TDD 的三步手工流程。编辑器脚本检测到已有 Landscape 后再关联材质、RVT 与 WaterZone。禁止调用虚构的 `create_landscape` 或 `set_heightmap_data`。重建自有材质图前调用 `unreal.MaterialEditingLibrary.delete_all_material_expressions(material)`。StaticSwitchParameter 输入名为 `True`、`False`。RVT 输出节点只连接相应材质通道，绑定 RVT 资产由对应组件或采样侧负责。[5.5 MaterialEditingLibrary][mat]
- 第一人称漫游保持零 HUD，步态可关闭。摄影模式用 Slate 设焦距、光圈、曝光补偿、快门、太阳高度及天气。单一气象状态驱动太阳照度／色温、云雾与 `MPC_CairnWeather` 中的湿润度、积水、风速与阵风。脚步按脚下物理表面区分碎石、湿泥、草、浅水、木、雪、岩、针叶。默认每类持有两段实录 SoundWave；需要时可按表面改用 MetaSound Source。
- 入库前在 `Docs/AssetManifest.md` 记录下载页、作者或机构、逐项许可证与导入路径。许可受限的原始扫描和音频留在本地授权库。核验可再分发的素材后按仓库 LFS 规则跟踪。地图、材质、声音等 UE 二进制只能由引擎生成和保存。
- 每次修改 Python 脚本运行 `python3 -m py_compile`。更改高程工具须实际生成 R16、JSON、山体阴影分区 PNG，检查 R16 字节数（`8129 × 2033 × 2 = 33,052,514`）、极值、地形剖面以及可重复性。修改资产拉取时分别检查解析模式、实际下载、重复执行与来源许可。构建与 PIE、Cook、现场画质的验收写明引擎版本和实际执行地点。
- 分阶段验收。Phase 0+1 交付工程、规范、资产清单与离线工具。Phase 2 涵盖输入、天气、摄影与脚步。Phase 3 涵盖项目着色器、材质图、编辑器两次运行的地形交接与预览。修改这些系统时分别验证纯逻辑、独立 HLSL、编辑器与 Cook。Phase 4/5 的生态布景、分层音景与性能实测按委托启动。

[upstream]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/tree/38c4a0267b7fc7e454a53186992ba30d209f04ac
[license]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/LICENSE
[cpp]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/unreal/unreal-cpp-gameplay/SKILL.md
[input]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/unreal/unreal-enhanced-input/SKILL.md
[pack]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/unreal/unreal-packaging/SKILL.md
[shader]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/disciplines/shader-programming/SKILL.md
[proc]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/disciplines/procedural-gen/SKILL.md
[cam]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/disciplines/camera-systems/SKILL.md
[level]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/disciplines/level-design/SKILL.md
[audio]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/disciplines/audio-design/SKILL.md
[perf]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/skills/disciplines/performance-optimization/SKILL.md
[doc]: https://github.com/gamedev-skills/awesome-gamedev-agent-skills/blob/38c4a0267b7fc7e454a53186992ba30d209f04ac/docs/SKILL-FORMAT.md
[ue55]: https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5-5-release-notes?application_version=5.5
[landscape]: https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.5
[dlf]: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/DataLayerFactory?application_version=5.5
[rvtf]: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/RuntimeVirtualTextureFactory?application_version=5.5
[dls]: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/DataLayerEditorSubsystem?application_version=5.5
[mat]: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialEditingLibrary?application_version=5.5
