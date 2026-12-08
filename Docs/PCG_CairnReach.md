# Cairn Reach · UE 5.5 PCG 生态布景制作

标杆是 X=3500–4500 m、Y=−500…+500 m 的湿润玄武岩峡谷。先在这里把一株树的根颈、一片苔和一颗河砾放对，再把同一套地形查询扩到整条谷。编辑器引导脚本创建项目世界和五个 Data Layer；识别到完整导入的 Landscape 后关联材质、RVT 和 WaterZone。以下 PCG Graph、生态计算 Blueprint、实例、河道控制线、排除区及扫描 Mesh 由关卡作者在 UE 5.5 编辑器制作。本文中的资产名、标签和数值是这张地图的制作约定。[标杆镜位](ArtBible.md) · [引导入口](../Scripts/EditorPython/bootstrap_cairn.py)

## 创建图与场景输入

1. 打开 `/Game/Cairn/Maps/L_CairnReach`。加载标杆及其邻区，在 Outliner 确认地面是本项目的 32×8 组件 Landscape。PCG 插件已在工程描述符启用。用 Content Browser 创建 PCG Graph，建议路径 `/Game/Cairn/PCG/Graphs/PCG_ValleyEcology`。场景中添加 PCG Volume，给 PCG Component 指定此图，设置固定 Seed，例如 5501。从一块 100×100 m 的峡底样方开始。
2. 在关卡放置含 Spline Component 的普通 Actor。按水流从上游往下游逐条画主槽和支汊，各自加 **Actor Tag** `Cairn.River`。样条 Z 对准该站常水位。为每段记半宽和洪水带宽；首轮可在河线 Blueprint 上用与控制点对应的 float 数组保存，沿样条弧长插值。把英雄崖轮廓、步道和必须保留的视廊用另一组样条标记 `Cairn.Hero`，记录保留半宽。WaterZone 的边界用于水渲染，河岸生态使用这些实画河线与实测宽度。
3. 手放简单的 Volume，Actor Tag 设为 `Cairn.Exclude`，包住起点、步道净空、禁止生成的英雄落脚点和取景视廊。把人工英雄树的位置、冠幅与根颈单独登记；它们也参与下述树冠排斥。给参与崖面投射的扫描岩壁配置可查询碰撞并加 `Cairn.Cliff`。图内筛选使用 Actor Tags；World Outliner 的显示名可自由修改。
4. 五个生态区共用图结构。按下面各层配置各自的 PCG Volume／Component 和种群参数。在 Data Layers 窗口将作者 Actor 加入对应实例；用双层交叠的两块测试区核对生成实例的流送归属。单独装载/卸载一个层，再检查共享河道与邻区仍可查询。跨层共享的地形、源样条与英雄掩膜要在生成时一并加载。

| 区段 X（m） | 作者 Actor 归属的 Data Layer 资产 |
| --- | --- |
| 0–1600 | `/Game/Cairn/DataLayers/DL_CirqueForest` |
| 1600–3200 | `/Game/Cairn/DataLayers/DL_BraidedValley` |
| 3200–4800 | `/Game/Cairn/DataLayers/DL_BasaltGorge` |
| 4800–6400 | `/Game/Cairn/DataLayers/DL_HeathMeadow` |
| 6400–8000 | `/Game/Cairn/DataLayers/DL_CoastalCliffs` |

## 从节点到实例

下表使用 UE 5.5 英文节点名。带有 `BP_` 的名字指作者新建的 **PCGBlueprintElement** 子类，在 **Execute Blueprint** 的 Blueprint Class 中选取，覆盖 **Execute With Context** 或 **Execute**。把输入点复制为新的 Point Data 后写入逐点 metadata，保留 Transform、Seed 和其他已有属性；在节点检查器抽查三点。点属性 `$Density` 和命名 metadata `HabitatWeight` 用途不同。[5.5 PCG 节点参考][nodes]

| 顺序 | 节点与连接 | 编辑器操作与检查 |
| --- | --- | --- |
| 1 · 取得源数据 | **Get Landscape Data** → **Surface Sampler**；三个独立的 **Get Spline Data**／**Get Volume Data** | 两个 Get Spline Data 分别按河线和英雄线 Actor Tag 查询；Get Volume Data 筛人工排除体。长样条在区界外也会影响当前点，查询范围须覆盖下述缓冲区。用 **Spline Sampler** 的 On Spline 模式预览河线，弯道处把点距缩到约 1 m，直线段可放宽至 3 m。距离与水位最终取连续样条。 |
| 2 · 建候选 | **Surface Sampler** 的 Surface 接 Landscape，Bounding Shape 接所需样方；正式跨区使用固定世界格候选，再接 **Projection** | 按树、灌草、石群分别采样。用 Point Extents、Looseness 和 Points Per Square Meter 控制候选数量。调试先用树 0.04 点/m²、石群 0.12 点/m²、草丛 0.5 点/m²；这些是采样上限，审批密度看最终实例。密集的小草叶、砾粒优先做成有空隙的真实比例扫描簇。正式生成时固定格算法见下节。Projection 的 Source 接候选点，Projection Target 接 Get Landscape Data，得到地面坐标。 |
| 3 · 清除硬禁区 | **Difference** → **Density Filter** | Source 接候选，Differences 接排除体，Density Function 选 Binary；随后 Density Filter 只留密度大于零的点。树与英雄保留线之间还需扣除冠半径。峡壁背面和贴地浅水的禁区应沿竖向包实，防止上方平台被误删。 |
| 4 · 写生态字段 | **Execute Blueprint** 选择作者的 `BP_EvaluateSite` | 对每个候选在同一地形、河线和太阳基准下计算下表字段。正常流程仅在候选集上查询；高密草用较粗世界格缓存地形与光照，然后插值。用 **Attribute Filter Range** 按 `SlopeDeg`、`HeightM`、`BankDistM` 做硬筛。连续概率和多个条件可在 BP 或属性数学节点计算。 |
| 5 · 选区及留点 | **Execute Blueprint** 或属性运算 → **Attribute Filter** | 先处理沿程过渡，再求 `HabitatWeight`。给每个候选确定 `KeepRoll`∈[0,1)，按 `KeepRoll < HabitatWeight` 留点。使用 Attribute Filter 比较两个属性时，明确左、右选择器及 Less；也可由 BP 输出 bool `Keep` 后只留 true。直接把权重连到密度区间筛选，只会得到阈值切割。 |
| 6 · 树冠先行 | **Bounds Modifier** → **Self Pruning**（单个样方预览）；正式区界采用下述邻域选择 | 树候选先选物种、尺寸并写 `CrownRadiusM`。用树冠占地设置点包围盒，在单样方用 Self Pruning 去交叠。将**已接受树点**传给下层，连同手放英雄树共建冠层圆盘。林下允许针叶堆、落枝和耐阴苔；灌木密度向冠缘回升。 |
| 7 · 摆放与实例 | **Transform Points** → **Static Mesh Spawner** | 按扫描实物尺度设置变化范围。树干直立，仅随风口及重力略倾；层理碎石随地表法向和崩落方向，河砾长轴沿流向形成小群。Transform Points 的微调保留既有位置和朝向。Spawner 可按 Weighted 表选同种扫描变体；若项目已按变体记录了真实尺寸/冠幅，以 By Attribute 读取同一个软资产路径，防止抽中另一冠形。大块崖体、英雄树和倒木由作者定位。 |

## 六项输入的计算口径

所有长度先从 UE 厘米换成米。X 沿谷向海、+Y 向南，海平面按当前 Landscape 的元数据；原始底稿海平面为 Z=0 m。下表属性名均在图中创建。正式计算只依赖固定的编辑期地形和参考太阳，天气实时插值不会改变实例。[高度合同](../ContentSource/dem/cairn_reach.json)

| 字段 | 算法和单位 | 对布景的作用 |
| --- | --- | --- |
| `SlopeDeg`、`NormalWS` | 从投射的地表法线 N 求 `acos(clamp(N.z,-1,1)) × 180/π`。对高程地形也可由东西、南北两对高度样点作中心差分重建法线。 | 成树可行坡起测 0–30°。30° 以上先看根颈可支撑的局部土台。45° 以上转入岩壁布景。 |
| `HeightM`、`AboveWaterM` | `HeightM = WorldZcm / 100`；从最近有效河段取该站水位 Z，作差。海段改用潮位基准。 | 同一海拔可能是干台地或洪泛地，要联合相对水位判砾洲、根区和积水。 |
| `ConcavityPerM` | 固定半径 r=4 m，以碰撞查询或连续高程缓存取得中心及东、西、南、北 5 个高度。计算 `(hE+hW+hS+hN−4h0)/r²`，单位 1/m。正值是局部凹形，用 r=8 m 做尺度对照。缺少任一高度时标记无效并重载邻区。 | 先在标杆用 Debug 看正负和分位数。林缘凹处收针叶，背风凹处收细泥；凸脊及洗刷壁面降低持水权重。 |
| `BankDistM`、`FlowDir` | 每支河线找最近的**水平**位置；曲线坡大时先分段投影 XY，再局部细化。取中心线水平距减插值半宽，最小值决定河段。负数在活跃河槽内，正数在岸外。弧长插值得到水位、下游切向和洪水带宽。 | 支汊交汇处留粗砾风化差异。树根避开洪带，停水旧汊才长草。另算到英雄线的净距减保留宽度并扣实例占地。 |
| `SunExposure` | 编辑期选定三支朝向太阳的单位向量，记录日期/高度与权重。计算 `Σ w·max(0,N·L)·V`，权重和为 1；V 是向太阳射线的遮挡可见度。初版可用静态地形/崖体烘的遮阴图。射线从表面外偏 5 cm，排除自身和 PCG 生成物。 | 晴日从南侧照射，北向湿壁获得较低权重。阴影再与渗水、凹度、洪水冲刷联合决定苔毯。 |
| `CrownGapM` | 所有已接受树和人工树组成查询表。计算 `min(树心XY距 − 已缩放冠半径)`。负数在冠下，正数在林窗；再以树干半径加 0.3 m 对灌草作硬退让。 | 林冠中心少高草，冠缘留小灌，凹处加落枝。采样首先读取树冠分布，再独立生成林下；树的留点与林下输入保持单向。 |

**苔毯的渗水与冲刷条件。** 可把渗水图或作者的滴水样条权重 `Seep`、稳定粗糙基岩权重 `StableRock` 与 `(1−SunExposure)` 相乘，再乘以凹度适宜度与洪水刷洗后的保留系数。通过英雄线标记近期崩塌的断面并压低 StableRock。阈值先在明暗两岸各调一次。对于接近垂直及悬挑的英雄扫描崖，Landscape 的俯视投射只能读到顶面；从作者布置的壁前采样带沿指向岩壁的方向使用 **World Ray Hit Query** 配 **Projection**，检查碰撞体、命中法线和 Actor。悬挑面采用作者画的裂隙、渗线及扫描表面局部凹口来评价保湿能力。[5.5 PCG 节点参考][nodes]

## 五段的起始配方

下列密度按通过**全部硬条件**的可用面积统计。树按每公顷，草丛、石群按每 100 m²；尺寸是实物米数。每类先用项目批准的同族扫描校尺，普通个体可在实测尺寸附近取 0.85–1.15 倍。各族分支应保留大片裸露母岩、水道和林窗。[美术设定与实景参照](ArtBible.md) · [扫描来源](AssetManifest.md)

| 地貌 | 生境条件与候选种群 | 起始数量、尺度与排除 |
| --- | --- | --- |
| 冰斗针叶林 | 避风冰碛台地，坡 <30°、高于常水位 >1.5 m、活动岸外 >8 m。北欧避风林参考欧洲赤松、挪威云杉；小花楸限林窗。 | 树 90–180 株/ha，高 6–17 m、冠半径 1.5–4 m。近地以针叶/枯枝簇 5–14 组/100 m²；积水凹地与明亮风倒窗分别切开林分。 |
| 辫状溪谷 | 主槽与低洲由冲刷决定。孤立旧洲高出常水位 0.6–2.0 m、BankDistM >1 m，才留匍匐柳和稀落莎草。 | 活动槽内树密度 0；卵石簇 7–20 组/100 m²，单簇直径 0.3–1.4 m；旧洲莎草 2–8 簇/100 m²、高 0.10–0.45 m。保留连通的裸砾汊口。 |
| 玄武岩苔藓峡谷 | 北向渗水节理、能滞水的岩台用灰绿藓垫；表层松动、迎浪、新鲜断口与南向干面退苔。扇顶放角砾，入河后逐级改圆。 | 苔片 4–14 组/100 m² 合格湿岩，斑宽 0.25–1.8 m，边缘裸岩穿插；崩积块 1–5 组/100 m²、单块 0.15–1.3 m。主要柱壁保留视廊。 |
| 荒原草甸 | 风口的凸脊种矮羊茅、石南类，背风洼地提高薹草/湿生草的权重。季度积水区只保留耐湿草；利用作者绘的西风暴露指数控制草姿。 | 草簇 8–22 组/100 m²、高 0.08–0.55 m；石南矮丛 1–4 组/100 m²、高 0.15–0.45 m。孤石 1–4 块/ha，仅沿遗留冰碛脊。 |
| 海岸悬崖 | 以实绘浪溅线划开潮间带、盐雾坡和崖顶。迎浪壁保留湿岩，背风平台留海石竹/盐生草类，漂木按高水线和岸向成带。 | 岩棚树密度 0；耐盐植簇 1–7 组/100 m²、高 0.06–0.30 m；滩肩圆砾簇 3–10 组/100 m²、直径 0.3–1.6 m。危岩缘及海天缺口使用英雄排除线。 |

在 1600、3200、4800、6400 m 的两侧开约 100–180 m 过渡带。相邻配方用平滑距离权重，再由基质、岸别及海拔修正。为使每个同族候选生成一次，用同一世界格随机数依两个归一化权重选一个区，交叠的作者 Volume 只在选中自身区时发出该点。先用粗砾舌进入冰斗林，再让针叶逐渐退去；岩槛收窄河槽后，峡壁苔才沿渗线延伸。

## 分区边界、稳定种子与重生成

1. 标杆用编辑器生成。PCG Component 开 **Is Partitioned**；在 **PCGWorldActor** 查看 Partition Grid Size。示例用 12800 cm（128 m）计算所有权，制作时将实际值记入关卡记录。这是 PCG 网格，和 World Partition 加载单元分别设置。改变网格之前在该作者组件执行 **Cleanup**，随后 **Generate** 并保存受影响的外部 Actors。[5.5 PCG 生成模式][modes]
2. 将正式候选生成写入作者的 **Execute Blueprint** 元素。以固定地形局部原点 (0,−1000 m) 计算世界格整数索引，对每个 `(世界Seed, 种群ID, ix, iy)` 作固定 32 位整数哈希，分别派生 XY 抖动、留点随机数与变体索引。先在每格内部抖动，再投射到统一地形。种群 ID 跨区保持固定；固定计算顺序，并为不同随机用途分配不同盐值。这样在两边缓冲区内，同一格会得到相同的候选。**Surface Sampler** 可继续作单区调参对照。
3. 生成核心单元前先读缓冲区。示例最大冠半径 4 m、曲率采样 8 m、最大岸外影响 30 m 时，给候选和冠层至少 48 m 环带。太阳遮挡若使用 250 m 射线，则额外加载完整 250 m 视线走廊，或使用全区烘好的遮阴图。河/英雄样条可按整段预载；若只按邻域收集，扩大到最大半河宽加岸外影响、英雄半宽加实例半径。缺源数据的单元记为待生成，待邻区加载后重跑。
4. 在缓冲区内给每个候选稳定优先级，以决定哪些树可以保留。若两个候选的占地圆相交，在**原始候选**中只允许高于所有相交邻居的点留下；优先级相等时用格索引破同。该局部规则可在 PCG Blueprint 中按空间格桶找邻居。用已接受树的完整圆盘再筛地被。最末按点中心的 `floor((XY−原点)/单元边长)` 发回唯一核心单元，四边用半开区间。可用 **Cull Points Outside Actor Bounds** 早剔远点，但最后的区界归属仍按整数索引。
5. 改河线、排除体、英雄树或 Landscape Edit Layer 后，将旧/新包围盒取并，按最大影响半径外扩。对受影响的作者组件及邻区 **Cleanup → Generate**；先生成树，接着生成地被和碎石。两次相同种子生成的比较键为 `种群ID/ix/iy/变体/量化世界XYZ`。先更新 A 后 B、再先 B 后 A，比较排序后的键、重叠冠幅和两侧断带。编辑器检查可用 Debug、Data Inspector 与点属性预览；按图生成数据反查实例，清理时保留手放英雄物。

## 标杆验收

| 复查位置 | 现场操作与通过条件 |
| --- | --- |
| 3600 m 台地，28 mm | 在眼高 1.65 m 的标记位朝谷口回放。开关树冠预览，看到林窗与冠缘的密度变化；根颈触地。每个成树样点能解释坡、岸距及冠幅。 |
| 3760 m 崩塌扇、3930 m 窄槽 | 从扇顶追到河床，锐角大块沿崩落方向下移，圆砾在水带内成组。查看英雄线与排除体的 Debug，步道净宽和对岸层线视口连续。 |
| 4089.57 m 临水、4410 m 回望，50 mm | 以同一曝光比较北向潮湿节理与受光裸壁，记录样点的 SunExposure、Seep、凹度和相对水位。雨后材质变湿，植株数量和位置保持稳定。 |
| 4250 m 砾岸，28 mm | 沿岸慢行 5 m，前景散石有实物尺度，接地且不悬浮。移走一段试验河线再恢复，受影响样方重新生成后恢复相同的键。 |
| 任一跨格窗，至少 2×2 个 PCG 单元 | 先全载生成，再分区逆序生成。相同输入下所有权键无重复，候选跨边搬到相邻格后仅留一个实例；冠幅、苔片及空地都能跨线延续。隐藏一层再显示，同一层的实例恢复。 |

[nodes]: https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.5
[modes]: https://dev.epicgames.com/documentation/en-us/unreal-engine/using-pcg-generation-modes-in-unreal-engine?application_version=5.5
