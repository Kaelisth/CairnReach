# 地形与岩脚的 Runtime Virtual Texture 接触

**验收位置在苔藓峡谷 3.76 km 的崩塌扇。** 选一块有清晰断口的散石，让石底一侧嵌进缓坡，另一侧刚好露出。看向坡面时，湿土的色泽和法线应沿真实交线爬上石脚，石头顶部仍能读出自己的矿物颗粒。树根、崩积块和河岸碎石可沿用同一条接触材质链。扫描模型的埋深和碰撞先在侧视图就位。[标杆机位](ArtBible.md) · [扫描资产来源与实物尺度](AssetManifest.md)

## 在项目世界中定位两套 RVT

在 UE 5.5 编辑器运行 `Scripts/EditorPython/bootstrap_cairn.py`。首次运行会建立地图、资产与主材质。按引导导入 R16 并保存，第二次运行识别全部 256 个组件，配置每个 Landscape Proxy，并保存 World Partition 外部 Actor。打开 `/Game/Cairn/Maps/L_CairnReach`，在 World Outliner 搜索下表的显示名称。[三步导入与工程启动](TDD.md) · [编辑器脚本](../Scripts/EditorPython/bootstrap_cairn.py)

| Outliner 显示名称 | 资产路径 | 材质输出与用途 |
|---|---|---|
| `Cairn Ground RVT` | `/Game/Cairn/Materials/RVT_CairnGround` | UE 界面显示 **Base Color, Normal, Roughness, Specular**。对应 5.5 Python 枚举 `BASE_COLOR_NORMAL_SPECULAR`。缓存干态线性底色、世界法线、粗糙度和 0.5 镜面参数。 |
| `Cairn Height RVT` | `/Game/Cairn/Materials/RVT_CairnHeight` | **World Height**，枚举 `WORLD_HEIGHT`。Landscape 提交世界 Z（cm），引擎按这个 Volume 的垂向范围归一化存储为 R16_UNORM，读端的 `WorldHeight` 引脚还原为世界厘米。 |

两只 Volume 都常驻并绑定同一个 Landscape，Transform 的旋转为零。默认地图的最小 XY 角是 **(0, −100000) cm**，尺寸是 **(800000, 200000) cm**。RVT 的局部包围盒从 0 延伸到 1，所以 Actor 放在最小角，X、Y Scale 填完整跨度。Z 位置取所有已加载地形组件 Bounds 的最低值减 **500 cm**，Z Scale 向上覆盖至最高值加 **500 cm**。重新雕刻大范围地形后再运行引导脚本，两只 Volume 会同时更新；已摆放网格和地形的相对高度仍须复核。独立的 **Cairn Valley Water Zone** 使用中心 **(400000, 0, 0) cm** 和完整的 XY 尺寸，供 Water 系统使用。[UE 5.5 RVT](https://dev.epicgames.com/documentation/en-us/unreal-engine/runtime-virtual-texturing-in-unreal-engine?application_version=5.5)

脚本给两套资产设置相同的 `tile_count=8`，意为长轴 2⁸ = 256 页。UE 5.5 默认每页 256 texels 时，本图的逻辑分辨率约为 **65536 × 16384**，地面采样间距约 **12.2 cm**。设备 Profile 的 VT 偏移会改变实际分辨率。RVT 负责交界的色泽与中尺度法线；摄影机贴近岩脚时，颗粒、毛细裂纹与苔绒来自网格自身的扫描贴图。

## 从 Landscape 写入，再在岩脚读取

1. **核对写入对象。** 选 Landscape 根 Actor 和一块坡脚下的 Streaming Proxy。两者的 Landscape Material 应为 `M_CairnLandscape`，Runtime Virtual Textures 数组应同时含有 `RVT_CairnGround` 与 `RVT_CairnHeight`。项目保留 Landscape Edit Layers，并以常规 Landscape 路径绘制地形。崖面挑檐可用独立 Nanite 扫描网格。
2. **检查地形主材质。** 一个 `Runtime Virtual Texture Output` 接收 `BaseColor`、`Normal`、`Roughness`、`Specular`、`WorldHeight` 和常数 1 的 `Opacity`。颜色、法线与粗糙度取干扫描分支；高度取排除着色偏移的绝对世界位置 Z。节点只接数据引脚，具体写入资产由 Landscape 的数组和各自的 Volume 确定。相机距离、雨量和积水计算放在主渲染通道，缓存页可供移动镜头及不同天气复用。
3. **设置接收材质。** 给岩体建立父级为 `M_CairnRock` 的 Material Instance，将 `Scan_BC`、`Scan_N`、`Scan_ARM`、`Scan_H` 与 `ScanWidthCm` 换成该扫描的四通道及实物宽度。默认 `mossy_rock` 宽 300 cm。让树根的地面接触材质槽使用同类型实例；叶片卡继续使用 `M_CairnFoliage`。接收网格自身的 **Draw in Virtual Textures** 保持为空，避免把岩体颜色或岩顶高度反写回地形缓存。
4. **调整交界。** `M_CairnRock` 中两个 `Runtime Virtual Texture Sample` 各绑定一套对应资产。采样类型、Single Physical Space、Adaptive 设置由脚本与各自资产对齐。开启静态开关 `UseGroundContact`。像素计算 `abs(岩面世界Z − 地表世界Z)`，在 `ContactBandCm` 内用平滑权重混合干底色、世界法线与粗糙度。默认带宽 **22 cm**；在地表颜色有效时，垂向距离 0、11、22 cm 的权重约为 **1、0.5、0**。局部 AO 沿用岩体扫描，岩体金属度为 0。先检查模型有没有浮空，再按实物尺寸逐步收窄带宽。

坡面上的混合由每个像素下方对应的地面高程决定。这个 2.5D 高度场每个 XY 位置只表示一层地表。遇到洞顶、叠层洞壁或悬空岩桥时，可在对应材质槽关闭 `UseGroundContact`，让真实岩脚的材质槽继续参与。保留制作修改时使用实例或独立的派生材质，引导脚本重跑会清空并重建三个项目主材质的表达式。[材质图](../Scripts/EditorPython/cairn_materials.py) · [接触与湿润函数](../Shaders/CairnSurface.ush)

## 同机位验收

| 操作 | 现场可观察的结果 |
|---|---|
| 加载崩塌扇所在的 World Partition 区域。固定观察位置、太阳角度与曝光，分别拍下 `UseGroundContact` 关闭和开启两帧 | 开启时色相与粗糙度沿地面交线逐渐过渡。石顶和远离坡面的断口保留扫描本色，石头背坡侧与迎坡侧的过渡位置随地面高程变化。 |
| 在编辑器视口把测试石垂直抬高至整个底面距地面超过 `ContactBandCm`，再恢复原 Transform | 接触权重应降至零，放回后返回原交线。仍有悬空阴影或可见缝隙时，首先修正几何接地。 |
| 进入 PIE，在同一机位执行 `cairn.Weather Clear 0`、`cairn.Weather Rain 8`，再执行 `cairn.Weather.Status` 核对状态。观察平石顶、根部泥土与近垂直断面 | `MPC_CairnWeather` 的 `Wetness` 驱动孔隙吸水与暗化，`Puddles` 在接近水平及低微地形处形成水膜。地形和岩体都在自己的主通道计算湿润一次，交线两侧应一起响应。水膜压低粗糙度并减弱细法线；竖壁仍保留排水特征。 |
| 距离石脚 0.5–3 m 缓慢横移，再向远处退到 55 m，保存同一时间的图像。重开地图并加载相邻分区复查边界 | 近处无随晶格移动的单像素闪线，远处宏观过渡连续。相邻代理应共享同一组写入资产。 |

## 按画面定位问题

| 表现 | 先查什么 |
|---|---|
| 岩脚完全不变，或沿分区有整块矩形缺口 | 先核对生成地图身份、两个 Volume 的 XY 与 Z 范围、该 Landscape Proxy 写入数组及 `UseGroundContact`。材质用 Ground 页底色亮度判断有效覆盖，空白页会压低混合权重。重开地图后仍缺一块时，检查该 Proxy 的外部 Actor 包是否已保存。 |
| 岩面贴地后整块染色，坡向两侧相差很大 | 分别选择两只 Volume 核对 Transform、材质类型及绑定资产。高度样本须取 `WorldHeight` 输出并以厘米比较；扫描贴图 `Scan_H` 仅代表材质微地形。将 `ContactBandCm` 从默认值逐步减小，检查岩体是否误入写入数组。 |
| 底色连上，侧面出现翻转高光或亮线 | 主材质使用世界空间法线。地形写入、RVT 读出和岩面三平面的法线必须在同一空间混合并归一化。检查 `Scan_N` 为 DirectX 法线、Normalmap 压缩、sRGB 关、Flip Green 关。 |
| 雨后整片地表长时间残留湿斑，转回晴天也不恢复 | 核对 RVT 写入来自干态分支，动态湿润位于读取和混合之后。在 PIE 用 `cairn.Weather.Status` 观察目标天气与实时 wet、puddles 数值。怀疑旧的缓存页时可单次运行 `r.VT.Flush` 诊断；生产天气切换无需主动清空所有页。 |
| 缓慢平移出现晶格边缘的细闪，或突然转身只能看到模糊粗页 | 对细闪先在 `Cairn \| Stochastic hex coordinates` 节点所接的 TextureSample 查看 **Mip Value Mode = Derivative**，`DDX(UVs)` 与 `DDY(UVs)` 分别取投影后的连续缩放 UV 在随机偏移之前的导数。对粗页则观察 `stat virtualtexturing` 与 `stat virtualtexturememory` 的上传和物理池占用。普通贴图流送的 8192 MiB 池与 VT 物理页池分别统计。 |

现场记录应包含两只 Volume 的 Transform、接收实例参数、网格埋深、镜头位置、天气、分辨率及一组开关对照图，方便区分几何接地、页覆盖和着色问题。
