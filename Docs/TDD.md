# Cairn Reach · 技术设计与本地验收

**Unreal Engine 5.5.x · Windows x64。** 本次交付包含第一人称角色、Slate 摄影面板、天气与灯光、八类脚步、材质着色器和编辑器建图脚本。首次打开工程时引擎载入 Open World 模板。完整的峡湾世界通过两次运行建图脚本和一次 Landscape 导入，在本机生成 UE 二进制资产。

## 从解压到首次运行

将整个工程放在可写目录。从 Git 获取时安装 Git LFS 并执行 `git lfs pull`，确认 R16、4K 源贴图和 WAV 都是完整文件。Windows 需要 UE **5.5.x**、Visual Studio 2022 的 **Game development with C++** 工作负载，以及 5.5 UBT 支持的 MSVC 和 Windows SDK。在工程根目录打开 PowerShell，按安装位置调整第一行。关闭正在运行的编辑器再编译。

```powershell
$UE = 'C:\Program Files\Epic Games\UE_5.5'
$Project = (Resolve-Path '.\CairnReach.uproject').Path
$Build = Join-Path $UE 'Engine\Build\BatchFiles\Build.bat'
& $Build CairnReachEditor Win64 Development "-Project=$Project" -WaitMutex
if ($LASTEXITCODE -ne 0) { throw "Editor target build failed" }
& $Build CairnReach Win64 Development "-Project=$Project" -WaitMutex
if ($LASTEXITCODE -ne 0) { throw "Game target build failed" }
& "$UE\Engine\Binaries\Win64\UnrealEditor.exe" "$Project" -log
```

等待首轮着色器编译。在编辑器中保存当前改动，退出 PIE，用 **Tools → Execute Python Script** 运行工程内的 `Scripts/EditorPython/bootstrap_cairn.py`。首次运行会从引擎模板建立 `/Game/Cairn/Maps/L_CairnReach`，创建五个生物区 Data Layer、八个物理材质、脚步 SoundWave、天气 MPC、扫描材质与两个 RVT 资源。若地图尚无符合合同的 Landscape，脚本在 Output Log 打印导入步骤。打开已有的 Phase 1 项目地图时，脚本会复用它。在已导入正确地形的项目中直接从第二轮配置继续。[编辑器脚本](../Scripts/EditorPython/bootstrap_cairn.py)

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

1. 首轮脚本运行后确认当前地图为 **`/Game/Cairn/Maps/L_CairnReach`**。在 World Partition 编辑器加载模板示例地形覆盖的分区。若使用新建副本，在这份项目地图内移除模板 Landscape 及其 Streaming Proxies，保留天空与光照。已有正确尺寸的 Phase 1 Landscape 可直接复用。
2. 进入 **Landscape → Manage → New → Import from File**，选 `ContentSource/dem/cairn_reach.r16`，保持相邻 `cairn_reach.json` 同名。打开 **Enable Edit Layers**，关闭 **Flip Y Axis**，核对导入分辨率 **8129×2033**。选择 **127×127 / 2×2 / 32×8**，总组件数应为 **256**。`[/Script/Landscape.LandscapeSettings]` 里的 `MaxComponents=512` 限定每轴组件数。XY Scale 都填 **98.42519685**，默认雕塑的 Z Scale 填 **256**，旋转归零。在 **Location** 填 (400000, 0, 0) cm，这是 UE 新建面板的中心。默认雕塑海平面 Z=0 cm，生成的 Landscape Actor 平面原点为西北角 (0, −100000) cm。
3. 点击 **Import**，保存地图和外部 Actor，再运行同一份 `bootstrap_cairn.py`。脚本核对 256 个组件的格点、位置、旋转、缩放和 Edit Layers，为地形与所有关联代理分配主材质及 RVT，配置两座 RVT Volume、一座 WaterZone 和位于可走地面上方的 `Cairn.Start` 出生点。Output Log 应报告 `256 terrain components`。保存成功后脚本会将仍指向模板的工程默认地图切到项目地图，并保留自定义的地图选择。重新打开项目地图，核对首尾分区和峡谷标杆切片。[5.5 高程导入][height] · [5.5 Landscape 技术指南][land] · [5.5 Open World 模板][wp]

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
| 抗平铺合同 | 同一纹理组的底色、法线、粗糙度共享晶格、随机偏移与比例。三平面每个投影先求 **DDX(UV × Tiling)**、**DDY(UV × Tiling)**，随后做晶格随机偏移。各 TextureSample 显式设 **MipValueMode = Derivative** 并接这两路连续梯度。旋转 UV 时同样旋转梯度与切线空间法线。湿润、孔隙积水和风场取统一世界单位，宏／微混合随距离连续变化。在慢移与掠射角下检查格线和 1 px 闪缝。 |
| 分区与 HLOD | 按行进路线流送。远处剪影关键的山肩和海岬需有对应 HLOD 或持续可见的远景代理。崖底近场碎石随本地分区加载。脚本已创建冰斗林、辫状河、玄武岩峡谷、草甸、海崖五个运行时 Data Layer 实例。后续布景时归属到对应层，加载范围交由 WP。连续穿越入口、峡口、海岬并回望，记录 HLOD 接替时的轮廓、高光和阻塞加载。 |
| PCG | 坡度由地形梯度求得，曲率用米制邻域。河岸用到河样条的有符号横距和相对水位。将坡向与太阳／天空可见性、海拔、渗水线合并成湿苔适生度，再扣除大树冠层、小径与人工 Exclusion Volume。英雄样条可修正视廊。跨分区用稳定的世界坐标和种子重算边缘邻域，在两个相邻 cell 比对漏种、重叠和树根悬浮。 |
| 资源预算 | 默认纹理池 8192 MiB，按显存限制流送，静态光照关闭。UE 5.5 用实际注册的 `r.MegaLights.EnableForProject=0` 和 `r.MegaLights.Allowed=0` 关闭 MegaLights。需求中的 `r.MegaLights.Enable` 在核查的 5.5.2 中未注册。以同一相机高度和路线记录 `stat unit`、`stat gpu`、`stat streaming`。注明显卡、分辨率、TSR 内分辨率、天气与热／冷缓存。先定位纹理换页、RT 场景或阴影更新的来源，再调资产。 |

## 漫游、摄影和天气

| 输入或系统 | 实际行为和现场检查 |
| --- | --- |
| 第一人称移动 | `WASD`／手柄左摇杆行走，鼠标／右摇杆看向。普通模式零 HUD，视点站高约 1.65 m，平地满速 1.55 m/s。沿同一坡面上行、横切、下行，检查加减速、缓和的坡度镜头与脚步节律。控制台 `cairn.Camera.Gait 0` 关闭镜头步态与坡度反馈，`1` 恢复。 |
| Slate 摄影 | `P` 或手柄 Menu／Start 键打开。面板暂停角色输入，世界继续运行。可调焦距、光圈、手动对焦距离、曝光补偿、快门、太阳高度及六种天气。“保存照片”截取不含面板的画面。`P`、`Esc` 或同一手柄键关闭，镜头恢复打开前的光学设置。太阳与天气继续使用选定状态。检查连续打开／关闭后的鼠标捕获和移动。 |
| 物理大气 | `UCairnWeatherSubsystem` 向 `ACairnAtmosphereController` 发送连续状态。控制器复用关卡灯光、天空、云与雾组件，缺项才补建。有多个候选时优先选择带 `Cairn.Atmosphere.Primary` 标签的所有者，月亮光索引 1 另行保留。晴天太阳的参考照度为 120,000 lx。MPC 的 `Wetness`、`Puddles`、`Gust` 为 0–1，`WindSpeed` 单位为 m/s。 |
| 空间脚步 | 落地后累计相对脚下支撑物的水平位移，接触时查询命中的物理材质，以 `EPhysicalSurface` 在八类表面的驻留录音间轮换并在脚底空间位置播放。导入会生成每类两条 SoundWave。Landscape 默认 Gravel，岩石和叶片母材质分别关联 Rock、Grass。验收其余表面时，将对应 `/Game/Cairn/Physics/PM_*` 指派给一块可走的碰撞面，再步行跨界。降雨引起的视觉湿润与碰撞面指派分别由天气和物理材质控制。 |

在 PIE 游戏控制台依次执行下列命令，观察未完成的雨势过渡切入谷雾时的连续性。太阳高度单位为度，支持 −6 至 90。`Status` 输出照度参考、色温、云底与云厚、雾和地表驱动值。预设名称为 `Clear`、`HighCloud`、`ValleyFog`、`Overcast`、`Rain`、`Squall`。

```text
cairn.SunElevation 18
cairn.Weather Rain 12
cairn.Weather.Status
cairn.Weather ValleyFog 8
```

## 材质、工程边界与验收

`CairnReach` Runtime 模块在 `PostConfigInit` 把物理 `Shaders/` 注册为虚拟 `/CairnReach`。编辑器和 Cook 在此解析 HLSL 包含文件。打包游戏加载已编译的着色器库。Enhanced Input 对象由反射可见的强引用持有。编辑器专属代码遵循 `WITH_EDITOR` ／ `WITH_EDITORONLY_DATA`，编辑器模块依赖仅可进入 `Target.bBuildEditor` 分支。[5.5 RenderCore 映射 API][shader]

- **材质图**　在 `/Game/Cairn/Materials` 打开 `M_CairnLandscape`、`M_CairnRock`、`M_CairnFoliage`。检查 Material Editor 的编译消息。景观／岩石的晶格节点输出 3 套 UV 与权重，纹理样本的两路导数来自随机偏移之前的连续投影。Static Switch 使用 `True` 和 `False` 输入。以贴地和远景镜位交替检查距离混合、法线方向、降雨后的粗糙度及积水。在有顶点红通道权重的植被网格上检查锁根风摆。
- **RVT**　Landscape 向 `RVT_CairnGround` 写静态干底色、世界法线与粗糙度，向 `RVT_CairnHeight` 写世界高度。岩石材质根据表面与地面的高差混合。把同一块岩体放在谷底和坡壁，核对干／湿天气的接触边缘，以及悬空位置的岩石颜色。WaterZone 由脚本配置覆盖范围，后续水体几何和河道样条按场景制作。[RVT 接触规则](RVT_Interaction.md)
- **重复运行**　脚本重建项目自有的三个主材质图，已有 Data Layer 资产与实例、扫描贴图、物理材质、RVT 和带项目标签的服务 Actor 按身份复用。保存与重新打开后检查两个 RVT Volume、WaterZone、出生点和 32×8 地形组件。需长期保留的美术改动应放在材质实例或独立派生资产。[脚本](../Scripts/EditorPython/cairn_materials.py)
- **后续内容**　独有崖壁和树根、实际植被分布、河流样条、雨滴 Niagara、MetaSounds 多层区域声场、HLOD 烘焙和 Insights 性能实测随内容制作推进。现阶段可用已导入的扫描材质与地形确定这条路线上的尺度、曝光和接触效果。[PCG 生态规则](PCG_CairnReach.md)

## UE 自动化测试与主地图打包

关闭交互编辑器，沿用上述 PowerShell 的 `$UE` 和 `$Project`。用 Development Editor 在无窗口模式运行纯逻辑测试。报告应包含 `CairnReach.Movement`、`CairnReach.Weather` 和 `CairnReach.Footsteps` 各两项，通过数合计六项，失败数为零。每次执行在 `Saved/Automation/CairnReach/` 下建立独立报告目录。以下检查从 `index.json` 按全名确认六项测试的状态。

```powershell
$Cmd = Join-Path $UE 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$Report = Join-Path $PWD ("Saved\Automation\CairnReach\" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
& $Cmd "$Project" -unattended -NullRHI -nosound -nosplash -stdout '-ExecCmds=Automation RunTests CairnReach' '-TestExit=Automation Test Queue Empty' "-ReportExportPath=$Report"
if ($LASTEXITCODE -ne 0) { throw "Automation process failed" }
$Run = Get-Content (Join-Path $Report 'index.json') -Raw -ErrorAction Stop | ConvertFrom-Json
$Passed = @($Run.tests | Where-Object { $_.state -eq 'Success' } | ForEach-Object { $_.fullTestPath })
$Required = 'Movement.GroundGrade', 'Movement.GaitAndFrameRate', 'Weather.Profiles', 'Weather.Transition', 'Footsteps.Distance', 'Footsteps.Variation'
foreach ($Name in $Required) {
    if ($Passed -notcontains "CairnReach.$Name") { throw "Missing successful test CairnReach.$Name" }
}
if ($Run.failed -gt 0) { throw "Automation report contains failures" }
```

完成两轮脚本、保存生成的地图与外部资产后，Cook 项目主地图并把 Win64 Development 包存到 `Saved/PackageSmoke`。软引用的脚步声和材质目录列在 `DefaultGame.ini` 的 `DirectoriesToAlwaysCook`。

```powershell
$Map = '/Game/Cairn/Maps/L_CairnReach'
$Archive = Join-Path $PWD 'Saved\PackageSmoke'
$UAT = Join-Path $UE 'Engine\Build\BatchFiles\RunUAT.bat'
& $UAT BuildCookRun "-project=$Project" -platform=Win64 -clientconfig=Development -build -cook "-map=$Map" -stage -pak -iostore -archive "-archivedirectory=$Archive" -nop4 -utf8output
if ($LASTEXITCODE -ne 0) { throw "CairnReach BuildCookRun failed" }
```

从归档内启动 `CairnReach.exe -log`。日志应能定位到 `/Game/Cairn/Maps/L_CairnReach`，检查晶格 HLSL include、材质编译、缺失软引用、脚步预载与地图流送。若项目使用自定义默认地图，测试时将 `/Game/Cairn/Maps/L_CairnReach` 作为第一个地图参数。离开出生点至相邻格网，回望后重启，核对起点、天气控制、八表面与摄影模式。分别记录引擎补丁版本、显卡和 RHI。独立包的 SM6 画质与 SM5 启动需分别验证。

## 云端验证范围

| 云端实测项目 | 结果 |
| --- | --- |
| 默认地形 | 同一种子两次重新生成，R16 与预览 PNG 逐字节一致。高程 −28.10 至 644.94 m，编码未触及上下限。R16 的 SHA-256 为 `0d4b25204d5408b6be0b1c0de67d727ee36df386e68ac692fa895cd759847786`。16 位灰度 PNG 的无损导入备选经全图像素回读验证。 |
| 实测 DEM | 已实际运行冰岛 N65 W017、N64 W018 两个图幅的 GeoTIFF 导入。N65 W017 对照数据见上文。另验证英尺、波段 scale／offset、含 NoData 的拒绝路径。 |
| CC0 拉取 | 五项资产的 4K 与 2K 实时清单均返回四个 PNG 通道。4K 苔岩原件四张共 121,107,682 字节，逐张复核上游 MD5。重复运行命中四个已验证文件。 |
| 工程 | 两个 Python 工具均通过 `py_compile`。已核对 Runtime 装载阶段、两套 Target、编辑器依赖边界、8 个物理表面、Git LFS 选择器与受限源目录排除规则。已对照 5.5.2 源码检查模块入口、着色器映射和 OpenWorld 默认地图的 Cook 收集路径。 |
| 引擎现场 | 云端未安装 UE 5.5 编辑器与 UBT。Editor／Game 编译、PIE、R16 编辑器导入与打包启动都需要在安装 UE 5.5 的机器上执行。 |

Phase 2–3 的移动、脚步和天气共 6 项 C++ 测试，使用主机数学／断言适配层执行原测试函数，93 次断言全部通过。独立 DXC 成功编译地形主通道、地形 RVT、岩石主通道、植被像素和植被风摆顶点五个 SM6 阶段。仓库全部 6 个 Python 文件通过 py_compile；两次从 R16 全尺寸渲染的五张 1920×1080 PNG 逐字节一致。关键编辑器接口和材质连线按 UE 5.5.2 头文件、引擎实现及 Epic 5.5 Python 文档核对。在 UE 5.5 上实际编译、运行自动化、导入 R16、检查材质编译、进入 PIE 并启动打包主地图，仍须按上节进行。离线地貌图与地表预览用于核对几何和图像处理，最终 Lumen、RVT、雾云、音频与运行性能需要在目标硬件上验收。[美术机位](ArtBible.md) · [资产来源与许可](AssetManifest.md)

[height]: https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-and-exporting-landscape-heightmaps-in-unreal-engine?application_version=5.5
[land]: https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.5
[wp]: https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.5
[lighting]: https://dev.epicgames.com/documentation/en-us/unreal-engine/using-physical-lighting-units-in-unreal-engine?application_version=5.5
[exposure]: https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.5
[rvt]: https://dev.epicgames.com/documentation/en-us/unreal-engine/runtime-virtual-texturing-in-unreal-engine?application_version=5.5
[shader]: https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/RenderCore/AddShaderSourceDirectoryMapping?application_version=5.5
