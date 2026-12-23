# TrafficLens

基于 **Ultralytics YOLO11 + ByteTrack** 的车辆检测、双向越线计数与双虚拟线圈测速系统。

> 仓库地址（上传 GitHub 后请替换为你的实际地址）：`https://github.com/<your-username>/TrafficLens`

本项目是计算机视觉课程开源项目实践：在开源项目 [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) 的检测与跟踪能力之上，扩展出一套可直接运行的交通流量分析应用。原项目示例只提供检测框与跟踪编号，TrafficLens 进一步实现了分车道、分方向、分车型的车流量统计，双线圈时间差测速，超限速标记，实时 HUD 标注视频，CSV/JSON 导出，统计看板与 Streamlit 交互工作台。

## 演示

- 标注视频（H.264，1280×720，25 fps，21.52 s）：[`outputs/demo/annotated.mp4`](outputs/demo/annotated.mp4)
- 实验报告（Word）：[`docs/实验报告.docx`](docs/实验报告.docx)
- 统计看板：[`docs/images/dashboard.png`](docs/images/dashboard.png)
- 事件明细：[`outputs/demo/events.csv`](outputs/demo/events.csv) ｜ 汇总：[`outputs/demo/summary.json`](outputs/demo/summary.json)

![标注视频关键帧](docs/images/annotated_frame.jpg)

![系统架构](docs/images/architecture.png)

![车流分析看板](docs/images/dashboard.png)

## 功能特性

- **车辆检测与跟踪**：YOLO11n / YOLO11s 预训练权重，过滤 COCO 的 `car`、`motorcycle`、`bus`、`truck` 四类；ByteTrack 为每辆车分配 `track_id`。
- **多虚拟线圈、双向计数**：YAML 配置任意多条归一化线段，左右车行道独立统计 `toward` / `away` 方向；支持仅用于测速的辅助线圈（虚线）。
- **抗抖动越线判定**：轨迹中心 EMA 平滑（α=0.55）+ 叉积侧符号翻转 + 轨迹段与线圈线段相交判定；同一 `(track_id, line_id)` 只计一次；轨迹丢失超过 6 帧重现时重置侧别，防止“瞬移”误计。
- **分车型统计**：轨迹最近 9 帧类别多数投票，避免单帧误分类；输出全局、分线圈、分方向的车型计数。
- **双虚拟线圈测速与超速标记**：车辆依次穿过两条间距可标定的线圈，按 `v = 3.6 × D / Δt` 估算车速；超过限速以红框/红色标签高亮，并带 `overspeed` 字段。
- **实时可视化**：发光轨迹、四角强调检测框、越线闪光圆环与“+1 车型”提示、左上角 HUD、右上角事件滚动条；自动隐藏失跟踪目标，避免残影框。
- **多种输出**：H.264 标注视频、逐事件 CSV、汇总 JSON、2×2 深色统计看板（matplotlib）。
- **交互工作台**：Streamlit 页面上传视频、选择模型、调整计数线位置/标定距离/限速/置信度/imgsz，在线分析并下载结果。
- **工程化**：`analyze` / `live` 命令行、独立于深度学习框架的计数状态机、7 项 pytest 单元测试、GPU/CPU 基准脚本。

## 实验结果摘要

默认配置：YOLO11n + ByteTrack，`imgsz=960`，`conf=0.25`，RTX 4060 Laptop GPU，538 帧 720p 高速视频（25 fps，21.52 s）。

| 指标 | 结果 |
| --- | --- |
| 端到端耗时 / 流水线 FPS / 推理 FPS | 13.41 s / 40.1 / 84.7 |
| 总车流 | 10 辆次（toward 7，away 3） |
| 车型 | car 8，truck 2，motorcycle 0，bus 0 |
| 分车道 | left_gate 7（toward 7 / away 0）；right_gate 3（toward 0 / away 3） |
| 测速样本 | n=6，mean 61.1 km/h，median 41.3，p95 112.1 |
| 超速（限速 100 km/h） | 1 辆（轿车 #67，估算 116.5 km/h） |
| 一致性复核 | YOLO11n conf=0.15、YOLO11s conf=0.25 均得到相同 10 辆次（7/3，car 8 / truck 2） |
| 单元测试 | `pytest -q`：7 passed |

人工按每秒 1 帧抽取 22 个关键画面核对，左侧 7 辆次（含 2 辆卡车）、右侧 3 辆次，与系统输出在总量、方向、车道和车型上一致。性能基准（前 150 帧，imgsz 960）：

| 配置 | 参数量 / M | 流水线 FPS | 跟踪推理 FPS | 纯前向 FPS |
| --- | --- | --- | --- | --- |
| YOLO11n · GPU | 2.62 | 49.7 | 92.3 | 119.8 |
| YOLO11s · GPU | 9.46 | 46.7 | 83.7 | 105.5 |
| YOLO11n · CPU | 2.62 | 16.0 | 19.9 | 18.5 |

> 测速说明：`configs/highway_demo.yaml` 中两条线圈间距 `distance_m: 22.0` 是示例标定假设，并未实地测量，因此车速绝对值仅用于验证双线圈测速流程，不应作为真实交通测速数据。详见 [`docs/实验报告.docx`](docs/实验报告.docx) 第 6.3 节。

## 环境配置

实验环境：Windows 11，Python 3.13.3，NVIDIA GeForce RTX 4060 Laptop GPU；Linux 同样可用（命令中的 venv 路径相应调整）。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 1) 先安装 CUDA 版 PyTorch（以 CUDA 12.8 为例；如无 NVIDIA GPU 可跳过，或改装 CPU 版）
python -m pip install torch==2.11.0+cu128 torchvision==0.26.0+cu128 ^
  --index-url https://download.pytorch.org/whl/cu128

# 2) 安装其余依赖
python -m pip install -r requirements.txt
```

验证 GPU 可用：

```powershell
python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```

> `requirements.txt` 不固定 torch，避免 Windows 上 pip 默认拉取 CPU 版导致 CUDA 不可用。

## 快速开始

### 1. 准备素材与权重

仓库已包含 `assets/vehicles_720p.mp4` 与 `weights/yolo11n.pt`、`weights/yolo11s.pt`。如需重新下载或换机器复现：

```powershell
python scripts/download_assets.py
```

脚本会下载 Roboflow Supervision 的 4K 示例视频 `vehicles.mp4` 并由 FFmpeg 转码为 1280×720 H.264 的 `vehicles_720p.mp4`，同时下载 YOLO11n/s 权重（官方地址失败时自动尝试镜像）。原视频较大且已加入 `.gitignore`。

### 2. 命令行分析视频

```powershell
python -m trafficlens analyze --source assets/vehicles_720p.mp4 ^
  --config configs/highway_demo.yaml --output outputs/demo
```

运行后 `outputs/demo/` 包含：

| 文件 | 说明 |
| --- | --- |
| `annotated.mp4` | H.264 标注视频（检测框、轨迹、线圈、闪光、HUD、事件滚动条） |
| `events.csv` | 逐事件明细：frame、time_s、track_id、class、line_id、direction、confidence、speed_kmh、overspeed 等 |
| `summary.json` | 元信息、全局/分线/分方向/分车型统计、车速统计与事件列表 |
| `charts/dashboard.png` | 2×2 统计看板 |

常用覆盖参数：

```powershell
# 换模型 / 调阈值 / 指定设备 / 只处理前 N 帧 / 不写视频
python -m trafficlens analyze --source assets/vehicles_720p.mp4 ^
  --model yolo11s.pt --conf 0.25 --device 0 --max-frames 150 --no-video ^
  --output outputs/_check_s

# 摄像头实时模式（按 Q 退出）
python -m trafficlens live --source 0 --config configs/highway_demo.yaml
```

### 3. 启动 Streamlit 工作台

```powershell
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。页面支持选择内置演示视频或上传本地视频，调节模型、置信度、推理尺寸、左右计数线纵向位置、标定距离与限速，设置分析范围与是否导出视频；点击“开始分析”后展示指标卡、标注视频、统计看板、事件表与下载按钮。

### 4. 单元测试与基准

```powershell
python -m pytest -q
python scripts/benchmark.py --frames 150 --models yolo11n.pt yolo11s.pt --cpu
```

基准脚本输出 `outputs/benchmark/benchmark.csv`、`benchmark.json` 与 `benchmark.png`。

## 配置自己的视频

编辑或复制 `configs/highway_demo.yaml`，关键字段如下：

| 字段 | 含义 |
| --- | --- |
| `model` / `tracker` / `device` | 权重文件（如 `yolo11n.pt`）、跟踪器（`bytetrack.yaml`）、设备（`auto`/`cpu`/`0`） |
| `imgsz` / `conf` / `iou` | 推理尺寸、置信度阈值、NMS IoU 阈值 |
| `classes` | 统计的 COCO 类别名，默认 `[car, motorcycle, bus, truck]` |
| `resize_width` | 处理前缩放宽度，1280 对应 720p |
| `line_smooth` | 轨迹中心 EMA 平滑系数 α，默认 0.55 |
| `max_speed_gap_s` | 双线圈测速允许的最大时间差（秒），默认 8.0 |
| `lines[]` | 线圈列表：`id`、`name`、`short_name`、`start`/`end`（归一化坐标 `[x, y]`，0～1）、`color`、`count`、`dashed`、`a2b_label`/`b2a_label` |
| `speed_zones[]` | 测速区间：`first_line`、`second_line`、`distance_m`（实际距离/米）、`limit_kmh` |

布设建议：用画图工具在视频首帧上叠加 0.1 间隔网格读取归一化坐标；让线圈尽量与车辆运动方向垂直；计数线圈放在画面中部、车辆完整可见且不与边缘相交的位置。`count: false` 的虚线可作为测速第一线圈。

## 项目结构

```text
TrafficLens/
├── app.py                     # Streamlit 交互工作台
├── configs/highway_demo.yaml  # 演示视频的线圈与测速配置
├── trafficlens/
│   ├── config.py              # LineSpec/SpeedZoneSpec/Config 与 YAML 加载校验
│   ├── counter.py             # EMA 平滑、越线判定、方向/车型统计、双线圈测速状态机
│   ├── drawing.py             # OpenCV 渲染：轨迹、线圈、闪光、检测框、HUD、事件滚动条
│   ├── analytics.py           # matplotlib 深色看板
│   ├── pipeline.py            # YOLO11 + ByteTrack + 计数 + 渲染 + CSV/JSON/视频导出
│   ├── cli.py / __main__.py   # analyze / live 命令行
├── scripts/
│   ├── download_assets.py     # 下载视频与权重，生成 720p 素材
│   ├── benchmark.py           # 模型/设备吞吐量基准
│   ├── make_diagrams.py       # 生成系统架构图
│   └── build_report.py        # 生成 docs/实验报告.docx
├── tests/test_counter.py      # 7 项几何与状态机单元测试
├── weights/                   # yolo11n.pt、yolo11s.pt
├── assets/vehicles_720p.mp4   # 720p 演示视频
├── outputs/demo/              # 默认配置的完整演示结果
├── outputs/benchmark/         # 基准结果与图表
├── docs/实验报告.docx          # 实验报告
├── docs/images/               # 架构图、截图、看板、基准图
├── requirements.txt
├── LICENSE                    # MIT
└── README.md
```

核心算法与实验细节见 [`docs/实验报告.docx`](docs/实验报告.docx)：第 4 章给出轨迹 EMA、叉积侧符号与线段相交判定、双线圈测速公式；第 5、6 章给出环境、线圈坐标、事件明细、人工核对、性能基准与一致性复核。

## 常见问题

- **`torch.cuda.is_available()` 为 False**：说明安装的是 CPU 版 torch。先 `pip uninstall torch torchvision`，再按上文 CUDA 索引重新安装。
- **GitHub 下载权重/视频失败**：`scripts/download_assets.py` 已内置镜像回退；也可手动从 Ultralytics Releases 下载 `yolo11n.pt`、`yolo11s.pt` 放入 `weights/`。
- **标注视频在浏览器无法播放**：请确认播放的是 `annotated.mp4`（由 FFmpeg 转码的 H.264）；若转码失败，流水线会保留 `_annotated_raw.mp4`（OpenCV mp4v），可用任意播放器播放或手动转码。
- **中文图表标签显示为方块**：`analytics.py` 会从系统字体中查找微软雅黑/黑体/Noto Sans CJK，Linux 上请安装 `fonts-noto-cjk`。
- **首次打开 Word 报告目录为空**：目录是 Word 动态域，打开时如提示更新请选择“是”，或全选后按 F9 更新域。
- **端口 8501 被占用**：`streamlit run app.py --server.port 8502`。

## 致谢

- [Ultralytics YOLO](https://github.com/ultralytics/ultralytics)：YOLO11 检测与 ByteTrack 跟踪接口（AGPL-3.0）。
- [Roboflow Supervision](https://github.com/roboflow/supervision)：越线计数教程与演示视频素材 `vehicles.mp4`。
- [OpenCV](https://opencv.org/)、[Streamlit](https://streamlit.io/)、[PyTorch](https://pytorch.org/)。

演示视频版权归原始发布者所有，仅用于课程学习与实验演示。

## 许可证

本项目采用 MIT License，详见 [`LICENSE`](LICENSE)。引用或分发 Ultralytics 权重与代码时请遵守其 AGPL-3.0 许可。