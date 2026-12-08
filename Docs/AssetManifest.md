# Cairn Reach 资源来源与导入账本

在首个苔藓峡谷切片中，玄武岩扫描网格决定节理轮廓，米级材质决定贴近岩面的质感，真实测高决定远处谷肩的走向。下列条目保留原始资产 ID，便于复核获取记录。当前交付包含项目生成的地形和 `mossy_rock` 的四张 4K CC0 原始 PNG。其余四套 Poly Haven 扫描材质可一键获取，补充模型、DEM 与录音按条目获取。核查日期为 2026-12-08。

## 可直接解析的 CC0 扫描材质

以下五套来自 Poly Haven。作者及实物覆盖宽度取自其资产目录，输入分辨率默认 4096 × 4096。该库公布的采集方法包括摄影测量与光度立体扫描。`river_small_rocks` 的上游作者记录含 Photography，`coast_sand_05` 同时标明 Photography 与 Aerial，`aerial_grass_rock` 标明 Aerial。`forrest_ground_03` 与 `mossy_rock` 的作者署名为 All。五条记录均未逐项说明最终采用的三维重建算法。标杆实景摄影测量的证明见下方 ambientCG 与 PersScans 两条。商业使用及再分发遵循 CC0 1.0。在线 API 另有服务条款，工具以项目名称发送 User-Agent 并在结果标明来源。[采集方式](https://docs.polyhaven.com/en/faq) · [资产许可](https://polyhaven.com/license) · [API 条款](https://github.com/Poly-Haven/Public-API/blob/master/ToS.md)

| 地貌与放置范围 | 上游 ID 与作者 | 实物宽度 | UE 目标目录及来源 |
|---|---|---:|---|
| 冰斗林。针叶、细枝、裸土堆在根间与坡脚 | `forrest_ground_03` · Rob Tuytel，保留原始拼写 | 2.00 m | `/Game/Cairn/Materials/Scans/forrest_ground_03` · [原件](https://polyhaven.com/a/forrest_ground_03) |
| 辫状谷。低水位出露的细砾滩，对照磨圆度划分砂砾边界 | `river_small_rocks` · Rob Tuytel，Rico Cilliers | 2.90 m | `/Game/Cairn/Materials/Scans/river_small_rocks` · [原件](https://polyhaven.com/a/river_small_rocks) |
| 苔藓峡谷。阴湿面局部覆盖，保留干燥节理裸面。此条目的岩性未经鉴定 | `mossy_rock` · Rob Tuytel | 3.00 m | `/Game/Cairn/Materials/Scans/mossy_rock` · [原件](https://polyhaven.com/a/mossy_rock) |
| 风蚀草甸。远景裸岩与草岛斑块，仅贡献宏观色泽与覆盖率 | `aerial_grass_rock` · Rob Tuytel | 15.0 m | `/Game/Cairn/Materials/Scans/aerial_grass_rock` · [原件](https://polyhaven.com/a/aerial_grass_rock) |
| 海岸。退潮滩肩大面积砂砾底色，近景另用米级砂砾和散石 | `coast_sand_05` · Rob Tuytel，Dario Barresi | 25.0 m | `/Game/Cairn/Materials/Scans/coast_sand_05` · [原件](https://polyhaven.com/a/coast_sand_05) |

已随包提供 `ContentSource/CC0/PolyHaven/mossy_rock/4k/`，共 121,107,682 字节。下表给出 API 公布并在沙盒对成品复核的 MD5，可用 `md5sum T_mossy_rock_*.png` 离线核验。

| 通道 | BC | N | ARM | H |
|---|---|---|---|---|
| MD5 | `2b91854d00408b01d7fc76e700502421` | `7c5193760a66dc0978e609782f355cec` | `c92ee923c06a508ca74b723c07eca517` | `eb774d94fbc38a0e077a91abd801a798` |

在项目根目录运行。解析模式请求实时文件清单，仅打印 JSON。下载时，工具按上游声明的文件长度与 MD5 校验每一张图，核验成功后用临时文件原子替换。已有文件通过校验后可复用。默认完整清单本次共 891,802,179 字节，实际下载以当日 API 响应为准。

```sh
python3 Tools/fetch_cc0.py --resolve-only
python3 Tools/fetch_cc0.py --asset mossy_rock
python3 Tools/fetch_cc0.py --asset river_small_rocks --res 2k --resolve-only
python3 Tools/fetch_cc0.py
```

原件目录为 `ContentSource/CC0/PolyHaven/<上游 ID>/<4k 或 2k>/`。将所选分辨率的四张 PNG 导入表中的目录。两套分辨率共用同一组 UE 名称，可以在同一资产上 Reimport。下载结果的 JSON 逐项包含对应来源 URL、尺寸字节数与 MD5，可重定向保存为制作批次记录。

| 文件名后缀 | 来源通道 | UE 5.5 导入与使用 |
|---|---|---|
| `T_<ID>_BC.png` | Diffuse | 开启 sRGB，材质执行 sRGB 解码后再限定线性反照率 |
| `T_<ID>_N.png` | nor_dx | Normalmap 压缩、关闭 sRGB，DirectX 切线约定，保持 Green Channel 原向 |
| `T_<ID>_ARM.png` | arm | Masks 压缩、关闭 sRGB。R 为 AO，G 为 roughness，B 为 metallic，岩石有机质使用非金属响应 |
| `T_<ID>_H.png` | Displacement | 关闭 sRGB，从 R 读取线性高度。保留源 PNG 位深，有实物量测再换算为厘米。普通地面用于层间过渡，英雄岩石单独审核位移 |

## 标杆切片与补充资产

| 资产及决策 | 本地原件 → UE 目标目录 | 许可证及原件链接 |
|---|---|---|
| ambientCG Rock059。上游标记 Height field photogrammetry，提供 4K PNG。在峡壁近景比对凸起边缘、苔毯厚度与植被接缝 | `ContentSource/CC0/ambientCG/Rock059/4k/` → `/Game/Cairn/Materials/Scans/Rock059` | CC0 1.0。[原件](https://ambientcg.com/a/Rock059) · [4K PNG](https://ambientcg.com/get?file=Rock059_4K-PNG.zip) · [许可](https://docs.ambientcg.com/license/) |
| Poly Haven Rock Moss Set 01。Kless Gyzen 的六块林地散石，使用真实轮廓与实际尺寸，放在峡壁崩积带交界。树干附近选择有埋深的单石 | `ContentSource/CC0/PolyHaven/rock_moss_set_01/` → `/Game/Cairn/Environment/Rocks/RockMossSet01` | CC0 1.0，模型手动获取，材质选 4K。[原件](https://polyhaven.com/a/rock_moss_set_01) · [许可](https://polyhaven.com/license) |
| Fab，PersScans 的 Basalt Columns Cliff Wall – Iceland 3D Scan。柱状节理轮廓与断面构成英雄岩壁，核对岩柱尺寸、顶面和扫描盲区，再启用 Nanite | `ContentSource/Restricted/Fab/PersScans/BasaltColumnsCliffWall/` → `/Game/Cairn/Restricted/Fab/PersScans/BasaltColumnsCliffWall` | 按获取时的 Fab 档位及许可留档。Fab Standard 允许整合到作品，源文件须按协议控制分发。[商品](https://www.fab.com/listings/f34540c6-2c61-47cd-a67b-95dba4596d94) · [Fab EULA](https://www.fab.com/eula) |
| Fab，Quixel Megascans 的 Icelandic Rock Cliff。切片中作为不同尺度的断崖候选，先对照地质照片筛岩性 | `ContentSource/Restricted/Fab/Quixel/IcelandicRockCliff/` → `/Game/Cairn/Restricted/Fab/Quixel/IcelandicRockCliff` | 使用 Fab 获取凭证对应的许可。历史 Quixel 授权按原凭证。工程 Git 排除原件与导入资产。[商品](https://www.fab.com/listings/ba45f02c-aa7d-49ea-9c1c-b2261f813365) · [Fab EULA](https://www.fab.com/eula) |

TextureCan 的 Tree Roots on Muddy Ground（Ground 0044）可作为根系咬地形态的布局参考。页面将制作方法标为 Procedural / Substance Designer，本作近景根系采用可溯源的实物扫描。[原件说明](https://www.texturecan.com/details/621/) · [CC0 条款](https://www.texturecan.com/terms/)

## 真实 DEM 引用

| 数据与适用尺度 | 本地输入位置 | 授权及数据入口 |
|---|---|---|
| Copernicus GLO-30 Public。冰岛 N64°、W018° 原始 COG，适合谷向与集水区骨架。它是约 30 m 的 DSM，含地表物，高纬经向和纬向角采样间隔可不同。采用 EGM2008 高程，近景岩壁另行制作 | `ContentSource/Restricted/DEM/Copernicus/Copernicus_DSM_COG_10_N64_00_W018_00_DEM.tif` | Copernicus WorldDEM-30 免费许可，含署名要求。[现成 GeoTIFF](https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N64_00_W018_00_DEM/Copernicus_DSM_COG_10_N64_00_W018_00_DEM.tif) · [数据说明](https://registry.opendata.aws/copernicus-dem/) · [许可 PDF](https://docs.sentinel-hub.com/api/latest/static/files/data/dem/resources/license/License-COPDEM-30.pdf) |
| USGS 3DEP，华盛顿州 Glacier Peak 2014，1 m 高程栅格。适合读取北美冰川谷剖面、冰碛侧脊尺度。选区以瓦片元数据为准 | `ContentSource/Restricted/DEM/USGS/USGS_one_meter_x59y535_WA_GlacierPeak_2014.tif` | USGS 自制数据通常属美国公有领域，保留数据出处并查瓦片对第三方采集的说明。[现成 GeoTIFF](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/WA_GlacierPeak_2014/TIFF/USGS_one_meter_x59y535_WA_GlacierPeak_2014.tif) · [3DEP](https://www.usgs.gov/3d-elevation-program) · [版权政策](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) |
| OpenTopography 分发的 NPS Survey of Mount Rainier, WA, 2021。SfM DSM 分辨率 0.67 m，NAD83 / UTM 10N，NAVD88（GEOID12B）。东、西架次重叠处有测量差异，可取单侧冰川槽谷样段 | `ContentSource/Restricted/DEM/OpenTopography/WA21_Rainier_AOI.tif` | 数据集页面列 CC BY 4.0，发行署名 National Park Service (2023)，Distributed by OpenTopography，注明裁剪与重采样。[选区与许可](https://portal.opentopography.org/raster?opentopoID=OTSDEM.072023.26910.2) · [DOI](https://doi.org/10.5069/G92Z13Q7) |

工具以 WGS84 经纬度指定的中心建立局部米制投影。输入单波段栅格须覆盖完整的 8 km × 2 km 图幅。以下命令截取冰岛上述瓦片，在独立目录写入派生文件。

```sh
python3 Tools/prepare_height.py --geotiff ContentSource/Restricted/DEM/Copernicus/Copernicus_DSM_COG_10_N64_00_W018_00_DEM.tif --center -17.5 64.5 --out-dir ContentSource/Restricted/DEM/Derived
```

公开发行时，附上来源、访问日期、空间基准、裁切范围和处理记录。Copernicus 许可第 6 条对修改数据规定的来源及责任说明原文如下。[许可 PDF](https://docs.sentinel-hub.com/api/latest/static/files/data/dem/resources/license/License-COPDEM-30.pdf)

> produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved
>
> The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30

## 现场音频

Freesound 许可逐条核验。下载 Original 后以原采样率存档，制作版统一到 48 kHz。脚步按单次落脚切段。近场水流检查单声道折叠相位。立体声风床保留空间宽度。以下是音景和扩展录音的来源与拟用名称。当前可播放的八组脚步音及其实际导入路径见本页末尾。

| 用途与来源录音 | 源目录 → UE 目标 | 许可及来源 |
|---|---|---|
| 小溪近场 `stream_finland1.wav`，OneTwo_BER，61.28 s / 44.1 kHz。芬兰林间水流，可截取稳定流速片段 | `ContentSource/CC0/Freesound/635442/` → `/Game/Cairn/Audio/Ambience/Water/SW_StreamFinland` | CC0 1.0。[原件 635442](https://freesound.org/people/OneTwo_BER/sounds/635442/) |
| 松林风声，Félix Blume，262.37 s / 96 kHz。美国新墨西哥州现场、MS 转 L/R，含鸟与蟋蟀。只采用与北欧季节、物种相符的风段 | `ContentSource/CC0/Freesound/655501/` → `/Game/Cairn/Audio/Ambience/Wind/SW_PineGust` | CC0 1.0。[原件 655501](https://freesound.org/people/felix.blume/sounds/655501/) |
| 碎石脚步 Hiking Boot Footsteps on Gravel，Fission9，2.73 s / 48 kHz，四次落脚，保留每次触地至尾音 | `ContentSource/CC0/Freesound/521588/` → `/Game/Cairn/Audio/Footsteps/Gravel/SW_GravelBoot_01` 至 `SW_GravelBoot_04` | CC0 1.0。[原件 521588](https://freesound.org/people/Fission9/sounds/521588/) |
| Sonniss GDC 2024，Dramatic Cat 的 Brittany 近距海浪款 `Ocean small waves flowing between rocks very close perspective Stereo.wav`，用于岩缝淌浪 | `ContentSource/Restricted/Sonniss/GDC2024/DramaticCat/` → `/Game/Cairn/Restricted/Sonniss/GDC2024/SW_WavesBetweenRocks` | GDC Bundle License，允许嵌入商业游戏。原始与可提取的音效库留在受限制作环境。[合集](https://sonniss.com/gameaudiogdc/) · [原曲目表](https://docs.google.com/spreadsheets/d/1HAJdNA-QIug2IZjUV-DwCo1IZ-XJ4Vv9gWIaumNScfc/edit?usp=sharing) · [许可](https://sonniss.com/gdc-bundle-license/) |
| BBC Sound Effects 海岸馆藏，作为波组间隔与岸壁混响的试听参考。确定具体编号并通过 Pro Sound Effects 获取商业授权后方可纳入成品 | 取得商业授权后的原件目录 `ContentSource/Restricted/BBC/Coast/` → `/Game/Cairn/Restricted/BBC/Coast` | 免费 RemArc 许可限个人、教育或研究等许可用途，商业授权另行办理。[馆藏筛选](https://sound-effects.bbcrewind.co.uk/search?q=sea) · [许可](https://sound-effects.bbcrewind.co.uk/licensing) |

随包的 CC0 苔藓岩面 PNG 是可离线导入的源资产。其余清单在制作端按需落实授权和导入。受限条目的账户凭据、下载包、授权凭证、导入生成的 `.uasset` 留在对应受限目录或工作室授权存储中。仅将权利明确、允许分发的文件纳入 Git LFS。搭建八表面音库时按实际录音核验碎石、湿泥、草、浅水、木、雪、岩、针叶的接触声与鞋底类型，保留录音 ID、切段区间及采录环境。

## 随库的八种脚步声

`ContentSource/CC0/Footsteps/<surface>/SW_<surface>_01.wav` 与 `_02.wav` 为两次不同落脚或拟音。引导脚本逐项导入到 `/Game/Cairn/Audio/Footsteps/<surface>/`，并建立 `/Game/Cairn/Physics/PM_<surface>`。以下 16 条随库音频均来自 CC0 来源。制作版统一为 48 kHz、单声道、16 位 PCM，裁去静默并做短淡入淡出及峰值调整。

| 表面 | 录音、片段与来源 |
| --- | --- |
| Gravel | Ali_6868 的 gravel footsteps，经 congusbongus 合集切分。使用压缩包内单独授权为 CC0 的 `gravel/0.ogg` 与 `1.ogg`。[原录音包](https://freesound.org/people/Ali_6868/packs/21608/) · [切分版本](https://opengameart.org/content/footsteps-on-different-surfaces) |
| WetMud | rubberduck 实录的泥地挤压声，取 `mud_01.ogg`、`mud_02.ogg` 作湿泥落脚拟音。[25 CC0 mud SFX](https://opengameart.org/content/25-cc0-mud-sfx) |
| Grass | Ali_6868 录制的干草地左右脚，取 Freesound 高质量预听版。[左脚 384860](https://freesound.org/people/Ali_6868/sounds/384860/) · [右脚 384869](https://freesound.org/people/Ali_6868/sounds/384869/) |
| ShallowWater | Peludo 的水桶拟音。`splash1.wav` 的 0.49–1.18 秒与 `splash2.wav` 的 0.63–1.34 秒用作鞋底入水瞬态。[原件与制作说明](https://opengameart.org/content/water-splash-and-sand-footsteps) |
| Wood | TinyWorlds 的不同表面音效，选 `wood01.ogg`、`wood02.ogg`。[Different Steps](https://opengameart.org/content/different-steps-on-wood-stone-leaves-gravel-and-mud) |
| Snow | Corsica_S 录制、Iwan Gabovitch 切分的覆雪砾地脚步，选 `Walking_on_snow_covered_gravel_01.flac`、`_02.flac`。[录音、授权及切分说明](https://opengameart.org/content/42-snow-and-gravel-footsteps) |
| Rock | Fantozzi 录制、qubodup 整理的 `Fantozzi-StoneL1.flac`、`Fantozzi-StoneR1.flac`。[Fantozzi's Footsteps](https://opengameart.org/content/fantozzis-footsteps-grasssand-stone) |
| PineLitter | UnplugTheFridge 实录登山鞋踩过带松针的砂质土。取高质量预听版中的 4.03–4.48 秒与 4.52–4.96 秒。[原件 529224](https://freesound.org/people/UnplugTheFridge/sounds/529224/) |
