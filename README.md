# 🛡️ YOLOv12 智能头盔检测与违规监控系统

<div align="center">

![Version](https://img.shields.io/badge/Version-2.1.1-orange.svg)
![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![PyTorch](https://img.shields.io/badge/PyTorch-2.0+-red.svg)
![YOLOv12](https://img.shields.io/badge/YOLOv12-Latest-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

**基于深度学习的实时头盔检测和违规行为监控系统**

[English](README.md) | 简体中文

</div>

---

## 📋 目录

- [项目简介](#-项目简介)
- [核心功能](#-核心功能)
- [技术架构](#-技术架构)
- [数据集展示](#-数据集展示)
- [训练效果](#-训练效果)
- [检测演示](#-检测演示)
- [快速开始](#-快速开始)
- [项目结构](#-项目结构)
- [性能指标](#-性能指标)
- [应用场景](#-应用场景)
- [未来展望](#-未来展望)

### 📚 相关文档

- [📦 Python Wheel 包说明](build_helmet_detector/README.md) - 独立可分发的检测工具包
- [📋 更新日志](CHANGELOG.md) - 版本更新历史

---

## 🎯 项目简介

本项目是一个**完整的端到端头盔检测解决方案**，结合了最先进的 **YOLOv12** 目标检测算法和 **BoT-SORT** 多目标跟踪算法，可以实现：

- ✅ **高精度检测**：识别人员是否佩戴头盔（准确率 84-92%）
- ✅ **实时跟踪**：为每个人分配唯一ID，持续追踪
- ✅ **违规记录**：自动截取违规帧，生成详细报告
- ✅ **灵活部署**：支持图片、视频、实时摄像头多种输入

### 🌟 项目亮点

| 特性 | 说明 |
|-----|------|
| 🚀 **最新算法** | YOLOv12 + BoT-SORT，业界领先 |
| 🎯 **高精度** | mAP@50 达到 84-92% |
| ⚡ **实时性** | 30-60 FPS，流畅检测 |
| 🔧 **易部署** | 完整脚本，开箱即用 |
| 📊 **可视化** | 丰富的训练和检测可视化 |
| 💡 **可扩展** | 易于添加新类别和功能 |

---

## 🚀 核心功能

### 1️⃣ 智能训练系统

- **多精度级别训练**：从快速训练到极致精度，满足不同需求
- **GPU显存优化**：专门针对 12GB GPU 优化配置
- **自动数据处理**：Pascal VOC → YOLO 格式自动转换
- **训练可视化**：实时监控损失、精度、学习率等指标

### 2️⃣ 高性能检测

- **双类别检测**：
  - ✅ With Helmet（佩戴头盔）
  - ⚠️ Without Helmet（未佩戴头盔）
- **多输入支持**：图片、视频、实时摄像头
- **批量处理**：支持文件夹批量检测

### 3️⃣ 智能跟踪监控 (v2.0 升级)

- **BoT-SORT 跟踪**：最先进的多目标跟踪算法
- **唯一ID分配**：每个人获得持久ID
- **二次检测复验** 🆕：对违规进行二次确认，减少误报
- **违规自动记录**：
  - 自动截取违规帧（完整图 + 裁剪图）
  - 🆕 保存违规视频片段（可调时长）
  - 🆕 精确记录违规时间点
  - 避免同一人重复记录
  - 生成时间戳和置信度报告

### 4️⃣ 违规告警通知 🆕 (v2.1)

- **多渠道通知**：支持邮件、企业微信、Server酱、钉钉
- **智能触发**：可配置置信度阈值和冷却时间
- **实时推送**：违规发生时立即通知相关人员
- **附带截图**：通知可携带违规截图（邮件）
- **详见**：[📄 通知配置说明](#-违规告警通知配置)

### 5️⃣ RTSP 多摄像头检测 🆕 (v2.1.1)

- **多摄像头并行**：同时连接多个网络摄像头
- **自动重连**：断线自动重连，7x24小时无人值守
- **广泛兼容**：支持海康、大华、宇视等主流品牌
- **智能帧率控制**：视频文件按原始 FPS 处理，RTSP 流实时处理
- **性能优化**：7-11 FPS 检测速度，支持跳帧、缩放
- **三种输入模式**：RTSP 流、本地摄像头、视频文件
- **详见**：[📹 RTSP 配置说明](#-rtsp-多摄像头配置)

### 6️⃣ 独立分发包 🆕

- **Python Wheel 包**：可独立安装分发
- **内置模型**：包含训练好的检测模型
- **命令行工具**：`helmet-detect` 一键使用
- **详见**：[📦 Wheel 包说明](build_helmet_detector/README.md)

### 7️⃣ 性能评估

- **多维度评估**：mAP、Precision、Recall、F1-Score
- **模型对比**：支持多个模型性能对比
- **推理速度测试**：评估实际部署性能

---

## 🏗️ 技术架构

```mermaid
graph TB
    A[数据集] --> B[数据预处理]
    B --> C[YOLOv12 模型训练]
    C --> D[模型评估]
    D --> E{精度满意?}
    E -->|否| F[精度优化训练]
    F --> D
    E -->|是| G[模型部署]
    G --> H[实时检测]
    G --> I[视频分析]
    G --> J[违规监控]
    H --> K[检测结果]
    I --> K
    J --> L[违规报告]
```

### 核心技术栈

| 组件 | 技术 | 版本 |
|-----|------|------|
| **深度学习框架** | PyTorch | 2.0+ |
| **目标检测** | YOLOv12 | Latest |
| **目标跟踪** | BoT-SORT / ByteTrack | Latest |
| **数据处理** | OpenCV, NumPy | Latest |
| **训练库** | Ultralytics | 8.3+ |

---

## 📊 数据集展示

### 数据集统计

- **总图片数**：766 张
- **标注格式**：Pascal VOC (XML)
- **类别数量**：2 类
  - With Helmet（佩戴头盔）
  - Without Helmet（未佩戴头盔）
- **训练/验证划分**：85% / 15%

### 样本展示

![训练样本](runs/train/helmets_12gb/train_batch0.jpg)
*训练批次样本 - 自动数据增强*

### 标签分布

![标签分布](runs/train/helmets_12gb/labels.jpg)
*数据集标签统计和分布*

![标签相关性](runs/train/helmets_12gb/labels_correlogram.jpg)
*标签相关性分析*

---

## 📈 训练效果

### 训练曲线

![训练结果](runs/train/helmets_12gb/results.png)
*完整训练过程 - 241轮训练，损失持续下降，精度稳步提升*

**关键指标变化：**
- 📉 **Box Loss**：1.5 → 0.8 (↓46%)
- 📉 **Class Loss**：1.2 → 0.4 (↓67%)
- 📈 **mAP@50**：0.65 → 0.843 (↑29%)
- 📈 **mAP@50-95**：0.38 → 0.508 (↑34%)

### 性能曲线

#### Precision-Recall 曲线

![PR曲线](runs/train/helmets_12gb/PR_curve.png)
*PR曲线 - mAP@50 = 84.3%*

#### F1-Score 曲线

![F1曲线](runs/train/helmets_12gb/F1_curve.png)
*F1曲线 - 最佳阈值 0.455*

#### Precision 曲线

![P曲线](runs/train/helmets_12gb/P_curve.png)
*Precision曲线*

#### Recall 曲线

![R曲线](runs/train/helmets_12gb/R_curve.png)
*Recall曲线*

### 混淆矩阵

![混淆矩阵](runs/train/helmets_12gb/confusion_matrix.png)
*混淆矩阵 - 模型分类准确性*

![归一化混淆矩阵](runs/train/helmets_12gb/confusion_matrix_normalized.png)
*归一化混淆矩阵*

### 验证结果对比

#### 真实标签 vs 预测结果

<table>
<tr>
<td><img src="runs/train/helmets_12gb/val_batch0_labels.jpg" alt="标签"></td>
<td><img src="runs/train/helmets_12gb/val_batch0_pred.jpg" alt="预测"></td>
</tr>
<tr>
<td align="center"><b>真实标签</b></td>
<td align="center"><b>模型预测</b></td>
</tr>
</table>

---

## 🎬 检测演示

### 违规检测示例

![违规检测完整帧](violations/violation_full_id-1_frame88_20251123_171210_650414.jpg)
*违规检测 - 完整画面，红框标注未佩戴头盔人员*

![违规检测裁剪图](violations/violation_crop_id-1_frame88_20251123_171210_650414.jpg)
*违规区域裁剪 - 自动截取违规人员*

### 检测界面说明

```
┌─────────────────────────────────────────┐
│  🟢 绿色框 = 正常佩戴头盔              │
│  🔴 红色框 = ⚠️ 违规未佩戴             │
│  ID标签 = 跟踪ID + 置信度              │
│  统计信息 = 实时违规数量               │
└─────────────────────────────────────────┘
```

---

## ⚡ 快速开始

### 环境要求

```bash
Python >= 3.8
PyTorch >= 2.0
CUDA >= 11.8 (GPU训练)
```

### 安装依赖

```bash
# 安装依赖
pip install -r requirements.txt

# 安装跟踪器依赖
pip install lap
```

### 5分钟快速体验

#### 1. 训练模型

```bash
python train.py
```

**配置说明：**
- 模型：yolov12s
- 轮数：200 epochs
- 时间：4-6 小时
- 精度：~85% mAP@50

#### 2. 预测图片

```bash
python predict.py --model runs/train/helmets/weights/best.pt --source test.jpg --show
```

#### 3. 违规检测 (v2.0)

```bash
# 基础检测（默认1秒违规视频片段）
python detect_violations.py --source test_video.mp4

# 自定义违规视频片段时长（2秒）
python detect_violations.py --source test_video.mp4 --clip-duration 2
```

**输出目录结构：**
```
violations/
├── violation_frames/    # 违规帧（带标注）
├── violation_avatars/   # 违规头像
├── violation_videos/    # 违规视频片段
└── violation_records.txt # 违规记录（含时间）
```

### 完整训练流程

```bash
# 方案A：标准训练（推荐）
python train.py

# 方案B：12GB GPU优化
python train_12gb_gpu.py
# 选择 [2] BALANCED 模式

# 方案C：精度提升训练（88-92%）
python train_boost_precision.py
# 选择 [1] STANDARD 模式
```

## 🗂️ 项目结构

```
yolov12-sever/
│
├── 📁 mydata/                          # 原始数据集
│   ├── images/                         # 图片（766张）
│   └── annotations/                    # XML标注
│
├── 📁 datasets/helmets/                # YOLO格式数据（自动生成）
│   ├── images/train/                   # 训练图片
│   ├── images/val/                     # 验证图片
│   ├── labels/train/                   # 训练标签
│   ├── labels/val/                     # 验证标签
│   └── data.yaml                       # 数据配置
│
├── 📁 runs/train/                      # 训练结果
│   ├── helmets/                        # 标准训练
│   ├── helmets_12gb/                   # 12GB优化
│   └── helmets_boosted/                # 精度提升
│
├── 📁 violations/                      # 违规检测结果
│   ├── violation_frames/               # 违规帧截图
│   ├── violation_avatars/              # 违规头像
│   ├── violation_videos/               # 违规视频片段
│   ├── violation_records.txt           # 违规记录（含时间）
│   └── violation_detection_*.mp4       # 标注视频
│
├── 📁 rtsp_violations/                 # 🆕 RTSP多摄像头检测结果
│   └── {camera_id}/                    # 每个摄像头单独目录
│       ├── violation_frames/           # 违规帧
│       ├── violation_avatars/          # 违规头像
│       └── violation_records.txt       # 违规记录
│
├── 📁 build_helmet_detector/           # Wheel 打包目录
│   ├── helmet_detector_pkg/            # 包源码
│   ├── dist/                           # 打包输出
│   └── README.md                       # 包说明文档
│
├── 🐍 训练脚本
│   ├── train.py                        ⭐ 标准训练
│   ├── train_12gb_gpu.py              # 12GB优化
│   ├── train_high_precision.py        # 高精度训练
│   └── train_boost_precision.py       # 精度提升
│
├── 🐍 检测脚本
│   ├── predict.py                      # 图片/视频预测
│   ├── detect_violations.py           ⭐ 违规检测
│   └── rtsp_manager.py                🆕 RTSP多摄像头检测
│
├── 🐍 通知模块
│   ├── notifier.py                     # 多渠道通知
│   └── notification_config.yaml        # 通知配置模板
│
├── 🐍 测试脚本
│   ├── test_rtsp_system.py            🆕 RTSP系统测试
│   └── test_cameras_config.yaml       🆕 测试摄像头配置
│
├── 🐍 工具脚本   
│   ├── quick_start.py                 # 快速向导
│   └── app.py                         # Gradio演示界面
│
├── ⚙️ 配置文件
│   ├── cameras_config.yaml             # 摄像头配置模板
│   ├── requirements.txt                # 依赖列表
│   └── pyproject.toml                  # 项目配置
│
└── 📄 文档
    ├── README.md                       # 本文档
    ├── CHANGELOG.md                    # 更新日志
    └── build_helmet_detector/README.md # Wheel 包说明
```

---

## 📊 性能指标

### 模型性能对比

| 模型配置 | 模型 | mAP@50 | mAP@50-95 | 推理速度 | 显存占用 | 训练时间 |
|---------|------|---------|-----------|---------|---------|---------|
| train.py | yolov12s | **84.3%** | **50.8%** | 8ms | 8GB | 4-6h |
| train_12gb_gpu (BALANCED) | yolov12s | 85-87% | 51-53% | 8ms | 8.5GB | 6-8h |
| train_12gb_gpu (HIGH) | yolov12m | 88-90% | 56-60% | 12ms | 10GB | 10-14h |
| train_boost (STANDARD) | yolov12m | 88-90% | 56-60% | 12ms | 10GB | 10-14h |
| train_boost (ULTRA) | yolov12m | 90-92% | 60-64% | 12ms | 10GB | 16-20h |

### 详细指标（当前最佳模型）

```
┌─────────────────────────────────────┐
│  模型: yolov12s                     │
│  训练轮数: 241 (早停)               │
├─────────────────────────────────────┤
│  mAP@0.5      : 0.8430 (84.30%)    │
│  mAP@0.5:0.95 : 0.5082 (50.82%)    │
│  Precision    : 0.82   (82%)       │
│  Recall       : 0.85   (85%)       │
│  F1-Score     : 0.835  (83.5%)     │
└─────────────────────────────────────┘
```

### 检测速度

| 硬件            | 模型 | 分辨率 | FPS | 批次大小 |
|---------------|------|--------|-----|---------|
| RTX 4070 12GB | yolov12s | 640×640 | 60+ | 16 |
| RTX 4070 12GB | yolov12m | 640×640 | 45+ | 8 |
| CPU (i5)      | yolov12s | 640×640 | 8-12 | 1 |

---

## 🎯 应用场景

### 1. 🚦 交通监控

- **场景**：道路监控摄像头
- **功能**：检测骑行者是否佩戴头盔
- **输出**：违规抓拍、统计报告

```bash
python detect_violations.py \
    --source traffic_cam.mp4 \
    --conf 0.6 \
    --save-video
```

### 2. 🏗️ 工地安全

- **场景**：建筑工地安全监控
- **功能**：监控工人安全装备
- **输出**：实时预警、违规记录

```bash
python detect_violations.py \
    --source construction.mp4 \
    --tracker botsort \
    --output safety_violations
```

### 3. 🏫 校园管理

- **场景**：学校门口监控
- **功能**：学生骑行安全管理
- **输出**：安全教育数据

### 4. 🏢 企业安全

- **场景**：厂区内部监控
- **功能**：员工安全监督
- **输出**：合规性报告

---

## 🛠️ 使用示例

### 训练自定义模型

```python
from ultralytics import YOLO

# 加载预训练模型
model = YOLO('yolov12s.pt')

# 训练
results = model.train(
    data='datasets/helmets/data.yaml',
    epochs=200,
    imgsz=640,
    batch=16,
    device=0
)
```

### 图片检测

```python
from ultralytics import YOLO

model = YOLO('runs/train/helmets_12gb/weights/best.pt')
results = model.predict('test.jpg', show=True, conf=0.5)
```

### 视频违规检测 (v2.0)

```python
from detect_violations import HelmetViolationDetector

detector = HelmetViolationDetector(
    model_path='runs/train/helmets_12gb/weights/best.pt',
    output_base='violations'  # 自动创建递增编号目录
)

detector.detect_video(
    video_path='traffic.mp4',
    tracker='botsort',
    save_video=True,
    clip_duration=2.0  # 违规视频片段时长（秒）
)

# 输出目录包含：
# - violation_frames/    违规帧（带标注）
# - violation_avatars/   违规头像
# - violation_videos/    违规视频片段
# - violation_records.txt 违规记录（含时间）
```

### 批量处理

```python
import glob
from detect_violations import HelmetViolationDetector

detector = HelmetViolationDetector('runs/train/helmets_12gb/weights/best.pt')

for video in glob.glob('videos/*.mp4'):
    print(f"处理: {video}")
    detector.detect_video(video, show=False, save_video=True)
```

---

## 🔧 高级配置

### 自定义训练参数

```python
# train.py 中修改
MODEL_NAME = 'yolov12m.pt'  # 使用更大模型
EPOCHS = 300                 # 增加训练轮数
IMGSZ = 1280                # 提高图片分辨率
BATCH = 8                   # 根据显存调整
```

### 自定义检测参数 (v2.0)

```bash
python detect_violations.py \
    --source video.mp4 \
    --model custom_model.pt \
    --conf 0.7 \              # 提高置信度阈值
    --tracker botsort \
    --clip-duration 3 \       # 违规视频片段时长（秒）
    --output custom_violations
```

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--source` | 视频路径 | 必填 |
| `--model` | 模型路径 | best.pt |
| `--conf` | 置信度阈值 | 0.5 |
| `--tracker` | 跟踪算法 | botsort |
| `--clip-duration` | 违规视频片段时长（秒） | 1.0 |
| `--output` | 输出目录 | violations |
| `--no-show` | 不显示画面 | - |
| `--no-save-video` | 不保存标注视频 | - |
| `--no-notify` | 禁用违规通知 | - |
| `--notify-config` | 通知配置文件路径 | notification_config.yaml |

### 🔔 违规告警通知配置

编辑 `notification_config.yaml` 配置通知功能：

```yaml
notification:
  enabled: true
  trigger:
    confidence_threshold: 0.6  # 置信度阈值
    cooldown_seconds: 60       # 同一ID通知冷却时间
    include_image: true        # 是否附带截图

# 邮件通知
email:
  enabled: true
  smtp_server: "smtp.qq.com"
  smtp_port: 465
  sender_email: "your_email@qq.com"
  sender_password: "your_auth_code"  # 邮箱授权码
  receivers:
    - "receiver@example.com"

# 企业微信机器人
wecom:
  enabled: false
  webhook_url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=YOUR_KEY"

# Server酱 (个人微信)
serverchan:
  enabled: false
  send_key: "YOUR_SENDKEY"

# 钉钉机器人
dingtalk:
  enabled: false
  webhook_url: "https://oapi.dingtalk.com/robot/send?access_token=YOUR_TOKEN"
```

**支持的通知渠道：**

| 渠道 | 说明 | 配置难度 |
|------|------|----------|
| 📧 邮件 | 支持QQ/163/企业邮箱，可附带截图 | ⭐⭐ |
| 💬 企业微信 | 群机器人推送，支持@指定人 | ⭐ |
| 📢 Server酱 | 个人微信推送，免费 | ⭐ |
| 🔔 钉钉 | 群机器人推送，支持加签 | ⭐ |

### 📹 RTSP 多摄像头配置

#### 单摄像头 RTSP 检测

```bash
# 直接指定 RTSP URL
python rtsp_manager.py --source "rtsp://admin:password@192.168.1.100:554/stream" --show

# 本地摄像头
python rtsp_manager.py --source 0 --show

# 视频文件（用于测试）
python rtsp_manager.py --source test_video.mp4 --show
```

#### 多摄像头配置文件

编辑 `cameras_config.yaml`：

```yaml
cameras:
  - id: "cam_entrance"
    name: "入口监控"
    url: "rtsp://admin:password@192.168.1.100:554/Streaming/Channels/101"
    enabled: true
    reconnect_interval: 5    # 断线重连间隔（秒）
    frame_skip: 1            # 跳帧（降低CPU）

  - id: "cam_workshop"
    name: "车间监控"
    url: "rtsp://admin:password@192.168.1.101:554/cam/realmonitor?channel=1&subtype=0"
    enabled: true
    resize_width: 1280       # 缩放分辨率
    resize_height: 720
```

```bash
# 使用配置文件启动多摄像头检测
python rtsp_manager.py --config cameras_config.yaml --show
```

#### 快速测试

运行内置测试脚本验证 RTSP 系统功能：

```bash
# 使用测试视频验证系统功能
python test_rtsp_system.py
```

预期输出：
```
✅ 测试成功！检测到 X 个违规
   输出目录: rtsp_violations_test/test_cam
```

#### 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--source` | 单个 RTSP URL 或视频文件 | - |
| `--config` | 摄像头配置文件 (YAML) | - |
| `--model` | 模型路径 | best.pt |
| `--output` | 输出目录 | rtsp_violations |
| `--conf` | 置信度阈值 | 0.5 |
| `--show` | 显示检测画面 | - |
| `--no-notify` | 禁用通知 | - |

**常见摄像头 RTSP 格式：**

| 品牌 | URL格式 |
|------|---------|
| 海康威视 | `rtsp://user:pass@IP:554/Streaming/Channels/101` |
| 大华 | `rtsp://user:pass@IP:554/cam/realmonitor?channel=1&subtype=0` |
| 宇视 | `rtsp://user:pass@IP:554/video1` |

#### 输出目录结构

```
rtsp_violations/
└── {camera_id}/               # 每个摄像头单独目录
    ├── violation_frames/      # 违规帧（带红框标注）
    ├── violation_avatars/     # 违规头像裁剪
    └── violation_records.txt  # 违规记录文本
```

### 调整跟踪算法

创建自定义配置文件 `custom_botsort.yaml`:

```yaml
tracker_type: botsort
track_high_thresh: 0.6
track_low_thresh: 0.2
new_track_thresh: 0.7
track_buffer: 60
match_thresh: 0.8
```

---

## 📈 性能优化建议

### 提升检测精度

1. **使用更大模型**
   ```bash
   python train_boost_precision.py
   # 选择 STANDARD 或 ULTRA 模式
   ```

2. **增加训练数据**
   - 收集更多样化的数据
   - 平衡类别分布

3. **数据增强**
   - 增加旋转、缩放、颜色变换
   - 使用 Mosaic、Mixup 等技术

### 提升检测速度

1. **模型量化**
   ```python
   model.export(format='engine', int8=True)
   ```

2. **降低分辨率**
   ```python
   results = model.predict(source, imgsz=416)
   ```

3. **批量推理**
   ```python
   results = model.predict(sources, batch=16)
   ```

---

## 🐛 常见问题

### Q1: CUDA out of memory?

**解决方案：**
```bash
# 使用12GB优化脚本
python train_12gb_gpu.py

# 或减小批次大小
BATCH = 8  # 在 train.py 中修改
```

### Q2: 训练精度不够高?

**解决方案：**
```bash
# 使用精度提升训练
python train_boost_precision.py

# 或增加训练轮数
EPOCHS = 300
patience = 0  # 禁用早停
```

### Q3: 跟踪ID频繁切换?

**解决方案：**
```bash
# 使用 BoT-SORT
--tracker botsort

# 调整跟踪参数
track_buffer: 60  # 增加缓冲帧数
```

### Q4: lap 模块找不到?

**解决方案：**
```bash
pip install lap
# 然后重启 Python 环境
```

---

## 🤝 贡献指南

欢迎贡献代码、报告问题或提出建议！

---

## 📄 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

---

## 🙏 致谢

- [Ultralytics YOLOv12](https://github.com/ultralytics/ultralytics) - YOLOv12 实现
- [BoT-SORT](https://github.com/NirAharon/BoT-SORT) - 目标跟踪算法
- [PyTorch](https://pytorch.org/) - 深度学习框架

---

## 📞 联系方式

- 📧 Email: your_email@example.com

---

## 🎓 引用

如果本项目对您的研究有帮助，请引用：

---

## 🌟 Star History

如果觉得本项目有用，请给个 ⭐ Star！


---

## 🚀 未来展望

### ✅ 已完成

- [x] 实时流媒体支持（RTSP 多摄像头检测）
- [x] 多渠道通知（邮件/企业微信/钉钉/Server酱）
- [x] 违规视频片段保存
- [x] 二次检测复验
- [x] Python Wheel 独立分发包

### 🔜 进行中

- [ ] 支持更多安全装备检测（口罩、工服等）
- [ ] Web 可视化仪表板
- [ ] RESTful API 服务
- [ ] 数据库集成

### 📋 规划中

- [ ] 移动端应用
- [ ] 云端部署方案
- [ ] 模型轻量化（边缘设备部署）
- [ ] 人脸识别/人员身份关联

---

<div align="center">

**Made with ❤️ by YOLOv12 Helmet Detection Team**

[⬆ 返回顶部](#️-yolov12-智能头盔检测与违规监控系统)

</div>
