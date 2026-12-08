# Cairn Reach · 技术设计与本地验收

**引擎** UE 5.5.x，桌面 Windows x64 为首要渲染与交付平台。**本阶段入口**是根目录的 `CairnReach.uproject`。首次打开的是引擎自带的 Open World 示例。项目峡湾以可导入的 R16 源高程交付，本文给出在本机获得真实 WP 关卡的三步操作。预览 PNG 的颜色用于读图，游戏的底色来自实景扫描。

## 从解压到首次运行

将整个工程解压至可写目录。从 Git 获取时先安装 Git LFS 并运行 `git lfs pull`。直接使用交付 ZIP 时 R16 和 PNG 已是完整文件。安装 Epic 的 UE **5.5.x** 和 Visual Studio 2022 的 **Game development with C++** 工作负载及 Windows SDK，选用该版 UBT 支持的 MSVC 工具集。从工程根目录打开 PowerShell，以下示例使用 Launcher 的标准安装位置，可按本机修改第一行。

```powershell
$UE = 'C:\Program Files\Epic Games\UE_5.5'
$Project = (Resolve-Path '.\CairnReach.uproject').Path
& "$UE\Engine\Build\BatchFiles\Build.bat" CairnReachEditor Win64 Development "-Project=$Project" -WaitMutex
& "$UE\Engine\Binaries\Win64\UnrealEditor.exe" "$Project" -log
```

等首次着色器编译完成，观察默认模板中的地形、天光和天空。点击 Play 可用引擎默认 Pawn 检查场景。若 `GameDefaultMap` 找不到，先核对 UE 安装中的 `/Engine/Maps/Templates/OpenWorld` 与项目关联的引擎版本。项目独立游戏 Target 是 `CairnReach`。在同一 PowerShell 中可单独验证游戏目标，并为引擎模板运行一次 Development Cook 和打包。

```powershell
& "$UE\Engine\Build\BatchFiles\Build.bat" CairnReach Win64 Development "-Project=$Project" -WaitMutex
& "$UE\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$Project" -platform=Win64 -clientconfig=Development -build -cook -map=/Engine/Maps/Templates/OpenWorld -stage -pak -archive "-archivedirectory=$PWD\Saved\PackageSmoke" -nop4 -utf8output
```

用生成目录中的 CairnReach 可执行文件加 `-log` 启动，核查世界加载、RHI 与着色器库。正式地图在本地生成、保存并纳入 Cook 后，才将默认地图和 Cook 地图切换到 `/Game/Cairn/Maps/L_CairnReach`。独立进程读的是 Cook 后的包，PIE 读的是编辑器资源，两项分别记录。

## 世界尺度与地形交接

| 项 | 生产合同 |
| --- | --- |
| 水平布局 | 工程局部 +X 指向下游／东，+Y 指向南，+Z 向上。首顶点 (0, −1000) m，末顶点 (8000, 1000) m。以首末顶点的跨度计尺寸。 |
| UE 网格 | Section Size = 127×127 quads，Sections Per Component = **2×2**，即每组件 4 个 section，254×254 quads。32×8 个组件，共 256 个。 |
| 采样 | `(32×254+1) × (8×254+1) = 8129×2033`。两轴顶点间隔均为 `125/127` m，XY Scale = `98.4251968504` cm。 |
| 文件 | R16 小端、每点 2 字节、逐行排布，首行在北，列向东。文件长 `33,052,514` 字节。同名 JSON 与 R16 放在同一目录，以便识别矩形。 |
| 高程 | `世界 Z(cm) = ActorZ(cm) + (编码值 − 32768) × ZScale / 128`。交付的结构化地形 ZScale=256、ActorZ=0，量化间隔 2 cm，可编码 −655.36..655.34 m。导入其他 DEM 时使用该次生成的 JSON。 |
| 路线 | 0–1.6 km 冰斗林，1.6–3.2 km 辫状溪谷，3.2–4.8 km 苔藓峡谷，4.8–6.4 km 风蚀草甸，6.4–8 km 海崖。里程是东西向测站，实际步道随地表弯曲。首个标杆切片为 X=3500..4500 m、Y=−500..500 m。 |

![峡湾路线俯视山影、标杆切片与横谷剖面](../ContentSource/dem/cairn_reach_preview.png)

### 三步导入到 World Partition 关卡

1. 在编辑器 **File → New Level → Open World** 中从 `/Engine/Maps/Templates/OpenWorld` 建立副本，保存到 `/Game/Cairn/Maps/L_CairnReach`。在这份新建的项目地图中加载示例地形覆盖的分区，清理模板随附的 2×2 km 示例 Landscape 及其 Streaming Proxies，保留天空与光照。打开 World Partition 编辑器确认该图使用分区。
2. 进入 **Landscape → Manage → New → Import from File**，选 `ContentSource/dem/cairn_reach.r16`，保持相邻 `cairn_reach.json` 同名。打开 **Enable Edit Layers**，关闭 **Flip Y Axis**，核对导入分辨率 **8129×2033**。选择 **127×127 / 2×2 / 32×8**，总组件数应为 **256**。`[/Script/Landscape.LandscapeSettings]` 里的 `MaxComponents=512` 限定每轴组件数。XY Scale 都填 **98.42519685**，默认雕塑的 Z Scale 填 **256**，旋转归零。在 **Location** 填 (400000, 0, 0) cm，这是 UE 新建面板的中心。默认雕塑海平面 Z=0 cm，生成的 Landscape Actor 平面原点为西北角 (0, −100000) cm。
3. 点击 **Import**，保存地图和外部 Actor。在加载的西北角、海口和标杆切片核对坐标方向、编辑层、海平面及崖壁轮廓。在 World Partition 窗口分批加载／卸载首尾分区，复开地图再检查。后续 Phase 3 引导脚本以此尺寸与项目地图身份识别目标，接入 Landscape 材质、RVT 和 WaterZone。[5.5 高程导入][height] · [5.5 Landscape 技术指南][land] · [5.5 Open World 模板][wp]

若第三方导入器把无头 R16 推断为正方形，先检查侧车文件，再执行下列无损转换，以输出的单通道 16 位 PNG 完成第 2 步。它与彩色制图预览用途不同。

```bash
python -c "from pathlib import Path; import numpy as np; from PIL import Image; p=Path('ContentSource/dem/cairn_reach.r16'); Image.fromarray(np.fromfile(p,dtype='<u2').reshape(2033,8129)).save(p.with_name('cairn_reach_height16.png'))"
```

## 再生成与校验

随包的 R16 可直接导入。需要改变种子或改用实测高程时，从工程根目录运行以下命令。常规雕塑只依赖 Python、NumPy 和 Pillow。真实 GeoTIFF 模式还要将 **GDAL 3.4+** 的 `gdalinfo`、`gdaltransform`、`gdalwarp` 加入 PATH。云端核验使用 Python 3.12、NumPy 2.3.5、Pillow 13.0.0、GDAL 3.10.3。

```bash
python3 -m pip install numpy pillow
python3 -m py_compile Tools/prepare_height.py Tools/fetch_cc0.py
python3 Tools/prepare_height.py --seed 5501
python3 Tools/fetch_cc0.py --resolve-only
python3 Tools/fetch_cc0.py --res 2k --asset river_small_rocks --resolve-only
```

默认输出到 `ContentSource/dem/`。将 `--out-dir` 指向独立目录可保留交付版本。山影来自解码后的高度梯度，整图等距，括号内是 1 km² 标杆，下方曲线为 X=4000 m 处的横断面。R16 决定地形，预览图字体取自本机，跨平台对比时以 R16 的 SHA-256 为准。以下命令逐项核验 R16 和预览图是否与侧车记录同批。

```bash
python3 -c "import json,hashlib,pathlib; d=pathlib.Path('ContentSource/dem'); m=json.loads((d/'cairn_reach.json').read_text(encoding='utf-8')); assert all((d/n).stat().st_size==v['bytes'] and hashlib.sha256((d/n).read_bytes()).hexdigest()==v['sha256'] for n,v in m['outputs'].items()); print('Terrain checksums OK')"
```

**GeoTIFF 实测。** 另取冰岛 Copernicus GLO-30 的 N65 W017 图幅，在 WGS84 经度 −16.39°、纬度 65.82° 周围重投影采样 8×2 km。实测高程为 275.50–403.72 m。与独立从原始波段双线性插值的四角、中心及两处内部点对照，7 个点误差均小于 1 cm。这验证了坐标、行序与量化流程，源 DSM 的实地测量精度仍由原数据决定。额外采样不会增加原始约 30 m DSM 的地貌细节。脚本保留来源垂直基准，以元数据的 `ue_import` 设置缩放和位置。裁切中心覆盖不足时会报告缺测。下例把检验产物写到单独目录。下载许可与再发布署名见 [AssetManifest.md](AssetManifest.md)。[使用的冰岛原始图幅](https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N65_00_W017_00_DEM/Copernicus_DSM_COG_10_N65_00_W017_00_DEM.tif)

```bash
python3 Tools/prepare_height.py --geotiff Copernicus_DSM_COG_10_N65_00_W017_00_DEM.tif --center -16.39 65.82 --out-dir Saved/IcelandImportCheck
```

## 渲染、材质和世界分区

| 系统 | 实现约束与现场验收 |
| --- | --- |
| 主渲染路径 | Windows D3D12 + SM6，Nanite 静态崖体／树干、Lumen GI 与反射、Virtual Shadow Maps、TSR。硬件支持时使用 HWRT。无硬件光追时用 Mesh Distance Fields 的软件 Lumen。用同一 D3D12 机位切换 `r.Lumen.HardwareRayTracing 0/1` 比对接触阴影和反射。另以 `-dx11` 验证 SM5 启动及网格 fallback，画质验收在 SM6 进行。 |
| 物理光照 | 太阳可移动，晴天正午照度参考 120,000 lx。侧逆光和雾天由天气决定。使用 Sky Atmosphere、Sky Light、Volumetric Cloud 与开启 Volumetric Fog 的 Exponential Height Fog。曝光采用 EV100 与 UE Filmic 曲线。对着灰卡锁曝光定材质后，再测出峡口的自动适应。[光照单位][lighting] · [自动曝光][exposure] |
| 地形与材质 | 地基为可编辑传统 Landscape。崖面挑檐、深裂隙、地表下切用独立扫描网格。RVT 地形写基础色、法线及粗糙度，接触面的读侧按世界高度与材质遮罩渐混，避免同一 RVT 回读自身。4K 底色按 sRGB 解码，ARM 与法线按线性数据读取。底色在工作线性空间限定 0.02–0.90，雪上限 0.92。[5.5 RVT][rvt] |
| 抗平铺合同 | 同一纹理组的底色、法线、粗糙度共享晶格、随机偏移与比例。三平面每个投影先求 **DDX(UV × Tiling)**、**DDY(UV × Tiling)**，随后做晶格随机偏移。各 TextureSample 显式设 **MipValueMode = Derivative** 并接这两路连续梯度。旋转 UV 时同样旋转梯度与切线空间法线。湿润、孔隙积水和风场取统一世界单位，宏／微混合随距离连续变化。Phase 3 在慢移与掠射角下检查格线和 1 px 闪缝。 |
| 分区与 HLOD | 按行进路线流送。远处剪影关键的山肩和海岬需有对应 HLOD 或持续可见的远景代理。崖底近场碎石随本地分区加载。Data Layers 分开管理地质、植被、水文、英雄资产与音景。图层按内容组织，加载范围交由 WP。连续穿越入口、峡口、海岬并回望，记录 HLOD 接替时的轮廓、高光和阻塞加载。 |
| PCG | 坡度由地形梯度求得，曲率用米制邻域。河岸用到河样条的有符号横距和相对水位。将坡向与太阳／天空可见性、海拔、渗水线合并成湿苔适生度，再扣除大树冠层、小径与人工 Exclusion Volume。英雄样条可修正视廊。跨分区用稳定的世界坐标和种子重算边缘邻域，在两个相邻 cell 比对漏种、重叠和树根悬浮。 |
| 资源预算 | 默认纹理池 8192 MiB，按显存限制流送，静态光照关闭。UE 5.5 用实际注册的 `r.MegaLights.EnableForProject=0` 和 `r.MegaLights.Allowed=0` 关闭 MegaLights。需求中的 `r.MegaLights.Enable` 在核查的 5.5.2 中未注册。以同一相机高度和路线记录 `stat unit`、`stat gpu`、`stat streaming`。注明显卡、分辨率、TSR 内分辨率、天气与热／冷缓存。先定位纹理换页、RT 场景或阴影更新的来源，再调资产。 |

## 代码边界和下一阶段接口

`CairnReach` Runtime 模块由 `PostConfigInit` 装入。`StartupModule()` 注册物理 `Shaders/` 到虚拟 `/CairnReach`。Game 与 Editor 各有独立 Target。Cook 使用已编译的着色器库。编辑器模块依赖必须限定在 `Target.bBuildEditor`，引擎生成内容和外部 Actor 包由编辑器保存。[5.5 RenderCore 映射 API][shader]

| 阶段 | 接口与验收场景 |
| --- | --- |
| 2 · 漫游 | Character 持有移动状态，PlayerController 管理摄影模式与本地 Enhanced Input。动作和 Mapping Context 用 `UPROPERTY()` 的 `TObjectPtr` 持有。上下坡速度与镜头补偿依据走面法线，步态强度经 CVar 可归零。进出摄影模式和重新占有 Pawn 后各测试一次输入，保留零 HUD。 |
| 2 · 摄影与天气 | Slate 调焦距、光圈、曝光补偿、快门动态模糊、太阳高度、天气。世界级天气子系统将晴、薄云、平流雾、阴、雨、骤雨输出成连续状态。光照控制器使用照度、色温、云雾密度，`MPC_CairnWeather` 使用湿润度、积水、风速、阵风。纯逻辑测试覆盖首尾值、中途改目标、变帧长、退场清理，避免插值跳变与重复绑定。 |
| 2 · 脚步 | 脚下查询返回 Physical Material，按 `EPhysicalSurface` 选择碎石、湿泥、草、浅水、木、雪、岩、针叶。缺少录音时继续漫游。按走速和步态而非渲染帧触发脚步。近河、崖壁反射和远海底噪保留各自空间位置。MetaSounds 图及授权录音的制作按音频阶段交接。 |
| 3 · 编辑器 | 从 Open World 模板创建项目世界。传 `DataLayerFactory` 和 `RuntimeVirtualTextureFactory` 创建资产，Data Layer 实例用 `DataLayerCreationParameters` 承载现有资产再调用 `create_data_layer_instance`。脚本识别项目 Landscape 后配置材质、RVT 和 WaterZone。重复执行应复用现有对象。重建项目拥有的材质前清空表达式，Static Switch 接 `True`／`False`，RVT 输出按通道连接。多输出 Runtime 自定义材质节点完成 `AdditionalOutputs` 后调用 `RebuildOutputs()`。 |
| 4–5 · 内容与性能 | 以标杆切片校准天气、水体、Niagara 和 MetaSounds 分层，沿全路线进行 Insights 剖析与实拍对照。完整图、命令、审片清单归入各自阶段。 |

## Phase 1 交接记录

| 云端实测项目 | 结果 |
| --- | --- |
| 默认地形 | 同一种子两次重新生成，R16 与预览 PNG 逐字节一致。高程 −28.10 至 644.94 m，编码未触及上下限。R16 的 SHA-256 为 `0d4b25204d5408b6be0b1c0de67d727ee36df386e68ac692fa895cd759847786`。16 位灰度 PNG 的无损导入备选经全图像素回读验证。 |
| 实测 DEM | 已实际运行冰岛 N65 W017、N64 W018 两个图幅的 GeoTIFF 导入。N65 W017 对照数据见上文。另验证英尺、波段 scale／offset、含 NoData 的拒绝路径。 |
| CC0 拉取 | 五项资产的 4K 与 2K 实时清单均返回四个 PNG 通道。4K 苔岩原件四张共 121,107,682 字节，逐张复核上游 MD5。重复运行命中四个已验证文件。 |
| 工程 | 两个 Python 工具均通过 `py_compile`。已核对 Runtime 装载阶段、两套 Target、编辑器依赖边界、8 个物理表面、Git LFS 选择器与受限源目录排除规则。已对照 5.5.2 源码检查模块入口、着色器映射和 OpenWorld 默认地图的 Cook 收集路径。 |
| 引擎现场 | 云端未安装 UE 5.5 编辑器与 UBT。Editor／Game 编译、PIE、R16 编辑器导入与打包启动都需要在安装 UE 5.5 的机器上执行。 |

**Phase 1 本地通过条件**　能编译 Editor 和 Game Target。可打开示例图。导入后项目地图只有一套目标 Landscape，组件总数为 256，源端／海端方向吻合。重开地图后 Edit Layers 和分区仍有效。相机、天气、材质与声景的画面验收按对应阶段执行。美术机位见 [ArtBible.md](ArtBible.md)，原始资产、频道处理及授权路径见 [AssetManifest.md](AssetManifest.md)。

[height]: https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-and-exporting-landscape-heightmaps-in-unreal-engine?application_version=5.5
[land]: https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.5
[wp]: https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.5
[lighting]: https://dev.epicgames.com/documentation/en-us/unreal-engine/using-physical-lighting-units-in-unreal-engine?application_version=5.5
[exposure]: https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.5
[rvt]: https://dev.epicgames.com/documentation/en-us/unreal-engine/runtime-virtual-texturing-in-unreal-engine?application_version=5.5
[shader]: https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/RenderCore/AddShaderSourceDirectoryMapping?application_version=5.5
