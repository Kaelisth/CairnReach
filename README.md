# Cairn Reach

Cairn Reach 是一个用 **Unreal Engine 5.5.x** 制作的第一人称峡湾漫游项目。路线沿融水从西向东延伸 8 km，从冰斗的谷肩下到辫状溪谷，穿过玄武岩峡口，再经草甸阶地走向海崖。第一块美术标杆位于沿谷 3.5–4.5 km 的苔藓峡谷。

Phase 2–3 交付了 C++ 运行时、材质节点与编辑器建图脚本。下方先看五段地形的行走视角。[跳至 UE 5.5 启动步骤](#在-ue-55-中运行)

## 五段地貌的第一视角

五个机位都在交付的 R16 地表上方 **1.70 m**，分辨率均为 **1920 × 1080**。离线渲染器按海拔和坡度着色，沿太阳方向查询地形遮挡，并按视线距离与谷底高度积算晨雾。可用这些图核对地平线、坡折和谷壁遮挡。植被、水体资产与引擎光照的现场效果需在 UE 中查看。机位的 X 为从西端向下游的距离，Y 向南为正。

### 冰斗 · 从谷肩回望

X 1300 m，Y +260 m，水平视场 75°。远近两侧谷肩在画面中央收拢，可以读出冰斗出口的宽度。

![冰斗谷肩第一人称视角，回望层叠的谷壁和雾中的出口](Docs/previews/cirque.png)

### 辫状溪谷 · 俯看融水通道

X 2400 m，Y +540 m，水平视场 75°。机位在南岸坡面，向下俯视 12°，浅槽与砾质河床的交错在这个角度最清楚。

![从辫状溪谷南岸的坡面俯看宽谷、河床浅槽和对岸山体](Docs/previews/outwash.png)

### 玄武岩峡谷 · 在崖脚抬头

X 3980 m，Y −160 m，水平视场 78°。机位进入标杆切片，在低处仰视 7°，可见近侧峡壁怎样截断天空。

![在标杆峡谷的低处仰看玄武岩峡壁与两壁之间的天光](Docs/previews/gorge.png)

### 风蚀草甸 · 回望阶地

X 5620 m，Y −240 m，水平视场 65°。视线掠过缓坡和低脊，可以和上游峡谷的封闭构图对读。

![草甸阶地近处的缓坡、低脊和晨雾中的远山](Docs/previews/heath.png)

### 海崖 · 看向岬角与海面

X 7580 m，Y −523 m，水平视场 73°。从北侧崖肩俯看岬角，海平面提供了比较崖高和出海口尺度的参照。

![海崖肩部的第一人称视角，岬角、谷口与海平面同框](Docs/previews/coast.png)

![沿谷五段地貌的位置、苔藓峡谷标杆范围和横谷剖面](ContentSource/dem/cairn_reach_preview.png)

## 在 UE 5.5 中运行

Windows 需要 Git LFS、UE 5.5.x、Visual Studio 2022 的「使用 C++ 的游戏开发」工作负载和 Windows SDK。先取得完整的高程、扫描贴图和脚步录音。

```sh
git lfs install
git clone https://github.com/Kaelisth/CairnReach.git
cd CairnReach
git lfs pull
```

编译 `CairnReachEditor`（Development Editor / Win64），打开 `CairnReach.uproject`。在编辑器 **Tools → Execute Python Script** 选择 `Scripts/EditorPython/bootstrap_cairn.py`。首次运行会从 Open World 模板建立 `/Game/Cairn/Maps/L_CairnReach`，创建五个 Data Layer、三套主材质、天气参数集合、两套 RVT、物理材质和脚步声音。[编译与自动化命令](Docs/TDD.md)

1. 在新建的项目关卡打开 World Partition 窗口，加载模板示例地形覆盖的区域，移除示例 Landscape 及其 Streaming Proxies。
2. 进入 **Landscape → Manage → New → Import from File**，选取 `ContentSource/dem/cairn_reach.r16`。核对 **8129 × 2033** 个顶点、**127 quads / 2 × 2 sections / 32 × 8 components**。启用 **Edit Layers**，关闭 **Flip Y Axis**。交付地形的 XY Scale 为 **98.42519685**，Z Scale 为 **256**，中心 Location 为 **(400000, 0, 0) cm**，旋转为零。
3. 点击 **Import**，保存地图及外部 Actor。再次运行同一脚本。它会核对 256 个组件的位置、绑定 Landscape 材质和两个 RVT、设置 WaterZone，并在可行走的地面上放置出生点。成功保存后，默认启动图切换到项目关卡。点击 **Play** 开始漫游。[地形坐标与复查方法](Docs/TDD.md#三步导入到-world-partition-关卡)

| 操作 | 键位或命令 |
| --- | --- |
| 行走、环顾 | WASD 和鼠标，或手柄左右摇杆 |
| 打开摄影面板 | P 或手柄菜单键；Esc、P 或同一菜单键返回 |
| 调整摄影 | 焦距、光圈、手动对焦距离、曝光补偿、快门、太阳高度和天气。照片按钮将无面板画面保存到 `Saved/Screenshots/` 对应平台目录 |
| 关闭步态晃动 | 控制台输入 `cairn.Camera.Gait 0`；设为 `1` 恢复 |
| 天气过渡 | `cairn.Weather Rain 12` 在 12 秒内过渡到雨天。可选 `Clear`、`HighCloud`、`ValleyFog`、`Overcast`、`Rain`、`Squall` |
| 检查光照 | `cairn.SunElevation 12` 设置太阳高度角，`cairn.Weather.Status` 输出当前天气数值 |

摄影面板关闭后恢复进入时的镜头设置，太阳和天气继续按所选状态演变。脚步按已行走的地面距离触发。碎石、湿泥、草、浅水、木板、雪、岩石和针叶落层各有两段实录；要在关卡中试听某一表面，将相应的 `PM_*` 物理材质赋给可碰撞的测试地面。[录音来源与导入路径](Docs/AssetManifest.md)

## 重绘预览与查阅工程

在仓库根目录可重绘全部五个机位。只看标杆峡谷时，将第二条命令换成 `python Tools/render_previews.py --view gorge --out-dir Saved/PreviewCheck`。PNG 自带相机参数和源高程 SHA-256。

```sh
python -m pip install numpy pillow
python Tools/render_previews.py
```

| 内容 | 入口 |
| --- | --- |
| 角色、天气、摄影、脚步与自动化测试 | [Runtime 源码](Source/CairnReach/) · [本地验收步骤](Docs/TDD.md) |
| 抗平铺、三平面、距离混合、湿润与风场 | [着色器接口](Shaders/README.md) · [材质建图脚本](Scripts/EditorPython/cairn_materials.py) |
| 地形、岩脚接触与世界高度 | [RVT 节点与排查指南](Docs/RVT_Interaction.md) |
| 五区生态布置与英雄样条 | [PCG 节点制作指南](Docs/PCG_CairnReach.md) · [美术标杆](Docs/ArtBible.md) |
| 高程、实景扫描与音源 | [高程生成工具](Tools/prepare_height.py) · [CC0 扫描拉取工具](Tools/fetch_cc0.py) · [资产与许可](Docs/AssetManifest.md) |

云端已执行 Python 语法检查、独立 C++ 逻辑测试、SM6 HLSL 编译和五机位重复渲染。UE 5.5 编辑器中的 UBT 链接、材质编译、PIE 与 Cook 仍待实机验收。工程中的 `.umap` 和 `.uasset` 由本地编辑器生成并保存。
