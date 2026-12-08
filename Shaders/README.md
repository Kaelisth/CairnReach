# Cairn Reach 材质着色器

Runtime 模块在 `PostConfigInit` 把工程的 `Shaders/` 目录映射到虚拟根 `/CairnReach`。材质 Custom 节点的 Include File Paths 使用完整虚拟名，例如 `/CairnReach/CairnHex.ush`。Cook 会把编译结果写入目标平台着色器库。

| 文件 | 接口与坐标 |
| --- | --- |
| [CairnCommon.ush](CairnCommon.ush) | 安全归一化、整数晶格哈希、平滑噪声。在线性空间钳制反照率，普通表面区间为 0.02–0.90，雪上限为 0.92。 |
| [CairnHex.ush](CairnHex.ush) | 输入连续重复空间 UV，返回三个平移后的采样位置及归一化权重。底色、法线、ARM、高度共享晶格。 |
| [CairnTriplanar.ush](CairnTriplanar.ush) | 输入世界厘米和实物纹理宽度，生成 YZ、ZX、XY 投影；按几何法线加权，将解码后的法线扰动合并回世界空间。 |
| [CairnSurface.ush](CairnSurface.ush) | 宏微距离混合、岩脚接触、孔隙湿润与低坡积水。干表面、雨膜粗糙度和受水膜压平的法线分别求值。 |
| [CairnWind.ush](CairnWind.ush) | 根据世界位置、风速（m/s）、阵风及顶点权重，输出以厘米计的植被顶点位移。 |

`CairnHexTiling` 采样在像素阶段使用显式梯度。先在每个轴投影的连续 UV 上求 `DDX`、`DDY`，随后进行晶格平移。每个纹理采样的 MipValueMode 为 Derivative，两条梯度分别连接 `DDX(UVs)` 和 `DDY(UVs)`。这样相邻晶格切换偏移时仍使用连续的 mip 足迹。运行时类负责生成四个坐标／权重引脚，建图脚本负责采样与混合。[节点实现](../Source/CairnReach/Private/MaterialExpressionCairnHex.cpp) · [材质建图](../Scripts/EditorPython/cairn_materials.py) · [双 RVT 接触流程](../Docs/RVT_Interaction.md)
