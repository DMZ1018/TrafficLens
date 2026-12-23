"""TrafficLens · Streamlit 工作台（车辆检测 / 跟踪 / 越线计数 / 车速估算）."""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from trafficlens.config import load_config
from trafficlens.pipeline import run_analysis

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_VIDEO = BASE_DIR / "assets" / "vehicles_720p.mp4"
if not SAMPLE_VIDEO.exists():
    SAMPLE_VIDEO = BASE_DIR / "assets" / "vehicles.mp4"
CONFIG_PATH = BASE_DIR / "configs" / "highway_demo.yaml"

st.set_page_config(
    page_title="TrafficLens · 车流检测与越线计数",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
.block-container { padding-top: 1.8rem; padding-bottom: 2.2rem; max-width: 1320px; }
.hero {
    background: linear-gradient(135deg, rgba(17,26,46,0.98) 0%, rgba(12,24,38,0.98) 60%, rgba(20,28,58,0.98) 100%);
    border: 1px solid #1E293B; border-radius: 18px; padding: 26px 30px 24px 30px; margin-bottom: 18px;
    box-shadow: 0 18px 40px rgba(0,0,0,0.28);
}
.hero-kicker { color: #22D3EE; font-size: 12px; letter-spacing: 2.2px; font-weight: 700; margin-bottom: 8px; }
.hero-title { font-size: 36px; font-weight: 800; line-height: 1.15; color: #F8FAFC; margin-bottom: 10px; }
.hero-title .grad { background: linear-gradient(90deg,#22D3EE 10%,#A78BFA 90%); -webkit-background-clip: text; background-clip: text; color: transparent; }
.hero-title .cn { font-size: 22px; font-weight: 600; color: #CBD5E1; margin-left: 8px; }
.hero-sub { color: #94A3B8; font-size: 14.5px; line-height: 1.7; max-width: 900px; }
div[data-testid="stMetric"] {
    background: #111A2E; border: 1px solid #1E293B; border-radius: 14px; padding: 14px 16px 12px 16px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.03);
}
div[data-testid="stMetricLabel"] p { color: #94A3B8 !important; font-size: 13px !important; }
div[data-testid="stMetricValue"] { color: #F8FAFC !important; }
.section-tip { color: #94A3B8; font-size: 13px; margin-top: -4px; }
</style>
""",
    unsafe_allow_html=True,
)

st.markdown(
    """
<div class="hero">
  <div class="hero-kicker">ULTRALYTICS YOLO · BYTETRACK · COMPUTER VISION</div>
  <div class="hero-title"><span class="grad">TrafficLens</span><span class="cn">车流检测与越线计数工作台</span></div>
  <div class="hero-sub">基于 Ultralytics YOLO 与 ByteTrack 的车辆分析应用：自动完成多车型检测、轨迹跟踪、双向越线计数、双虚拟线圈车速估算，并输出标注视频、事件明细与分析看板。</div>
</div>
""",
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("⚙️ 分析设置")

    source_mode = st.radio("视频来源", ["内置高速演示视频", "上传本地视频"], index=0)

    uploaded = None
    if source_mode == "上传本地视频":
        uploaded = st.file_uploader("上传道路视频", type=["mp4", "mov", "avi", "mkv", "webm"])
        source_path = None
    else:
        source_path = SAMPLE_VIDEO if SAMPLE_VIDEO.exists() else None
        if source_path is None:
            st.warning("未找到 assets/vehicles_720p.mp4，请先运行 scripts/download_assets.py。")

    st.divider()
    model_name = st.selectbox("检测模型", ["yolo11n.pt", "yolo11s.pt"], index=0, help="YOLO11n 速度更快；YOLO11s 精度更高。缺失权重会自动下载。")
    conf = st.slider("置信度阈值 conf", 0.10, 0.60, 0.25, 0.05)
    imgsz = st.select_slider("推理尺寸 imgsz", options=[640, 800, 960], value=960)

    with st.expander("🧭 虚拟线圈与测速设置", expanded=True):
        left_gate_y = st.slider("左侧计数线位置（画面高度比例）", 0.50, 0.72, 0.60, 0.01)
        right_gate_y = st.slider("右侧计数线位置（画面高度比例）", 0.48, 0.70, 0.58, 0.01)
        gate_distance = st.slider("双线圈标定距离（米）", 10.0, 50.0, 22.0, 1.0)
        speed_limit = st.slider("限速阈值（km/h）", 60, 130, 100, 5)

    frame_option = st.selectbox("分析范围", ["全部帧", "前 150 帧（快速预览）", "前 300 帧"], index=0)
    max_frames = {"全部帧": None, "前 150 帧（快速预览）": 150, "前 300 帧": 300}[frame_option]

    save_video = st.checkbox("生成标注视频", value=True)
    run_clicked = st.button("🚀 开始分析", type="primary", use_container_width=True)

# ------------------------------------------------------------------ run analysis
if run_clicked:
    if source_mode == "上传本地视频":
        if uploaded is None:
            st.error("请先上传一段视频，或切换为「内置高速演示视频」。")
            st.stop()
        tmp_dir = Path(tempfile.mkdtemp(prefix="trafficlens_web_"))
        suffix = Path(uploaded.name).suffix.lower() or ".mp4"
        source_path = tmp_dir / f"input{suffix}"
        source_path.write_bytes(uploaded.getbuffer())
    elif source_path is None:
        st.error("找不到演示视频，请先下载素材。")
        st.stop()

    cfg = load_config(CONFIG_PATH if CONFIG_PATH.exists() else None)
    cfg.model = model_name
    cfg.conf = float(conf)
    cfg.imgsz = int(imgsz)

    # Apply the user-tuned virtual loop geometry.
    cfg.line("left_gate").start = (0.08, float(left_gate_y))
    cfg.line("left_gate").end = (0.42, float(left_gate_y))
    cfg.line("left_far").start = (0.29, max(0.34, float(left_gate_y) - 0.14))
    cfg.line("left_far").end = (0.425, max(0.34, float(left_gate_y) - 0.14))
    cfg.line("right_gate").start = (0.55, float(right_gate_y))
    cfg.line("right_gate").end = (0.98, float(right_gate_y))
    cfg.line("right_near").start = (0.545, min(0.86, float(right_gate_y) + 0.12))
    cfg.line("right_near").end = (0.99, min(0.86, float(right_gate_y) + 0.12))
    for zone in cfg.speed_zones:
        zone.distance_m = float(gate_distance)
        zone.limit_kmh = float(speed_limit)
    cfg.validate()

    out_dir = Path(tempfile.mkdtemp(prefix="trafficlens_out_"))
    progress = st.progress(0.0, text="正在加载 YOLO 模型并初始化跟踪器…")
    status = st.empty()
    state = {"last": -1, "t0": time.perf_counter()}

    def _cb(done: int, total: int) -> None:
        total = total or 0
        if total > 0:
            step = max(1, total // 60)
            if done - state["last"] >= step or done == total:
                state["last"] = done
                progress.progress(min(1.0, done / total), text=f"正在逐帧检测、跟踪与计数…  {done}/{total} 帧")
        else:
            progress.progress(min(0.95, done / 600.0), text=f"正在逐帧检测、跟踪与计数…  已处理 {done} 帧")

    try:
        with st.spinner("正在分析视频，请稍候…"):
            result = run_analysis(
                str(source_path),
                cfg,
                output_dir=out_dir,
                save_video=bool(save_video),
                max_frames=max_frames,
                progress_cb=_cb,
            )
    except Exception as exc:  # surface a readable error inside the UI
        progress.empty()
        status.empty()
        st.exception(exc)
        st.stop()

    progress.progress(1.0, text="分析完成 ✅")
    elapsed = time.perf_counter() - state["t0"]
    status.caption(f"总耗时 {elapsed:.1f} 秒 · 输出目录 `{out_dir}`")
    st.session_state["trafficlens_result"] = result
    st.session_state["trafficlens_elapsed"] = elapsed

# ------------------------------------------------------------------ results
result = st.session_state.get("trafficlens_result")
if not result:
    st.info("👈 在左侧确认视频与参数后，点击 **开始分析**。默认使用内置高速演示视频（1280×720, 25 fps, 约 21.5 秒）。")
    st.markdown(
        """
**功能一览**

- **双向越线计数**：左右两条车道独立设置虚拟线圈，按行驶方向分别统计。
- **多车型统计**：区分 car / truck / bus / motorcycle，实时累计与分线统计。
- **双虚拟线圈测速**：车辆依次经过两条已知间距的线圈，按时间差估算车速并标记超速。
- **结果导出**：H.264 标注视频、逐事件 CSV、汇总 JSON 与 2×2 分析看板。
"""
    )
    st.stop()

summary = result["summary"]
meta = summary["meta"]
events = result["events"]
paths = result.get("paths", {})
speed_stats = summary.get("speed_stats", {})

st.markdown("### 📈 分析结果")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("总车流量", f"{summary['total']} 辆", help="跨越任意计数线的车辆总数")
c2.metric("驶向镜头 toward", f"{summary['by_direction'].get('toward', 0)} 辆")
c3.metric("驶离镜头 away", f"{summary['by_direction'].get('away', 0)} 辆")
if speed_stats.get("count"):
    delta = f"超速 {speed_stats.get('overspeed_count', 0)} 辆" if speed_stats.get("overspeed_count") else "无超速"
    c4.metric("平均估算车速", f"{speed_stats['mean_kmh']} km/h", delta=delta, delta_color="inverse")
else:
    c4.metric("平均估算车速", "—")
c5.metric("处理帧率", f"{meta['pipeline_fps']} FPS", help=f"{meta['model']} · {meta['device']} · imgsz {meta['imgsz']}")

st.caption(
    f"视频：{Path(str(meta['source'])).name} · {meta['width']}×{meta['height']} @ {meta['fps']} fps · {meta['frames']} 帧（{meta['duration_s']} s）　|　"
    f"模型：{meta['model']} · {meta['device']} · imgsz {meta['imgsz']} · conf {meta['conf']}　|　总耗时 {meta.get('elapsed_s', 0)} s"
)

tab_video, tab_chart, tab_table, tab_download = st.tabs(["🎬 标注视频", "📊 统计看板", "🧾 事件明细", "⬇️ 下载结果"])

with tab_video:
    video_path = paths.get("video")
    if video_path and Path(video_path).exists():
        st.video(video_path)
    else:
        st.info("本次分析未生成标注视频（已关闭「生成标注视频」选项）。")

    st.markdown("#### 分车道 / 方向统计")
    rows = []
    for line_id, stats in summary.get("line_stats", {}).items():
        row = {"计数线": line_id, "合计": stats["total"]}
        row.update({f"方向：{k}": v for k, v in stats["by_direction"].items()})
        row.update({f"车型：{k}": v for k, v in stats["by_class"].items()})
        rows.append(row)
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

with tab_chart:
    dashboard = paths.get("dashboard")
    if dashboard and Path(dashboard).exists():
        st.image(dashboard, use_container_width=True)
    else:
        st.info("未生成统计图表。")

with tab_table:
    if events:
        df = pd.DataFrame(events)
        columns = ["event_id", "time_s", "track_id", "class_name", "direction", "line_id", "speed_kmh", "overspeed", "confidence"]
        labels = {
            "event_id": "序号",
            "time_s": "时间 (s)",
            "track_id": "轨迹 ID",
            "class_name": "车型",
            "direction": "方向",
            "line_id": "计数线",
            "speed_kmh": "估算车速 (km/h)",
            "overspeed": "超速",
            "confidence": "置信度",
        }
        shown = df[[c for c in columns if c in df.columns]].rename(columns=labels)
        st.dataframe(shown, use_container_width=True, hide_index=True, height=440)
        st.caption(f"共 {len(df)} 条越线事件；完整字段（含像素坐标、zone_id）可在「下载结果」中获取 CSV。")
    else:
        st.info("当前参数下没有检测到越线事件，可尝试降低置信度阈值或调整计数线位置。")

with tab_download:
    d1, d2, d3, d4 = st.columns(4)
    csv_path = paths.get("csv")
    json_path = paths.get("json")
    dashboard = paths.get("dashboard")
    if csv_path and Path(csv_path).exists():
        d1.download_button("⬇️ 事件明细 CSV", data=Path(csv_path).read_bytes(), file_name="events.csv", mime="text/csv", use_container_width=True)
    if json_path and Path(json_path).exists():
        d2.download_button("⬇️ 汇总 JSON", data=Path(json_path).read_bytes(), file_name="summary.json", mime="application/json", use_container_width=True)
    if dashboard and Path(dashboard).exists():
        d3.download_button("⬇️ 统计看板 PNG", data=Path(dashboard).read_bytes(), file_name="dashboard.png", mime="image/png", use_container_width=True)
    video_path = paths.get("video")
    if video_path and Path(video_path).exists():
        d4.download_button("⬇️ 标注视频 MP4", data=Path(video_path).read_bytes(), file_name="trafficlens_annotated.mp4", mime="video/mp4", use_container_width=True)
    st.markdown(
        """
**输出文件说明**

| 文件 | 内容 |
| --- | --- |
| `annotated.mp4` | H.264 标注视频：检测框、轨迹、虚拟线圈、实时计数 HUD |
| `events.csv` | 每辆车的越线事件：时间、轨迹 ID、车型、方向、计数线、估算车速 |
| `summary.json` | 聚合统计：分方向、分车型、分车道、车速分布、运行元数据 |
| `dashboard.png` | 2×2 分析看板：方向环图、车型条形图、累计流量曲线、车速分布 |
"""
    )