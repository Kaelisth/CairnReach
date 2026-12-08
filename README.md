# Cairn Reach

Cairn Reach 是使用 **Unreal Engine 5.5.x** 开发的第一人称风景漫游项目。路线沿一条 8 km 长、2 km 宽的峡湾谷地展开。从冰斗针叶林出发，融水在宽谷中分汊，穿过背阴的玄武岩苔藓峡谷，再经过风蚀草甸抵达海崖。

**当前进度为 Phase 0–1。** 仓库已包含 C++ 工程骨架、可导入的峡湾高度图，以及 Poly Haven 苔岩的四张 4K CC0 源贴图。第一人称移动、动态天气、摄影模式和脚步声列入 Phase 2。

![峡湾高度场的山体阴影图，标出五段地貌、苔藓峡谷标杆区和横谷剖面](ContentSource/dem/cairn_reach_preview.png)

这张图由高度数据计算而成。图中方框圈出沿谷 3.5–4.5 km 的 **1 km² 苔藓峡谷**，是首个美术标杆区。下方剖面取自 4 km 处，可用来核对导入后的谷底宽度和两岸高差。

## 在 UE 5.5 中打开峡湾

Windows 开发环境需要 UE 5.5.x、Visual Studio 2022 的「使用 C++ 的游戏开发」工作负载、Windows SDK 和 Git LFS。

```sh
git lfs install
git clone https://github.com/Kaelisth/CairnReach.git
cd CairnReach
git lfs pull
```

1. 从工程根目录编译 `CairnReachEditor`（Win64 / Development），打开 `CairnReach.uproject`。首次启动会进入引擎自带的 Open World 示例地图。[编译与启动命令](Docs/TDD.md#从解压到首次运行)
2. 从 Open World 模板创建项目地图，清理副本里的示例地形，再导入 `ContentSource/dem/cairn_reach.r16`。同目录的 JSON 记录了矩形尺寸、缩放和位置。开启 **Enable Edit Layers** 后，核对导入预览为 **8129 × 2033 个顶点、32 × 8 个组件**。[三步导入指南](Docs/TDD.md#三步导入到-world-partition-关卡)

## 地形与扫描资产

默认高度图使用种子 `5501` 构建，高程为 −28.10 至 644.94 m。重新生成时，可用 `Tools/prepare_height.py` 的 `--out-dir` 指定输出目录，也可通过 `--geotiff` 从实测 DEM 裁取同样大小的区域。[工具用法与地形校验](Docs/TDD.md#再生成与校验)

随仓库提供的苔岩贴图包括底色、DirectX 法线、AO／粗糙度／金属度合并图及高度图。在工程根目录运行 `python Tools/fetch_cc0.py --resolve-only` 可查看五套候选扫描材质的 4K 下载清单。每项资产的作者、许可和 UE 导入路径见[资源清单](Docs/AssetManifest.md)。

地形重复生成、真实 DEM 重采样和贴图文件校验已在云端完成。UE 编辑器内的编译、导入、运行与打包仍待本地验证。[技术设计与验收记录](Docs/TDD.md) · [五段地貌与标杆镜位](Docs/ArtBible.md) · [工程协作约定](AGENTS.md)
