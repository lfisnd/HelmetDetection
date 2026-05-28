# --------------------------------------------------------
# 头盔检测系统 - PyQt5桌面版
# 高性能GUI，支持图片和视频检测
# --------------------------------------------------------

import sys
import cv2
import os
import shutil
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict, Counter
from ultralytics import YOLO
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QMessageBox, QGroupBox,
    QSlider, QComboBox, QTextEdit, QProgressBar, QSplitter,
    QFrame, QGridLayout, QCheckBox, QSpinBox, QTabWidget,
    QListWidget, QListWidgetItem, QDialog, QTableWidget, QTableWidgetItem,
    QHeaderView, QDateEdit, QTimeEdit, QRadioButton, QButtonGroup,
    QStackedWidget, QScrollArea, QFormLayout, QLineEdit, QInputDialog
)
from PyQt5.QtCore import Qt, QTimer, QThread, pyqtSignal, QObject, QSize, QDate, QPoint
from PyQt5.QtGui import QImage, QPixmap, QFont, QIcon, QPalette, QColor, QPainter, QPen, QBrush

# 数据统计和报表模块
try:
    import numpy as np
    NUMPY_ENABLED = True
except ImportError:
    NUMPY_ENABLED = False

try:
    import openpyxl
    EXCEL_ENABLED = True
except ImportError:
    EXCEL_ENABLED = False
    print("警告: openpyxl 未安装，Excel导出功能不可用。请运行: pip install openpyxl")

# 语音播报模块
try:
    import pyttsx3
    VOICE_ENABLED = True
except ImportError:
    VOICE_ENABLED = False
    print("警告: pyttsx3 未安装，语音播报功能不可用。请运行: pip install pyttsx3")

# 邮件告警模块
try:
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    from email.mime.image import MIMEImage
    EMAIL_ENABLED = True
except ImportError:
    EMAIL_ENABLED = False
    print("警告: 邮件模块不可用")


class EmailSender:
    """邮件发送器 - 用于违规告警邮件通知"""
    def __init__(self):
        self.enabled = False
        self.smtp_server = "smtp.qq.com"
        self.smtp_port = 587
        self.sender_email = ""
        self.sender_password = ""  # QQ邮箱授权码
        self.receiver_email = ""  # 默认接收邮箱由用户配置
        
    def configure(self, sender_email, sender_password, receiver_email=None, smtp_server=None, smtp_port=None):
        """配置邮件发送参数"""
        self.sender_email = sender_email
        self.sender_password = sender_password
        if receiver_email:
            self.receiver_email = receiver_email
        if smtp_server:
            self.smtp_server = smtp_server
        if smtp_port:
            self.smtp_port = smtp_port
        self.enabled = True
        print(f"[邮件告警] 已配置: {sender_email} -> {self.receiver_email}")
        
    def send_alert(self, subject, body, image_paths=None):
        """发送告警邮件"""
        if not EMAIL_ENABLED or not self.enabled:
            print("[邮件告警] 邮件功能未启用")
            return False
            
        try:
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.receiver_email
            msg['Subject'] = subject
            
            # 添加邮件正文
            msg.attach(MIMEText(body, 'html', 'utf-8'))
            
            # 添加图片附件
            if image_paths:
                for idx, img_path in enumerate(image_paths[:5]):  # 最多5张图
                    if os.path.exists(img_path):
                        with open(img_path, 'rb') as f:
                            img_data = f.read()
                        image = MIMEImage(img_data)
                        image.add_header('Content-ID', f'<image{idx}>')
                        image.add_header('Content-Disposition', 'attachment', filename=os.path.basename(img_path))
                        msg.attach(image)
                        
            # 发送邮件
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.sender_email, self.sender_password)
            server.send_message(msg)
            server.quit()
            
            print(f"[邮件告警] 邮件已发送至 {self.receiver_email}")
            return True
        except Exception as e:
            print(f"[邮件告警] 发送失败: {e}")
            return False


class VoiceThread(QThread):
    """语音播报线程 - 异步执行避免阻塞"""
    def __init__(self, text):
        super().__init__()
        self.text = text
        
    def run(self):
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 150)
            engine.setProperty('volume', 0.9)
            engine.say(self.text)
            engine.runAndWait()
            engine.stop()
            print(f"[语音播报] {self.text}")
        except Exception as e:
            print(f"语音播报失败: {e}")


class VoiceAnnouncer:
    """语音播报器 - 用于检测违规时语音提醒"""
    def __init__(self):
        self.enabled = VOICE_ENABLED
        self.last_announce_time = 0
        self.announce_cooldown = 3  # 语音播报冷却时间（秒）
        self.current_voice_thread = None  # 当前语音线程
        
        if self.enabled:
            print("语音播报模块已启用")
        else:
            print("语音播报模块未启用（pyttsx3 未安装）")
    
    def announce(self, text, force=False):
        """播报语音（异步非阻塞）
        Args:
            text: 要播报的文本
            force: 是否强制播报（忽略冷却时间）
        """
        if not self.enabled:
            return
            
        # 检查冷却时间，避免频繁播报（除非强制播报）
        current_time = time.time()
        if not force and current_time - self.last_announce_time < self.announce_cooldown:
            return
            
        # 停止之前的语音线程（如果有）
        if self.current_voice_thread and self.current_voice_thread.isRunning():
            self.current_voice_thread.terminate()
            self.current_voice_thread.wait()
            
        # 创建新的语音线程并启动
        self.current_voice_thread = VoiceThread(text)
        self.current_voice_thread.start()
        self.last_announce_time = current_time
    
    def reset_cooldown(self):
        """重置冷却时间，允许立即播报"""
        self.last_announce_time = 0
        print("语音播报冷却时间已重置")
    
    def announce_violation(self):
        """播报违规提醒"""
        self.announce("检测到未佩戴头盔")
    
    def set_enabled(self, enabled):
        """设置是否启用语音播报"""
        self.enabled = enabled and VOICE_ENABLED
    
    def is_enabled(self):
        """检查语音播报是否启用"""
        return self.enabled and VOICE_ENABLED

# 获取脚本所在目录
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# 模型路径配置
def get_model_paths():
    paths = []
    abs_paths = [
        os.path.join(SCRIPT_DIR, "模型文件", "best11.pt"),
        os.path.join(SCRIPT_DIR, "模型文件", "best8.pt"),
        os.path.join(SCRIPT_DIR, "runs", "train", "bike_helmets", "weights", "best.pt"),
    ]
    rel_paths = [
        "模型文件/best11.pt",
        "模型文件/best8.pt",
        "runs/train/bike_helmets/weights/best.pt",
        "runs/train/bike_helmets_12gb/weights/best.pt",
        "best.pt",
        "yolov8n.pt",
        "yolov8s.pt"
    ]
    paths = abs_paths + rel_paths
    return paths

MODEL_PATHS = get_model_paths()

# 默认模型(选择第一个存在的)
DEFAULT_MODEL = None
for model_path in MODEL_PATHS:
    if os.path.exists(model_path):
        DEFAULT_MODEL = model_path
        break

# 导出目录
EXPORT_DIR = os.path.join(SCRIPT_DIR, "exports")
if not os.path.exists(EXPORT_DIR):
    os.makedirs(EXPORT_DIR)

# 历史记录数据库路径
HISTORY_DB = os.path.join(SCRIPT_DIR, "detection_history.json")

class DetectionThread(QThread):
    """检测线程，避免界面卡顿"""
    progress_updated = pyqtSignal(int, int)  # 当前帧, 总帧数
    frame_ready = pyqtSignal(object, dict)   # 处理后的帧, 统计信息
    detection_finished = pyqtSignal(dict, list, str)  # 统计, 违规图片, 媒体类型
    error_occurred = pyqtSignal(str)         # 错误信息
    violation_detected = pyqtSignal()        # 检测到违规信号
    
    def __init__(self, model_path, file_path, file_type, conf_threshold, show_all, skip_frames, voice_announcer=None, show_trajectory=True, trajectory_length=50):
        super().__init__()
        self.model_path = model_path
        self.file_path = file_path
        self.file_type = file_type
        self.conf_threshold = conf_threshold
        self.show_all = show_all
        self.skip_frames = skip_frames  # 这是一个整数，不是控件
        self.is_running = True
        self.temp_dir = None
        self.voice_announcer = voice_announcer  # 使用传入的语音播报器，不创建新的
        self.show_trajectory = show_trajectory  # 是否显示轨迹
        self.trajectory_length = trajectory_length  # 轨迹历史点数量
        self.trajectories = {}  # 存储轨迹: {track_id: [(x,y), (x,y), ...]}
        
    def run(self):
        try:
            # 重置语音播报冷却时间（每次新检测都允许播报）
            if self.voice_announcer:
                self.voice_announcer.reset_cooldown()
            
            # 加载模型
            model = YOLO(self.model_path, verbose=False)
            
            # 创建临时目录
            self.temp_dir = os.path.join(EXPORT_DIR, f"temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
            os.makedirs(self.temp_dir, exist_ok=True)
            
            # 重置违规人员ID集合，确保每次检测都能重新播报
            self.violation_person_ids = set()
            
            if self.file_type == "image":
                self.detect_image(model)
            else:
                self.detect_video(model)
                
        except Exception as e:
            self.error_occurred.emit(str(e))
            
    def detect_image(self, model):
        # 读取图片
        frame = cv2.imread(self.file_path)
        if frame is None:
            self.error_occurred.emit("无法读取图片")
            return
            
        # 运行检测
        results = model.predict(source=frame, imgsz=640, conf=self.conf_threshold, verbose=False)
        
        # 绘制结果
        annotated_frame, stats, violation_images = self.draw_results(
            results[0], frame, save_violations=True, output_dir=self.temp_dir, show_all=self.show_all
        )
        
        # 保存结果
        output_path = os.path.join(self.temp_dir, "result.jpg")
        cv2.imwrite(output_path, annotated_frame)
        
        # 检测完成后播报违规人数
        if stats['without_helmet'] > 0 and self.voice_announcer and self.voice_announcer.is_enabled():
            count = stats['without_helmet']
            if count == 1:
                self.voice_announcer.announce("检测到1人未佩戴头盔", force=True)
            else:
                self.voice_announcer.announce(f"检测到{count}人未佩戴头盔", force=True)
            self.violation_detected.emit()
        
        # 发送信号
        self.frame_ready.emit(annotated_frame, stats)
        self.detection_finished.emit(stats, violation_images, "Image")
        
    def detect_video(self, model):
        cap = cv2.VideoCapture(self.file_path)
        if not cap.isOpened():
            self.error_occurred.emit("无法打开视频")
            return
            
        # 视频参数
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 创建输出视频
        output_path = os.path.join(self.temp_dir, "result.mp4")
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        frame_count = 0
        total_stats = {'total': 0, 'with_helmet': 0, 'without_helmet': 0}
        all_violation_images = []
        tracked_persons = {}
        # 使用实例变量而不是局部变量，确保跨帧跟踪
        if not hasattr(self, 'violation_person_ids'):
            self.violation_person_ids = set()
        last_results = None  # 保存上一次检测结果
        
        while self.is_running and cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
                
            frame_count += 1
            
            # 每N帧处理一次（性能优化），但使用跟踪保持连续性
            process_this_frame = frame_count % self.skip_frames == 0
            
            if process_this_frame:
                # 执行检测和跟踪
                results = model.track(source=frame, imgsz=640, conf=self.conf_threshold, verbose=False, persist=True)
                last_results = results[0]  # 保存最新结果
            
            # 如果有检测结果，绘制（保持框的连续性）
            if last_results is not None:
                annotated_frame, stats, violation_images = self.draw_results_with_tracking(
                    last_results, frame, save_violations=process_this_frame, frame_num=frame_count,
                    output_dir=self.temp_dir, tracked_persons=tracked_persons,
                    violation_person_ids=self.violation_person_ids, show_all=self.show_all
                )
                
                # 只有在处理帧时才更新统计和图片
                if process_this_frame:
                    total_stats['total'] = len(tracked_persons)
                    total_stats['with_helmet'] = sum(1 for p in tracked_persons.values() if p.get('has_helmet', False))
                    total_stats['without_helmet'] = sum(1 for p in tracked_persons.values() if not p.get('has_helmet', False))
                    all_violation_images.extend(violation_images)
            else:
                annotated_frame = frame
            
            # 写入视频
            out.write(annotated_frame)
            
            # 发送帧更新（每N帧）
            if frame_count % min(10, self.skip_frames) == 0:
                self.progress_updated.emit(frame_count, total_frames)
                self.frame_ready.emit(annotated_frame, total_stats)
                
        cap.release()
        out.release()
        
        # 发送完成信号
        self.detection_finished.emit(total_stats, all_violation_images, "Video")
        
    def draw_results(self, result, frame, save_violations=False, output_dir=None, show_all=True):
        annotated_frame = frame.copy()
        original_frame = frame.copy()
        
        stats = {'total': 0, 'with_helmet': 0, 'without_helmet': 0}
        violation_images = []
        
        if result.boxes is None or len(result.boxes) == 0:
            return annotated_frame, stats, violation_images
            
        for i, box in enumerate(result.boxes):
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            
            stats['total'] += 1
            
            # 类别: 0=带头盔, 1=不带头盔
            if cls_id == 0:
                stats['with_helmet'] += 1
                color = (0, 255, 0)  # 绿色
                label = f'Helmet {conf:.2f}'
                
                # 如果设置为仅显示违规，跳过绘制戴头盔的
                if not show_all:
                    continue
            else:
                stats['without_helmet'] += 1
                color = (0, 0, 255)  # 红色
                label = f'No Helmet {conf:.2f}'
                
                # 保存违规图片
                if save_violations and output_dir:
                    avatar = self.extract_avatar(original_frame, x1, y1, x2, y2)
                    if avatar is not None:
                        filename = f"违规人员_{i+1}_{datetime.now().strftime('%H%M%S')}.jpg"
                        filepath = os.path.join(output_dir, filename)
                        cv2.imwrite(filepath, avatar)
                        violation_images.append({
                            'filename': filename,
                            'path': filepath,
                            'confidence': conf,
                            'person_id': i + 1
                        })
            
            # 绘制框
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            # 绘制标签
            (label_w, label_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.rectangle(annotated_frame, (x1, y1 - label_h - 10), (x1 + label_w, y1), color, -1)
            cv2.putText(annotated_frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

        return annotated_frame, stats, violation_images
        
    def draw_results_with_tracking(self, result, frame, save_violations=False, frame_num=0,
                                  output_dir=None, tracked_persons=None, violation_person_ids=None, show_all=True):
        if tracked_persons is None:
            tracked_persons = {}
        if violation_person_ids is None:
            violation_person_ids = set()
            
        annotated_frame = frame.copy()
        original_frame = frame.copy()
        
        stats = {'total': 0, 'with_helmet': 0, 'without_helmet': 0}
        violation_images = []
        
        if result.boxes is None or len(result.boxes) == 0:
            # 即使没有检测到，也绘制已有的轨迹
            annotated_frame = self.draw_trajectories(annotated_frame)
            return annotated_frame, stats, violation_images
            
        has_tracking = hasattr(result.boxes, 'id') and result.boxes.id is not None
        
        for i, box in enumerate(result.boxes):
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            
            # 计算中心点用于轨迹
            x_center = (x1 + x2) // 2
            y_center = (y1 + y2) // 2
            
            # 获取跟踪ID
            track_id = None
            if has_tracking and i < len(result.boxes.id):
                track_id = int(result.boxes.id[i])
            else:
                track_id = i
            
            # 更新轨迹（始终更新，即使不显示检测框）
            self.update_trajectory(track_id, x_center, y_center)
                
            # 更新跟踪信息
            if track_id not in tracked_persons:
                tracked_persons[track_id] = {
                    'frames': [],
                    'has_helmet': False,
                    'first_frame': frame_num
                }
            tracked_persons[track_id]['frames'].append(frame_num)
            
            # 决定是否绘制这个检测
            should_draw = True
            
            # 统计
            if cls_id == 0:
                stats['with_helmet'] += 1
                tracked_persons[track_id]['has_helmet'] = True
                color = (0, 255, 0)
                label = f'Helmet ID:{track_id} {conf:.2f}'
                
                # 如果设置为仅显示违规，跳过绘制戴头盔的检测框
                if not show_all:
                    should_draw = False
            else:
                stats['without_helmet'] += 1
                color = (0, 0, 255)
                label = f'No Helmet ID:{track_id} {conf:.2f}'
                
                # 触发语音播报（每个ID只播报一次）
                if track_id not in violation_person_ids:
                    if self.voice_announcer and self.voice_announcer.is_enabled():
                        self.voice_announcer.announce_violation()
                        self.violation_detected.emit()
                
                # 保存违规图片（每个ID只保存一次）
                if save_violations and output_dir and track_id not in violation_person_ids:
                    violation_person_ids.add(track_id)
                    avatar = self.extract_avatar(original_frame, x1, y1, x2, y2)
                    if avatar is not None:
                        filename = f"违规ID_{track_id}_帧_{frame_num}.jpg"
                        filepath = os.path.join(output_dir, filename)
                        cv2.imwrite(filepath, avatar)
                        violation_images.append({
                            'filename': filename,
                            'path': filepath,
                            'confidence': conf,
                            'person_id': track_id,
                            'frame_num': frame_num
                        })
                        
            # 如果需要绘制，才绘制边界框和中心点
            if should_draw:
                # 绘制边界框
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                (label_w, label_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                cv2.rectangle(annotated_frame, (x1, y1 - label_h - 10), (x1 + label_w, y1), color, -1)
                cv2.putText(annotated_frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

                # 绘制当前中心点
                track_color = self.get_track_color(track_id)
                cv2.circle(annotated_frame, (x_center, y_center), 6, track_color, -1)
            
        # 绘制所有轨迹
        annotated_frame = self.draw_trajectories(annotated_frame)
        
        stats['total'] = len(tracked_persons)
        
        return annotated_frame, stats, violation_images
        
    def extract_avatar(self, frame, x1, y1, x2, y2):
        h, w = frame.shape[:2]
        box_width = x2 - x1
        box_height = y2 - y1
        margin_x = max(20, int(box_width * 0.3))
        margin_y = max(20, int(box_height * 0.3))
        
        x1_crop = max(0, x1 - margin_x)
        y1_crop = max(0, y1 - margin_y)
        x2_crop = min(w, x2 + margin_x)
        y2_crop = min(h, y2 + margin_y)
        
        avatar = frame[y1_crop:y2_crop, x1_crop:x2_crop]
        
        if avatar.shape[0] > 0 and avatar.shape[1] > 0:
            return avatar
        return None
    
    def get_track_color(self, track_id):
        """根据track_id生成固定颜色"""
        colors = [
            (0, 255, 0), (255, 0, 0), (0, 0, 255),
            (255, 255, 0), (255, 0, 255), (0, 255, 255),
            (128, 0, 0), (0, 128, 0), (0, 0, 128),
            (128, 128, 0), (128, 0, 128), (0, 128, 128),
            (255, 128, 0), (255, 0, 128), (128, 255, 0)
        ]
        return colors[track_id % len(colors)]
    
    def draw_trajectories(self, frame):
        """在画面上绘制所有轨迹"""
        if not self.show_trajectory:
            return frame
        
        for track_id, points in self.trajectories.items():
            if len(points) < 2:
                continue
            
            color = self.get_track_color(track_id)
            
            # 绘制轨迹线
            for i in range(1, len(points)):
                pt1 = points[i - 1]
                pt2 = points[i]
                # 计算线条透明度（越新的点越亮）
                alpha = i / len(points)
                line_thickness = max(1, int(3 * alpha))
                cv2.line(frame, pt1, pt2, color, line_thickness)
            
            # 绘制轨迹点
            for i, pt in enumerate(points):
                alpha = i / len(points)
                radius = max(2, int(5 * alpha))
                cv2.circle(frame, pt, radius, color, -1)
        
        return frame
    
    def update_trajectory(self, track_id, x_center, y_center):
        """更新轨迹点"""
        if track_id not in self.trajectories:
            self.trajectories[track_id] = []
        
        # 添加新的中心点
        self.trajectories[track_id].append((x_center, y_center))
        
        # 限制轨迹长度
        if len(self.trajectories[track_id]) > self.trajectory_length:
            self.trajectories[track_id].pop(0)
        
    def stop(self):
        self.is_running = False


class CameraThread(QThread):
    """摄像头实时检测线程 - 高性能低延迟"""
    frame_ready = pyqtSignal(object, dict)   # 处理后的帧, 统计信息
    violation_detected = pyqtSignal(dict)    # 检测到违规信号（包含违规信息）
    error_occurred = pyqtSignal(str)         # 错误信息
    camera_status = pyqtSignal(str)          # 摄像头状态信号
    
    def __init__(self, model_path, camera_id=0, conf_threshold=0.25, show_all=True, 
                 voice_announcer=None, process_every_n_frames=2, show_trajectory=True, trajectory_length=50):
        super().__init__()
        self.model_path = model_path
        self.camera_id = camera_id
        self.conf_threshold = conf_threshold
        self.show_all = show_all
        self.voice_announcer = voice_announcer
        self.process_every_n_frames = process_every_n_frames  # 每N帧处理一次
        self.is_running = True
        self.model = None
        self.frame_count = 0
        self.last_results = None
        self.tracked_persons = {}
        self.violation_person_ids = set()
        self.temp_dir = None  # 临时目录用于保存违规截图
        self.show_trajectory = show_trajectory  # 是否显示轨迹
        self.trajectory_length = trajectory_length  # 轨迹历史点数量
        self.trajectories = {}  # 存储轨迹: {track_id: [(x,y), (x,y), ...]}
        
    def run(self):
        try:
            # 创建临时目录保存违规截图
            self.temp_dir = os.path.join(EXPORT_DIR, f"camera_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
            os.makedirs(self.temp_dir, exist_ok=True)
            
            # 加载模型（只加载一次）
            self.camera_status.emit("正在加载模型...")
            self.model = YOLO(self.model_path, verbose=False)
            
            # 打开摄像头
            self.camera_status.emit(f"正在打开摄像头 {self.camera_id}...")
            cap = cv2.VideoCapture(self.camera_id)
            
            if not cap.isOpened():
                self.error_occurred.emit(f"无法打开摄像头 {self.camera_id}")
                return
                
            # 设置摄像头参数以优化性能
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 30)
            
            self.camera_status.emit("摄像头已启动，开始检测...")
            
            # 重置语音播报冷却时间
            if self.voice_announcer:
                self.voice_announcer.reset_cooldown()
            
            # 清空已记录的违规ID（新的摄像头会话）
            self.violation_person_ids.clear()
            self.tracked_persons.clear()
            
            while self.is_running:
                ret, frame = cap.read()
                if not ret:
                    continue
                    
                self.frame_count += 1
                
                # 每N帧处理一次（性能优化）
                process_this_frame = self.frame_count % self.process_every_n_frames == 0
                
                if process_this_frame:
                    # 执行检测和跟踪
                    results = self.model.track(
                        source=frame, 
                        imgsz=320,  # 降低分辨率以提高速度
                        conf=self.conf_threshold, 
                        verbose=False, 
                        persist=True
                    )
                    self.last_results = results[0] if results else None
                
                # 绘制结果
                if self.last_results is not None:
                    annotated_frame, stats = self.draw_results_realtime(
                        self.last_results, frame, show_all=self.show_all
                    )
                else:
                    annotated_frame = frame
                    stats = {'total': 0, 'with_helmet': 0, 'without_helmet': 0}
                
                # 发送帧更新
                self.frame_ready.emit(annotated_frame, stats)
                
            cap.release()
            self.camera_status.emit("摄像头已停止")
            
        except Exception as e:
            self.error_occurred.emit(f"摄像头检测错误: {str(e)}")
            
    def draw_results_realtime(self, result, frame, show_all=True):
        """实时绘制结果（简化版，追求速度）"""
        annotated_frame = frame.copy()
        original_frame = frame.copy()
        
        stats = {'total': 0, 'with_helmet': 0, 'without_helmet': 0}
        
        if result.boxes is None or len(result.boxes) == 0:
            # 即使没有检测到，也绘制已有的轨迹
            annotated_frame = self.draw_trajectories(annotated_frame)
            return annotated_frame, stats
            
        has_tracking = hasattr(result.boxes, 'id') and result.boxes.id is not None
        
        for i, box in enumerate(result.boxes):
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            
            # 计算中心点用于轨迹
            x_center = (x1 + x2) // 2
            y_center = (y1 + y2) // 2
            
            # 获取跟踪ID
            track_id = int(result.boxes.id[i]) if has_tracking and i < len(result.boxes.id) else i
            
            # 更新轨迹（始终更新，即使不显示检测框）
            self.update_trajectory(track_id, x_center, y_center)
            
            # 更新跟踪信息
            if track_id not in self.tracked_persons:
                self.tracked_persons[track_id] = {'has_helmet': False}
            
            stats['total'] += 1
            
            # 决定是否绘制这个检测
            should_draw = True
            
            if cls_id == 0:  # 戴头盔
                stats['with_helmet'] += 1
                self.tracked_persons[track_id]['has_helmet'] = True
                color = (0, 255, 0)
                label = f'Helmet ID:{track_id} {conf:.2f}'
                
                if not show_all:
                    should_draw = False
            else:  # 未戴头盔
                stats['without_helmet'] += 1
                color = (0, 0, 255)
                label = f'No Helmet ID:{track_id} {conf:.2f}'
                
                # 触发语音播报并保存违规截图（新ID）
                if track_id not in self.violation_person_ids:
                    self.violation_person_ids.add(track_id)
                    
                    # 保存违规截图
                    violation_image = self.save_violation_image(
                        original_frame, x1, y1, x2, y2, track_id, conf
                    )
                    
                    # 触发语音播报
                    if self.voice_announcer and self.voice_announcer.is_enabled():
                        self.voice_announcer.announce_violation()
                    
                    # 发送违规信号（包含违规信息）
                    self.violation_detected.emit(violation_image)
            
            # 如果需要绘制，才绘制边界框和中心点
            if should_draw:
                # 绘制边界框
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(annotated_frame, label, (x1, y1 - 5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)

                # 绘制当前中心点
                track_color = self.get_track_color(track_id)
                cv2.circle(annotated_frame, (x_center, y_center), 6, track_color, -1)
        
        # 绘制所有轨迹
        annotated_frame = self.draw_trajectories(annotated_frame)
        
        # 注：不清理 violation_person_ids，确保每个ID只记录一次
        # 这样即使人员离开画面后重新进入，也不会重复添加到列表
        
        return annotated_frame, stats
        
    def save_violation_image(self, frame, x1, y1, x2, y2, track_id, conf):
        """保存违规截图"""
        try:
            # 提取头像区域（带边距）
            h, w = frame.shape[:2]
            box_width = x2 - x1
            box_height = y2 - y1
            margin_x = max(20, int(box_width * 0.3))
            margin_y = max(20, int(box_height * 0.3))
            
            x1_crop = max(0, x1 - margin_x)
            y1_crop = max(0, y1 - margin_y)
            x2_crop = min(w, x2 + margin_x)
            y2_crop = min(h, y2 + margin_y)
            
            avatar = frame[y1_crop:y2_crop, x1_crop:x2_crop]
            
            if avatar.shape[0] > 0 and avatar.shape[1] > 0:
                # 保存图片
                timestamp = datetime.now().strftime('%H%M%S')
                filename = f"违规ID_{track_id}_{timestamp}.jpg"
                filepath = os.path.join(self.temp_dir, filename)
                cv2.imwrite(filepath, avatar)
                
                return {
                    'filename': filename,
                    'path': filepath,
                    'confidence': conf,
                    'person_id': track_id
                }
        except Exception as e:
            print(f"保存违规截图失败: {e}")
        
        return None
    
    def get_track_color(self, track_id):
        """根据track_id生成固定颜色"""
        colors = [
            (0, 255, 0), (255, 0, 0), (0, 0, 255),
            (255, 255, 0), (255, 0, 255), (0, 255, 255),
            (128, 0, 0), (0, 128, 0), (0, 0, 128),
            (128, 128, 0), (128, 0, 128), (0, 128, 128),
            (255, 128, 0), (255, 0, 128), (128, 255, 0)
        ]
        return colors[track_id % len(colors)]
    
    def draw_trajectories(self, frame):
        """在画面上绘制所有轨迹"""
        if not self.show_trajectory:
            return frame
        
        for track_id, points in self.trajectories.items():
            if len(points) < 2:
                continue
            
            color = self.get_track_color(track_id)
            
            # 绘制轨迹线
            for i in range(1, len(points)):
                pt1 = points[i - 1]
                pt2 = points[i]
                alpha = i / len(points)
                line_thickness = max(1, int(3 * alpha))
                cv2.line(frame, pt1, pt2, color, line_thickness)
            
            # 绘制轨迹点
            for i, pt in enumerate(points):
                alpha = i / len(points)
                radius = max(2, int(5 * alpha))
                cv2.circle(frame, pt, radius, color, -1)
        
        return frame
    
    def update_trajectory(self, track_id, x_center, y_center):
        """更新轨迹点"""
        if track_id not in self.trajectories:
            self.trajectories[track_id] = []
        
        self.trajectories[track_id].append((x_center, y_center))
        
        if len(self.trajectories[track_id]) > self.trajectory_length:
            self.trajectories[track_id].pop(0)
    
    def clear_trajectories(self):
        """清除所有轨迹"""
        self.trajectories = {}
        
    def stop(self):
        self.is_running = False


class StatisticsManager:
    """统计管理器 - 负责数据统计与报表生成"""
    DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "detection_data.json")
    
    def __init__(self):
        self.detection_records = []  # 检测记录列表
        self.hourly_stats = defaultdict(lambda: {'total': 0, 'violations': 0})  # 小时统计
        self.daily_stats = defaultdict(lambda: {'total': 0, 'violations': 0})  # 日统计
        self.person_violation_count = Counter()  # 人员违规次数统计
        self.alert_count = 0  # 告警次数统计
        self.violation_images_paths = []  # 违规截图路径列表
        self.person_trajectories = {}  # 人员轨迹数据: {person_id: [{'x': x, 'y': y, 'timestamp': ts, 'frame': frame}, ...]}
        
        # 加载本地数据
        self.load_data()
        
    def load_data(self):
        """从本地文件加载数据"""
        if os.path.exists(self.DATA_FILE):
            try:
                with open(self.DATA_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                # 恢复检测记录
                for record in data.get('detection_records', []):
                    record['timestamp'] = datetime.fromisoformat(record['timestamp'])
                    self.detection_records.append(record)
                    
                # 恢复统计数据
                for hour_key, stats in data.get('hourly_stats', {}).items():
                    self.hourly_stats[hour_key] = stats
                    
                for date_key, stats in data.get('daily_stats', {}).items():
                    self.daily_stats[date_key] = stats
                    
                # 恢复其他数据
                self.alert_count = data.get('alert_count', 0)
                self.violation_images_paths = data.get('violation_images_paths', [])
                self.person_trajectories = data.get('person_trajectories', {})
                
                print(f"[数据统计] 已加载 {len(self.detection_records)} 条历史记录")
            except Exception as e:
                print(f"[数据统计] 加载数据失败: {e}")
                
    def save_data(self):
        """保存数据到本地文件"""
        try:
            data = {
                'detection_records': [
                    {
                        'timestamp': record['timestamp'].isoformat(),
                        'date': record['date'],
                        'hour': record['hour'],
                        'media_type': record['media_type'],
                        'file_path': record['file_path'],
                        'total': record['total'],
                        'with_helmet': record['with_helmet'],
                        'without_helmet': record['without_helmet'],
                        'compliance_rate': record['compliance_rate']
                    }
                    for record in self.detection_records
                ],
                'hourly_stats': dict(self.hourly_stats),
                'daily_stats': dict(self.daily_stats),
                'alert_count': self.alert_count,
                'violation_images_paths': self.violation_images_paths,
                'person_trajectories': self.person_trajectories
            }
            
            with open(self.DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                
            print(f"[数据统计] 已保存 {len(self.detection_records)} 条记录")
        except Exception as e:
            print(f"[数据统计] 保存数据失败: {e}")
            
    def clear_all_data(self):
        """清除所有数据"""
        self.detection_records.clear()
        self.hourly_stats.clear()
        self.daily_stats.clear()
        self.person_violation_count.clear()
        self.alert_count = 0
        self.violation_images_paths.clear()
        self.person_trajectories.clear()
        
        # 删除本地文件
        if os.path.exists(self.DATA_FILE):
            try:
                os.remove(self.DATA_FILE)
            except Exception as e:
                print(f"[数据统计] 删除数据文件失败: {e}")
                
        print("[数据统计] 所有数据已清除")
        
    def add_detection_record(self, stats, media_type, file_path, violation_positions=None, violation_images=None, trajectories=None):
        """添加检测记录"""
        record = {
            'timestamp': datetime.now(),
            'date': datetime.now().strftime('%Y-%m-%d'),
            'hour': datetime.now().hour,
            'media_type': media_type,
            'file_path': file_path,
            'total': stats.get('total', 0),
            'with_helmet': stats.get('with_helmet', 0),
            'without_helmet': stats.get('without_helmet', 0),
            'compliance_rate': (stats.get('with_helmet', 0) / stats.get('total', 1) * 100) if stats.get('total', 0) > 0 else 0
        }
        self.detection_records.append(record)
        
        # 更新小时统计
        hour_key = record['date'] + f" {record['hour']:02d}:00"
        self.hourly_stats[hour_key]['total'] += record['total']
        self.hourly_stats[hour_key]['violations'] += record['without_helmet']
        
        # 更新日统计
        self.daily_stats[record['date']]['total'] += record['total']
        self.daily_stats[record['date']]['violations'] += record['without_helmet']
        
        # 记录违规截图路径
        if violation_images:
            for img_info in violation_images:
                if 'path' in img_info and os.path.exists(img_info['path']):
                    self.violation_images_paths.append({
                        'path': img_info['path'],
                        'person_id': img_info.get('person_id', 'N/A'),
                        'confidence': img_info.get('confidence', 0),
                        'timestamp': record['timestamp'].isoformat()
                    })
        
        # 保存人员轨迹
        if trajectories:
            session_id = record['timestamp'].isoformat()
            for person_id, points in trajectories.items():
                traj_key = f"{session_id}_{person_id}"
                self.person_trajectories[traj_key] = {
                    'person_id': person_id,
                    'session_time': session_id,
                    'points': points,
                    'media_type': media_type,
                    'file_path': file_path
                }
        
        # 保存到本地
        self.save_data()
    
    def get_summary_stats(self, days=7):
        """获取汇总统计"""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        total_detections = 0
        total_violations = 0
        total_people = 0
        
        for record in self.detection_records:
            if start_date <= record['timestamp'] <= end_date:
                total_detections += 1
                total_violations += record['without_helmet']
                total_people += record['total']
        
        return {
            'total_detections': total_detections,
            'total_violations': total_violations,
            'total_people': total_people,
            'violation_rate': (total_violations / total_people * 100) if total_people > 0 else 0,
            'compliance_rate': ((total_people - total_violations) / total_people * 100) if total_people > 0 else 0
        }
    
    def get_hourly_distribution(self, date=None):
        """获取小时分布"""
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')
        
        hours = list(range(24))
        violations = [0] * 24
        totals = [0] * 24
        
        for hour in hours:
            hour_key = f"{date} {hour:02d}:00"
            if hour_key in self.hourly_stats:
                violations[hour] = self.hourly_stats[hour_key]['violations']
                totals[hour] = self.hourly_stats[hour_key]['total']
        
        return hours, violations, totals
    
    def get_daily_distribution(self, days=7):
        """获取日分布"""
        dates = []
        violations = []
        totals = []
        
        for i in range(days - 1, -1, -1):
            date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
            dates.append(date)
            violations.append(self.daily_stats[date]['violations'])
            totals.append(self.daily_stats[date]['total'])
        
        return dates, violations, totals
    
    def export_to_excel(self, filepath, report_type="完整综合报表"):
        """导出统计报表到Excel - 支持多种报表类型"""
        if not EXCEL_ENABLED:
            return False
        
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            
            wb = Workbook()
            
            # 根据报表类型创建不同的工作表
            if report_type == "汇总统计报表" or report_type == "完整综合报表":
                # 汇总表
                ws1 = wb.active
                ws1.title = "检测汇总"
                
                # 标题
                ws1['A1'] = "安全头盔检测统计报表"
                ws1['A1'].font = Font(size=16, bold=True)
                ws1.merge_cells('A1:F1')
                ws1['A1'].alignment = Alignment(horizontal='center')
                
                # 汇总数据
                summary = self.get_summary_stats()
                ws1['A3'] = "统计项目"
                ws1['B3'] = "数值"
                ws1['A3'].font = Font(bold=True)
                ws1['B3'].font = Font(bold=True)
                
                ws1['A4'] = "总检测次数"
                ws1['B4'] = summary['total_detections']
                ws1['A5'] = "总人数"
                ws1['B5'] = summary['total_people']
                ws1['A6'] = "违规次数"
                ws1['B6'] = summary['total_violations']
                ws1['A7'] = "佩戴率"
                ws1['B7'] = f"{summary['compliance_rate']:.1f}%"
                ws1['A8'] = "违规率"
                ws1['B8'] = f"{summary['violation_rate']:.1f}%"
            
            if report_type == "检测记录报表" or report_type == "完整综合报表":
                # 详细记录表
                ws2 = wb.create_sheet("检测记录") if report_type == "完整综合报表" else wb.active
                if report_type == "检测记录报表":
                    ws2.title = "检测记录"
                    
                headers = ['序号', '时间', '类型', '总人数', '戴头盔', '未戴头盔', '佩戴率', '文件路径']
                for col, header in enumerate(headers, 1):
                    cell = ws2.cell(row=1, column=col, value=header)
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
                    cell.font = Font(bold=True, color="FFFFFF")
                
                for idx, record in enumerate(self.detection_records, 1):
                    ws2.cell(row=idx+1, column=1, value=idx)
                    ws2.cell(row=idx+1, column=2, value=record['timestamp'].strftime('%Y-%m-%d %H:%M:%S'))
                    ws2.cell(row=idx+1, column=3, value=record['media_type'])
                    ws2.cell(row=idx+1, column=4, value=record['total'])
                    ws2.cell(row=idx+1, column=5, value=record['with_helmet'])
                    ws2.cell(row=idx+1, column=6, value=record['without_helmet'])
                    ws2.cell(row=idx+1, column=7, value=f"{record['compliance_rate']:.1f}%")
                    ws2.cell(row=idx+1, column=8, value=record['file_path'])
            
            if report_type == "违规分析报表" or report_type == "完整综合报表":
                # 违规分析表
                ws3 = wb.create_sheet("违规分析") if report_type == "完整综合报表" else wb.active
                if report_type == "违规分析报表":
                    ws3.title = "违规分析"
                    
                ws3['A1'] = "违规类型"
                ws3['B1'] = "数量"
                ws3['C1'] = "占比"
                for col in range(1, 4):
                    cell = ws3.cell(row=1, column=col)
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
                    cell.font = Font(bold=True, color="FFFFFF")
                    
                summary = self.get_summary_stats()
                total_people = summary['total_people']
                violations = summary['total_violations']
                compliance = total_people - violations
                
                ws3['A2'] = "佩戴头盔"
                ws3['B2'] = compliance
                ws3['C2'] = f"{(compliance/total_people*100 if total_people > 0 else 0):.1f}%"
                
                ws3['A3'] = "未佩戴头盔"
                ws3['B3'] = violations
                ws3['C3'] = f"{(violations/total_people*100 if total_people > 0 else 0):.1f}%"
                
                # 违规截图列表
                ws3['A5'] = "违规截图记录"
                ws3['A5'].font = Font(bold=True, size=12)
                ws3.merge_cells('A5:D5')
                
                ws3['A6'] = "时间"
                ws3['B6'] = "人员ID"
                ws3['C6'] = "置信度"
                ws3['D6'] = "截图路径"
                for col in range(1, 5):
                    cell = ws3.cell(row=6, column=col)
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
                    cell.font = Font(bold=True, color="FFFFFF")
                    
                for idx, img_info in enumerate(self.violation_images_paths, 7):
                    ws3.cell(row=idx, column=1, value=img_info.get('timestamp', ''))
                    ws3.cell(row=idx, column=2, value=img_info.get('person_id', 'N/A'))
                    ws3.cell(row=idx, column=3, value=f"{img_info.get('confidence', 0):.2f}")
                    ws3.cell(row=idx, column=4, value=img_info.get('path', ''))
            
            if report_type == "时间分布报表" or report_type == "完整综合报表":
                # 日统计表
                ws4 = wb.create_sheet("日统计") if report_type == "完整综合报表" else wb.active
                if report_type == "时间分布报表":
                    ws4.title = "时间分布"
                    
                ws4['A1'] = "日期"
                ws4['B1'] = "总人数"
                ws4['C1'] = "违规数"
                ws4['D1'] = "违规率"
                for col in range(1, 5):
                    cell = ws4.cell(row=1, column=col)
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
                    cell.font = Font(bold=True, color="FFFFFF")
                
                dates, violations, totals = self.get_daily_distribution(30)
                for idx, (date, viol, total) in enumerate(zip(dates, violations, totals), 2):
                    ws4.cell(row=idx, column=1, value=date)
                    ws4.cell(row=idx, column=2, value=total)
                    ws4.cell(row=idx, column=3, value=viol)
                    rate = (viol / total * 100) if total > 0 else 0
                    ws4.cell(row=idx, column=4, value=f"{rate:.1f}%")
                    
                # 小时统计表
                ws5 = wb.create_sheet("小时统计") if report_type == "完整综合报表" else wb.create_sheet("小时统计")
                ws5['A1'] = "小时"
                ws5['B1'] = "总人数"
                ws5['C1'] = "违规数"
                ws5['D1'] = "违规率"
                for col in range(1, 5):
                    cell = ws5.cell(row=1, column=col)
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
                    cell.font = Font(bold=True, color="FFFFFF")
                    
                hours, violations, totals = self.get_hourly_distribution()
                for idx, (hour, viol, total) in enumerate(zip(hours, violations, totals), 2):
                    ws5.cell(row=idx, column=1, value=f"{hour:02d}:00")
                    ws5.cell(row=idx, column=2, value=total)
                    ws5.cell(row=idx, column=3, value=viol)
                    rate = (viol / total * 100) if total > 0 else 0
                    ws5.cell(row=idx, column=4, value=f"{rate:.1f}%")
            
            if report_type == "告警统计报表" or report_type == "完整综合报表":
                # 告警统计表
                ws6 = wb.create_sheet("告警统计") if report_type == "完整综合报表" else wb.active
                if report_type == "告警统计报表":
                    ws6.title = "告警统计"
                    
                ws6['A1'] = "告警统计报表"
                ws6['A1'].font = Font(size=16, bold=True)
                ws6.merge_cells('A1:D1')
                ws6['A1'].alignment = Alignment(horizontal='center')
                
                ws6['A3'] = "统计项目"
                ws6['B3'] = "数值"
                ws6['A3'].font = Font(bold=True)
                ws6['B3'].font = Font(bold=True)
                
                ws6['A4'] = "总检测次数"
                ws6['B4'] = len(self.detection_records)
                ws6['A5'] = "总违规次数"
                ws6['B5'] = sum(r['without_helmet'] for r in self.detection_records)
                ws6['A6'] = "语音播报次数"
                ws6['B6'] = self.alert_count
            
            wb.save(filepath)
            return True
        except Exception as e:
            print(f"导出Excel失败: {e}")
            return False


class ZoomableImageDialog(QDialog):
    """可缩放图片查看对话框 - 支持滚轮缩放和拖拽平移"""
    def __init__(self, pixmap, title="查看图片", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(800, 600)
        self.resize(1200, 800)

        self.original_pixmap = pixmap
        self.scale_factor = 1.0
        self.min_scale = 0.1
        self.max_scale = 10.0
        self.dragging = False
        self.last_mouse_pos = QPoint()
        self.scroll_offset = QPoint(0, 0)

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)

        # 工具栏
        toolbar = QHBoxLayout()

        self.btn_zoom_in = QPushButton("放大 (+)")
        self.btn_zoom_in.clicked.connect(self.zoom_in)
        toolbar.addWidget(self.btn_zoom_in)

        self.btn_zoom_out = QPushButton("缩小 (-)")
        self.btn_zoom_out.clicked.connect(self.zoom_out)
        toolbar.addWidget(self.btn_zoom_out)

        self.btn_fit = QPushButton("适应窗口")
        self.btn_fit.clicked.connect(self.fit_to_window)
        toolbar.addWidget(self.btn_fit)

        self.btn_original = QPushButton("原始大小")
        self.btn_original.clicked.connect(self.original_size)
        toolbar.addWidget(self.btn_original)

        self.scale_label = QLabel("100%")
        self.scale_label.setStyleSheet("font-weight: bold; min-width: 50px;")
        toolbar.addStretch()
        toolbar.addWidget(self.scale_label)

        layout.addLayout(toolbar)

        # 图片显示标签
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("background-color: #222;")
        self.image_label.setMinimumSize(400, 300)
        layout.addWidget(self.image_label, 1)

        # 提示标签
        hint_label = QLabel("提示: 滚轮缩放 | 拖拽平移 | 双击适应窗口")
        hint_label.setAlignment(Qt.AlignCenter)
        hint_label.setStyleSheet("color: #666; font-size: 10px; padding: 2px;")
        layout.addWidget(hint_label)

        self.setLayout(layout)

        # 初始显示
        self.fit_to_window()

    def update_image(self):
        if self.original_pixmap.isNull():
            return

        scaled_pixmap = self.original_pixmap.scaled(
            int(self.original_pixmap.width() * self.scale_factor),
            int(self.original_pixmap.height() * self.scale_factor),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )

        # 创建显示用的 pixmap，考虑滚动偏移
        display_pixmap = QPixmap(self.image_label.size())
        display_pixmap.fill(QColor(34, 34, 34))

        painter = QPainter(display_pixmap)
        x = (self.image_label.width() - scaled_pixmap.width()) // 2 + self.scroll_offset.x()
        y = (self.image_label.height() - scaled_pixmap.height()) // 2 + self.scroll_offset.y()
        painter.drawPixmap(x, y, scaled_pixmap)
        painter.end()

        self.image_label.setPixmap(display_pixmap)
        self.scale_label.setText(f"{int(self.scale_factor * 100)}%")

    def zoom_in(self):
        self.scale_factor = min(self.scale_factor * 1.25, self.max_scale)
        self.update_image()

    def zoom_out(self):
        self.scale_factor = max(self.scale_factor / 1.25, self.min_scale)
        self.update_image()

    def fit_to_window(self):
        if self.original_pixmap.isNull():
            return
        label_w = self.image_label.width()
        label_h = self.image_label.height()
        img_w = self.original_pixmap.width()
        img_h = self.original_pixmap.height()
        self.scale_factor = min(label_w / img_w, label_h / img_h) * 0.95
        self.scroll_offset = QPoint(0, 0)
        self.update_image()

    def original_size(self):
        self.scale_factor = 1.0
        self.scroll_offset = QPoint(0, 0)
        self.update_image()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.scale_factor = min(self.scale_factor * 1.15, self.max_scale)
        else:
            self.scale_factor = max(self.scale_factor / 1.15, self.min_scale)
        self.update_image()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.last_mouse_pos = event.pos()

    def mouseMoveEvent(self, event):
        if self.dragging:
            delta = event.pos() - self.last_mouse_pos
            self.scroll_offset += delta
            self.last_mouse_pos = event.pos()
            self.update_image()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = False

    def mouseDoubleClickEvent(self, event):
        self.fit_to_window()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_image()


class ChartWidget(QWidget):
    """图表绘制控件 - 支持折线图、饼图、柱状图"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.chart_type = 'line'  # line, pie, bar
        self.data = None
        self.labels = None
        self.title = ""
        self.setMinimumSize(600, 400)
        
    def set_chart_data(self, chart_type, data, labels=None, title=""):
        self.chart_type = chart_type
        self.data = data
        self.labels = labels or []
        self.title = title
        self.update()
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        width = self.width()
        height = self.height()
        
        # 绘制背景
        painter.fillRect(0, 0, width, height, QColor(250, 250, 250))
        
        if self.data is None or not self.data:
            painter.setPen(QPen(Qt.gray))
            painter.setFont(QFont("微软雅黑", 14, QFont.Bold))
            painter.drawText(0, height // 2, width, 30, Qt.AlignCenter, "暂无数据")
            return
        
        # 绘制标题
        painter.setPen(QPen(Qt.black))
        painter.setFont(QFont("微软雅黑", 14, QFont.Bold))
        painter.drawText(0, 10, width, 30, Qt.AlignCenter, self.title)
        
        if self.chart_type == 'line':
            self.draw_line_chart(painter, width, height)
        elif self.chart_type == 'pie':
            self.draw_pie_chart(painter, width, height)
        elif self.chart_type == 'bar':
            self.draw_bar_chart(painter, width, height)
        
        painter.end()
    
    def draw_line_chart(self, painter, width, height):
        """绘制折线图"""
        if not self.data or len(self.data) < 2:
            return
            
        margin = 80
        chart_w = width - 2 * margin
        chart_h = height - 2 * margin - 40
        
        # 计算数据范围
        max_val = max(self.data) if max(self.data) > 0 else 1
        min_val = min(self.data) if min(self.data) < max_val else 0
        
        # 绘制坐标轴
        painter.setPen(QPen(Qt.black, 2))
        painter.drawLine(margin, margin + 20, margin, height - margin)
        painter.drawLine(margin, height - margin, width - margin, height - margin)
        
        # 绘制Y轴刻度
        painter.setFont(QFont("微软雅黑", 10))
        for i in range(6):
            y = height - margin - (i * chart_h / 5)
            val = min_val + (max_val - min_val) * i / 5
            painter.drawText(5, int(y) - 10, margin - 15, 20, Qt.AlignRight | Qt.AlignVCenter, str(int(val)))
            painter.drawLine(margin - 5, int(y), margin, int(y))
        
        # 绘制X轴标签
        if self.labels:
            step = max(1, len(self.labels) // 8)
            for i in range(0, len(self.labels), step):
                x = margin + (i / max(1, len(self.data) - 1)) * chart_w
                painter.drawText(int(x) - 30, height - margin + 15, 60, 25, Qt.AlignCenter, str(self.labels[i]))
        
        # 绘制折线
        if len(self.data) > 1:
            painter.setPen(QPen(QColor(33, 150, 243), 2))
            for i in range(len(self.data) - 1):
                x1 = margin + (i / max(1, len(self.data) - 1)) * chart_w
                y1 = height - margin - ((self.data[i] - min_val) / max(1, max_val - min_val)) * chart_h
                x2 = margin + ((i + 1) / max(1, len(self.data) - 1)) * chart_w
                y2 = height - margin - ((self.data[i + 1] - min_val) / max(1, max_val - min_val)) * chart_h
                painter.drawLine(int(x1), int(y1), int(x2), int(y2))
            
            # 绘制数据点
            painter.setBrush(QBrush(QColor(33, 150, 243)))
            for i in range(len(self.data)):
                x = margin + (i / max(1, len(self.data) - 1)) * chart_w
                y = height - margin - ((self.data[i] - min_val) / max(1, max_val - min_val)) * chart_h
                painter.drawEllipse(int(x) - 4, int(y) - 4, 8, 8)
    
    def draw_pie_chart(self, painter, width, height):
        """绘制饼图"""
        if not self.data or sum(self.data) == 0:
            return
            
        center_x = width // 2
        center_y = height // 2 + 20
        radius = min(width, height) // 3 - 20
        
        colors = [QColor(76, 175, 80), QColor(244, 67, 54), QColor(33, 150, 243), 
                  QColor(255, 152, 0), QColor(156, 39, 176), QColor(0, 188, 212)]
        
        total = sum(self.data)
        start_angle = 0
        
        # 绘制图例区域
        legend_x = 20
        legend_y = 60
        
        for i, value in enumerate(self.data):
            angle = int((value / total) * 360 * 16)  # Qt使用1/16度
            color = colors[i % len(colors)]
            painter.setBrush(QBrush(color))
            painter.setPen(QPen(Qt.white, 2))
            painter.drawPie(center_x - radius, center_y - radius, radius * 2, radius * 2, start_angle, angle)
            
            # 绘制图例
            painter.setBrush(QBrush(color))
            painter.drawRect(legend_x, legend_y + i * 25, 15, 15)
            painter.setPen(QPen(Qt.black))
            painter.setFont(QFont("微软雅黑", 10))
            label_text = f"{self.labels[i] if i < len(self.labels) else f'项{i+1}'}: {value} ({value/total*100:.1f}%)"
            painter.drawText(legend_x + 20, legend_y + i * 25, 250, 20, Qt.AlignLeft | Qt.AlignVCenter, label_text)
            
            start_angle += angle
    
    def draw_bar_chart(self, painter, width, height):
        """绘制柱状图"""
        if not self.data:
            return
            
        margin = 80
        chart_w = width - 2 * margin
        chart_h = height - 2 * margin - 40
        
        max_val = max(self.data) if max(self.data) > 0 else 1
        bar_width = chart_w / len(self.data) * 0.8
        bar_spacing = chart_w / len(self.data) * 0.2
        
        colors = [QColor(33, 150, 243), QColor(244, 67, 54), QColor(76, 175, 80)]
        
        # 绘制坐标轴
        painter.setPen(QPen(Qt.black, 2))
        painter.drawLine(margin, margin + 20, margin, height - margin)
        painter.drawLine(margin, height - margin, width - margin, height - margin)
        
        # 绘制Y轴刻度
        painter.setFont(QFont("微软雅黑", 10))
        for i in range(6):
            y = height - margin - (i * chart_h / 5)
            val = max_val * i / 5
            painter.drawText(5, int(y) - 10, margin - 15, 20, Qt.AlignRight | Qt.AlignVCenter, str(int(val)))
            painter.drawLine(margin - 5, int(y), margin, int(y))
        
        # 绘制柱状图
        for i, value in enumerate(self.data):
            x = margin + i * (bar_width + bar_spacing) + bar_spacing / 2
            bar_h = (value / max_val) * chart_h
            y = height - margin - bar_h
            
            color = colors[i % len(colors)]
            painter.setBrush(QBrush(color))
            painter.setPen(QPen(Qt.white, 1))
            painter.drawRect(int(x), int(y), int(bar_width), int(bar_h))
            
            # 绘制数值标签
            painter.setPen(QPen(Qt.black))
            painter.setFont(QFont("微软雅黑", 10))
            painter.drawText(int(x), int(y) - 20, int(bar_width), 20, Qt.AlignCenter, str(value))
            
            # 绘制X轴标签
            if self.labels and i < len(self.labels):
                painter.drawText(int(x) - 10, height - margin + 15, int(bar_width) + 20, 25, Qt.AlignCenter, str(self.labels[i]))


class GalleryWidget(QWidget):
    """违规截图画廊控件"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.violation_images = []
        self.init_ui()
        
    def init_ui(self):
        self.layout = QVBoxLayout()
        
        # 创建滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        
        self.grid_widget = QWidget()
        self.grid_layout = QGridLayout(self.grid_widget)
        self.grid_layout.setSpacing(10)
        
        scroll.setWidget(self.grid_widget)
        self.layout.addWidget(scroll)
        self.setLayout(self.layout)
    
    def set_images(self, violation_images):
        """设置违规截图列表"""
        self.violation_images = violation_images
        self.refresh_gallery()
    
    def refresh_gallery(self):
        """刷新画廊显示"""
        # 清除旧的内容
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        if not self.violation_images:
            label = QLabel("暂无违规截图")
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet("font-size: 16px; color: #999;")
            self.grid_layout.addWidget(label, 0, 0)
            return
        
        # 每行显示4个截图
        cols = 4
        for idx, img_info in enumerate(self.violation_images):
            row = idx // cols
            col = idx % cols
            
            # 创建图片容器
            container = QGroupBox(f"违规 {idx + 1}")
            container_layout = QVBoxLayout()
            
            # 加载图片
            img_label = QLabel()
            if os.path.exists(img_info['path']):
                pixmap = QPixmap(img_info['path'])
                scaled = pixmap.scaled(200, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                img_label.setPixmap(scaled)
            else:
                img_label.setText("图片不存在")
                img_label.setAlignment(Qt.AlignCenter)
            
            img_label.setFixedSize(200, 150)
            img_label.setStyleSheet("border: 1px solid #ddd;")
            container_layout.addWidget(img_label)
            
            # 添加信息标签
            info_label = QLabel(f"ID: {img_info.get('person_id', 'N/A')}\n置信度: {img_info.get('confidence', 0):.2f}")
            info_label.setAlignment(Qt.AlignCenter)
            info_label.setStyleSheet("font-size: 10px; color: #666;")
            container_layout.addWidget(info_label)
            
            container.setLayout(container_layout)
            self.grid_layout.addWidget(container, row, col)


class StatisticsDialog(QDialog):
    """统计报表对话框"""
    def __init__(self, stats_manager, parent=None):
        super().__init__(parent)
        self.stats_manager = stats_manager
        self.setWindowTitle("数据统计与报表")
        self.setMinimumSize(1500, 1200)
        self.resize(1500, 1200)
        self.init_ui()
        self.refresh_data()
        
    def init_ui(self):
        layout = QVBoxLayout()
        
        # 创建标签页
        tab_widget = QTabWidget()
        
        # 汇总统计页
        summary_tab = self.create_summary_tab()
        tab_widget.addTab(summary_tab, "📊 汇总统计")
        
        # 趋势分析页
        trend_tab = self.create_trend_tab()
        tab_widget.addTab(trend_tab, "📈 趋势分析")
        
        # 违规分析页
        violation_tab = self.create_violation_tab()
        tab_widget.addTab(violation_tab, "🥧 违规分析")
        
        # 柱状图对比页
        bar_tab = self.create_bar_tab()
        tab_widget.addTab(bar_tab, "📊 柱状对比")
        
        # 实时仪表盘页
        dashboard_tab = self.create_dashboard_tab()
        tab_widget.addTab(dashboard_tab, "🎯 实时仪表盘")
        
        # 告警统计页
        alert_tab = self.create_alert_tab()
        tab_widget.addTab(alert_tab, "🔔 告警统计")
        
        # 违规截图画廊页
        gallery_tab = self.create_gallery_tab()
        tab_widget.addTab(gallery_tab, "� 违规截图")
        
        # 详细记录页
        records_tab = self.create_records_tab()
        tab_widget.addTab(records_tab, "📝 检测记录")
        
        layout.addWidget(tab_widget)
        
        # 导出按钮和清除按钮
        btn_layout = QHBoxLayout()
        
        self.btn_export_excel = QPushButton("📥 导出Excel报表")
        self.btn_export_excel.clicked.connect(self.export_excel)
        self.btn_export_excel.setEnabled(EXCEL_ENABLED)
        if not EXCEL_ENABLED:
            self.btn_export_excel.setToolTip("请先安装 openpyxl: pip install openpyxl")
        btn_layout.addWidget(self.btn_export_excel)
        
        # 一键清除数据按钮
        self.btn_clear_data = QPushButton("🗑️ 清除所有数据")
        self.btn_clear_data.setStyleSheet("background-color: #F44336; color: white; font-weight: bold;")
        self.btn_clear_data.clicked.connect(self.clear_all_data)
        btn_layout.addWidget(self.btn_clear_data)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)
        
    def create_summary_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # 统计卡片
        cards_layout = QGridLayout()
        
        self.card_total = self.create_stat_card("总检测次数", "0")
        self.card_people = self.create_stat_card("总人数", "0")
        self.card_violations = self.create_stat_card("违规次数", "0")
        self.card_rate = self.create_stat_card("佩戴率", "0%")
        
        cards_layout.addWidget(self.card_total, 0, 0)
        cards_layout.addWidget(self.card_people, 0, 1)
        cards_layout.addWidget(self.card_violations, 0, 2)
        cards_layout.addWidget(self.card_rate, 0, 3)
        
        layout.addLayout(cards_layout)
        
        # 时间范围选择
        range_layout = QHBoxLayout()
        range_layout.addWidget(QLabel("统计时间范围:"))
        self.range_combo = QComboBox()
        self.range_combo.addItems(["最近7天", "最近30天", "全部"])
        self.range_combo.currentIndexChanged.connect(self.refresh_data)
        range_layout.addWidget(self.range_combo)
        range_layout.addStretch()
        layout.addLayout(range_layout)
        
        layout.addStretch()
        widget.setLayout(layout)
        return widget
        
    def create_stat_card(self, title, value):
        card = QGroupBox(title)
        layout = QVBoxLayout()
        label = QLabel(value)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("font-size: 20px; font-weight: bold; color: #2196F3;")
        label.setWordWrap(True)
        layout.addWidget(label)
        card.setLayout(layout)
        return card
        
    def create_trend_tab(self):
        """创建趋势分析页"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # 趋势类型选择
        trend_layout = QHBoxLayout()
        trend_layout.addWidget(QLabel("趋势类型:"))
        self.trend_type = QComboBox()
        self.trend_type.addItems(["检测次数趋势", "违规率趋势"])
        self.trend_type.currentIndexChanged.connect(self.refresh_trend_chart)
        trend_layout.addWidget(self.trend_type)
        trend_layout.addStretch()
        layout.addLayout(trend_layout)
        
        # 趋势图表
        self.trend_chart = ChartWidget()
        self.trend_chart.setMinimumHeight(500)
        layout.addWidget(self.trend_chart)
        
        widget.setLayout(layout)
        return widget
    
    def create_violation_tab(self):
        """创建违规分析页"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # 饼图显示
        self.violation_pie_chart = ChartWidget()
        self.violation_pie_chart.setMinimumHeight(500)
        layout.addWidget(self.violation_pie_chart)
        
        widget.setLayout(layout)
        return widget
    
    def create_bar_tab(self):
        """创建柱状图对比页"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # 柱状图类型选择
        bar_layout = QHBoxLayout()
        bar_layout.addWidget(QLabel("对比类型:"))
        self.bar_type = QComboBox()
        self.bar_type.addItems(["小时违规对比", "日期违规对比"])
        self.bar_type.currentIndexChanged.connect(self.refresh_bar_chart)
        bar_layout.addWidget(self.bar_type)
        bar_layout.addStretch()
        layout.addLayout(bar_layout)
        
        # 柱状图
        self.bar_chart = ChartWidget()
        self.bar_chart.setMinimumHeight(500)
        layout.addWidget(self.bar_chart)
        
        widget.setLayout(layout)
        return widget
    
    def create_dashboard_tab(self):
        """创建实时仪表盘页"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # 仪表盘卡片
        dashboard_cards = QGridLayout()
        
        self.dashboard_total = self.create_stat_card("当前总人数", "0")
        self.dashboard_with = self.create_stat_card("佩戴头盔", "0")
        self.dashboard_without = self.create_stat_card("未佩戴头盔", "0")
        self.dashboard_rate = self.create_stat_card("实时佩戴率", "0%")
        
        dashboard_cards.addWidget(self.dashboard_total, 0, 0)
        dashboard_cards.addWidget(self.dashboard_with, 0, 1)
        dashboard_cards.addWidget(self.dashboard_without, 0, 2)
        dashboard_cards.addWidget(self.dashboard_rate, 0, 3)
        
        layout.addLayout(dashboard_cards)
        
        # 进度条显示
        progress_layout = QVBoxLayout()
        progress_layout.addWidget(QLabel("佩戴率进度:"))
        self.compliance_progress = QProgressBar()
        self.compliance_progress.setMaximum(100)
        self.compliance_progress.setValue(0)
        self.compliance_progress.setStyleSheet("""
            QProgressBar {
                border: 2px solid #2196F3;
                border-radius: 5px;
                text-align: center;
                height: 30px;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                border-radius: 3px;
            }
        """)
        progress_layout.addWidget(self.compliance_progress)
        
        progress_layout.addWidget(QLabel("违规率进度:"))
        self.violation_progress = QProgressBar()
        self.violation_progress.setMaximum(100)
        self.violation_progress.setValue(0)
        self.violation_progress.setStyleSheet("""
            QProgressBar {
                border: 2px solid #F44336;
                border-radius: 5px;
                text-align: center;
                height: 30px;
            }
            QProgressBar::chunk {
                background-color: #F44336;
                border-radius: 3px;
            }
        """)
        progress_layout.addWidget(self.violation_progress)
        
        layout.addLayout(progress_layout)
        
        # 状态标签
        self.status_label = QLabel("状态: 等待检测数据...")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-size: 16px; color: #666; margin-top: 20px;")
        layout.addWidget(self.status_label)
        
        layout.addStretch()
        widget.setLayout(layout)
        return widget
    
    def create_alert_tab(self):
        """创建告警统计页"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # 告警统计卡片
        alert_cards = QGridLayout()
        
        self.alert_total = self.create_stat_card("总告警次数", "0")
        self.alert_today = self.create_stat_card("今日告警", "0")
        self.alert_rate = self.create_stat_card("告警频率", "0次/小时")
        
        alert_cards.addWidget(self.alert_total, 0, 0)
        alert_cards.addWidget(self.alert_today, 0, 1)
        alert_cards.addWidget(self.alert_rate, 0, 2)
        
        layout.addLayout(alert_cards)
        
        # 告警记录表
        self.alert_table = QTableWidget()
        self.alert_table.setColumnCount(4)
        self.alert_table.setHorizontalHeaderLabels(["时间", "类型", "人员ID", "状态"])
        self.alert_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.alert_table.setMinimumHeight(400)
        layout.addWidget(self.alert_table)
        
        widget.setLayout(layout)
        return widget
    
    def create_gallery_tab(self):
        """创建违规截图画廊页"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # 违规截图画廊
        self.gallery_widget = GalleryWidget()
        self.gallery_widget.setMinimumHeight(500)
        layout.addWidget(self.gallery_widget)
        
        widget.setLayout(layout)
        return widget
        
    def create_records_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        self.records_table = QTableWidget()
        self.records_table.setColumnCount(8)
        self.records_table.setHorizontalHeaderLabels([
            "序号", "时间", "类型", "总人数", "戴头盔", "未戴头盔", "佩戴率", "文件路径"
        ])
        self.records_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.records_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.records_table.setMinimumHeight(400)
        layout.addWidget(self.records_table)
        
        widget.setLayout(layout)
        return widget
        
    def refresh_data(self):
        """刷新所有数据"""
        # 获取时间范围
        days = 7
        if self.range_combo.currentIndex() == 1:
            days = 30
        elif self.range_combo.currentIndex() == 2:
            days = 3650  # 约10年
            
        summary = self.stats_manager.get_summary_stats(days)
        
        # 更新汇总卡片
        self.card_total.layout().itemAt(0).widget().setText(str(summary['total_detections']))
        self.card_people.layout().itemAt(0).widget().setText(str(summary['total_people']))
        self.card_violations.layout().itemAt(0).widget().setText(str(summary['total_violations']))
        self.card_rate.layout().itemAt(0).widget().setText(f"{summary['compliance_rate']:.1f}%")
        
        # 更新趋势图
        self.refresh_trend_chart()
        
        # 更新违规分析
        self.refresh_violation_chart()
        
        # 更新柱状图
        self.refresh_bar_chart()
        
        # 更新仪表盘
        self.refresh_dashboard()
        
        # 更新告警统计
        self.refresh_alert_stats()
        
        # 更新违规截图画廊
        self.refresh_gallery()
        
        # 更新记录表
        self.refresh_records_table()
        
    def refresh_trend_chart(self):
        """刷新趋势图"""
        if not hasattr(self, 'trend_chart'):
            return
            
        records = self.stats_manager.detection_records
        if not records:
            self.trend_chart.set_chart_data('line', [], [], "暂无数据")
            return
        
        if self.trend_type.currentIndex() == 0:
            # 检测次数趋势
            dates = []
            counts = []
            for record in records[-30:]:  # 最近30条
                dates.append(record['timestamp'].strftime('%m-%d'))
                counts.append(record['total'])
            self.trend_chart.set_chart_data('line', counts, dates, "检测次数趋势")
        else:
            # 违规率趋势
            dates = []
            rates = []
            for record in records[-30:]:
                dates.append(record['timestamp'].strftime('%m-%d'))
                rate = (record['without_helmet'] / record['total'] * 100) if record['total'] > 0 else 0
                rates.append(rate)
            self.trend_chart.set_chart_data('line', rates, dates, "违规率趋势 (%)")
    
    def refresh_violation_chart(self):
        """刷新违规分析饼图"""
        if not hasattr(self, 'violation_pie_chart'):
            return
            
        summary = self.stats_manager.get_summary_stats(3650)
        total_people = summary['total_people']
        violations = summary['total_violations']
        compliance = total_people - violations
        
        if total_people > 0:
            data = [compliance, violations]
            labels = [f"佩戴头盔 ({compliance})", f"未佩戴头盔 ({violations})"]
            self.violation_pie_chart.set_chart_data('pie', data, labels, "违规类型分布")
        else:
            self.violation_pie_chart.set_chart_data('pie', [], [], "暂无数据")
    
    def refresh_bar_chart(self):
        """刷新柱状图"""
        if not hasattr(self, 'bar_chart'):
            return
            
        if self.bar_type.currentIndex() == 0:
            # 小时违规对比
            hours, violations, totals = self.stats_manager.get_hourly_distribution()
            labels = [f"{h:02d}:00" for h in hours]
            self.bar_chart.set_chart_data('bar', violations, labels, "小时违规数量对比")
        else:
            # 日期违规对比
            dates, violations, totals = self.stats_manager.get_daily_distribution(7)
            self.bar_chart.set_chart_data('bar', violations, dates, "日期违规数量对比")
    
    def refresh_dashboard(self):
        """刷新实时仪表盘"""
        if not hasattr(self, 'dashboard_total'):
            return
            
        # 获取最新检测数据
        latest_record = None
        if self.stats_manager.detection_records:
            latest_record = self.stats_manager.detection_records[-1]
        
        if latest_record:
            total = latest_record['total']
            with_helmet = latest_record['with_helmet']
            without_helmet = latest_record['without_helmet']
            compliance_rate = latest_record['compliance_rate']
            violation_rate = 100 - compliance_rate
            
            # 更新卡片
            self.dashboard_total.layout().itemAt(0).widget().setText(str(total))
            self.dashboard_with.layout().itemAt(0).widget().setText(str(with_helmet))
            self.dashboard_without.layout().itemAt(0).widget().setText(str(without_helmet))
            self.dashboard_rate.layout().itemAt(0).widget().setText(f"{compliance_rate:.1f}%")
            
            # 更新进度条
            self.compliance_progress.setValue(int(compliance_rate))
            self.violation_progress.setValue(int(violation_rate))
            
            # 更新状态
            status_text = f"最新检测: {latest_record['timestamp'].strftime('%Y-%m-%d %H:%M:%S')} | "
            status_text += f"佩戴率: {compliance_rate:.1f}% | "
            if violation_rate > 50:
                status_text += "⚠️ 违规率过高，请注意安全！"
            else:
                status_text += "✅ 安全状况良好"
            self.status_label.setText(status_text)
        else:
            self.status_label.setText("状态: 等待检测数据...")
    
    def refresh_alert_stats(self):
        """刷新告警统计"""
        if not hasattr(self, 'alert_total'):
            return
            
        # 计算告警统计
        total_violations = sum(r['without_helmet'] for r in self.stats_manager.detection_records)
        
        # 今日违规
        today = datetime.now().strftime('%Y-%m-%d')
        today_violations = sum(r['without_helmet'] for r in self.stats_manager.detection_records 
                               if r['timestamp'].strftime('%Y-%m-%d') == today)
        
        # 告警频率（每小时）
        if self.stats_manager.detection_records:
            first_record = self.stats_manager.detection_records[0]['timestamp']
            hours_elapsed = max(1, (datetime.now() - first_record).total_seconds() / 3600)
            alert_rate = total_violations / hours_elapsed
        else:
            alert_rate = 0
        
        # 更新卡片
        self.alert_total.layout().itemAt(0).widget().setText(str(total_violations))
        self.alert_today.layout().itemAt(0).widget().setText(str(today_violations))
        self.alert_rate.layout().itemAt(0).widget().setText(f"{alert_rate:.1f}次/小时")
        
        # 更新告警记录表
        records = self.stats_manager.detection_records
        self.alert_table.setRowCount(min(50, len(records)))
        for idx, record in enumerate(records[-50:]):
            self.alert_table.setItem(idx, 0, QTableWidgetItem(record['timestamp'].strftime('%Y-%m-%d %H:%M:%S')))
            self.alert_table.setItem(idx, 1, QTableWidgetItem("未佩戴头盔"))
            self.alert_table.setItem(idx, 2, QTableWidgetItem(str(record['without_helmet'])))
            self.alert_table.setItem(idx, 3, QTableWidgetItem("已告警"))
    
    def refresh_gallery(self):
        """刷新违规截图画廊"""
        if not hasattr(self, 'gallery_widget'):
            return
            
        # 使用本地保存的违规截图路径
        violation_images = []
        for img_info in self.stats_manager.violation_images_paths:
            if os.path.exists(img_info['path']):
                violation_images.append({
                    'path': img_info['path'],
                    'person_id': img_info.get('person_id', 'N/A'),
                    'confidence': img_info.get('confidence', 0)
                })
        
        self.gallery_widget.set_images(violation_images)
                
    def refresh_records_table(self):
        """刷新记录表"""
        records = self.stats_manager.detection_records
        self.records_table.setRowCount(len(records))
        
        for idx, record in enumerate(records):
            self.records_table.setItem(idx, 0, QTableWidgetItem(str(idx + 1)))
            self.records_table.setItem(idx, 1, QTableWidgetItem(record['timestamp'].strftime('%Y-%m-%d %H:%M:%S')))
            self.records_table.setItem(idx, 2, QTableWidgetItem(record['media_type']))
            self.records_table.setItem(idx, 3, QTableWidgetItem(str(record['total'])))
            self.records_table.setItem(idx, 4, QTableWidgetItem(str(record['with_helmet'])))
            self.records_table.setItem(idx, 5, QTableWidgetItem(str(record['without_helmet'])))
            self.records_table.setItem(idx, 6, QTableWidgetItem(f"{record['compliance_rate']:.1f}%"))
            self.records_table.setItem(idx, 7, QTableWidgetItem(record['file_path']))
            
    def clear_all_data(self):
        """一键清除所有数据"""
        reply = QMessageBox.question(
            self, "确认清除", 
            "确定要清除所有检测数据吗？\n此操作不可恢复！",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.stats_manager.clear_all_data()
            self.refresh_all_stats()
            QMessageBox.information(self, "完成", "所有数据已清除！")
    
    def export_excel(self):
        """导出Excel报表 - 可选择报表类型"""
        # 选择报表类型
        report_types = [
            "汇总统计报表",
            "检测记录报表",
            "违规分析报表",
            "时间分布报表",
            "告警统计报表",
            "完整综合报表"
        ]
        
        report_type, ok = QInputDialog.getItem(
            self, "选择报表类型", 
            "请选择要导出的报表类型:",
            report_types, 0, False
        )
        
        if not ok:
            return
            
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出报表", 
            f"头盔检测_{report_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            "Excel文件 (*.xlsx)"
        )
        
        if filepath:
            if self.stats_manager.export_to_excel(filepath, report_type):
                QMessageBox.information(self, "成功", f"报表已导出到:\n{filepath}")
            else:
                QMessageBox.critical(self, "错误", "导出报表失败！")


class TrajectoryReplayDialog(QDialog):
    """轨迹回放对话框"""
    def __init__(self, stats_manager, parent=None):
        super().__init__(parent)
        self.stats_manager = stats_manager
        self.setWindowTitle("人员轨迹回放")
        self.setMinimumSize(1200, 800)
        self.resize(1200, 800)
        self.current_trajectory = None
        self.replay_timer = QTimer()
        self.replay_timer.timeout.connect(self.update_replay)
        self.replay_index = 0
        self.init_ui()
        self.load_trajectory_list()
        
    def init_ui(self):
        layout = QHBoxLayout()
        
        # 左侧：轨迹列表
        left_panel = QWidget()
        left_layout = QVBoxLayout()
        
        left_layout.addWidget(QLabel("选择轨迹:"))
        self.trajectory_list = QListWidget()
        self.trajectory_list.currentItemChanged.connect(self.on_trajectory_selected)
        left_layout.addWidget(self.trajectory_list)
        
        # 轨迹信息
        self.info_label = QLabel("请选择一条轨迹")
        self.info_label.setWordWrap(True)
        left_layout.addWidget(self.info_label)
        
        # 回放控制
        control_layout = QHBoxLayout()
        self.btn_play = QPushButton("▶️ 播放")
        self.btn_play.clicked.connect(self.start_replay)
        control_layout.addWidget(self.btn_play)
        
        self.btn_pause = QPushButton("⏸️ 暂停")
        self.btn_pause.clicked.connect(self.pause_replay)
        control_layout.addWidget(self.btn_pause)
        
        self.btn_stop = QPushButton("⏹️ 停止")
        self.btn_stop.clicked.connect(self.stop_replay)
        control_layout.addWidget(self.btn_stop)
        
        left_layout.addLayout(control_layout)
        
        # 速度控制
        speed_layout = QHBoxLayout()
        speed_layout.addWidget(QLabel("回放速度:"))
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(1, 10)
        self.speed_slider.setValue(5)
        speed_layout.addWidget(self.speed_slider)
        left_layout.addLayout(speed_layout)
        
        # 进度条
        left_layout.addWidget(QLabel("回放进度:"))
        self.progress_slider = QSlider(Qt.Horizontal)
        self.progress_slider.setRange(0, 100)
        self.progress_slider.valueChanged.connect(self.on_progress_changed)
        left_layout.addWidget(self.progress_slider)
        
        left_panel.setLayout(left_layout)
        left_panel.setMaximumWidth(350)
        layout.addWidget(left_panel)
        
        # 右侧：轨迹显示
        right_panel = QWidget()
        right_layout = QVBoxLayout()
        
        # 画布
        self.canvas = TrajectoryCanvas()
        right_layout.addWidget(self.canvas)
        
        right_panel.setLayout(right_layout)
        layout.addWidget(right_panel, 1)
        
        self.setLayout(layout)
        
    def load_trajectory_list(self):
        """加载轨迹列表"""
        self.trajectory_list.clear()
        for traj_key, traj_data in self.stats_manager.person_trajectories.items():
            person_id = traj_data.get('person_id', 'Unknown')
            session_time = traj_data.get('session_time', '')
            points_count = len(traj_data.get('points', []))
            
            item_text = f"人员 {person_id} - {session_time[:19]} ({points_count}点)"
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, traj_key)
            self.trajectory_list.addItem(item)
            
        if self.trajectory_list.count() == 0:
            self.trajectory_list.addItem("暂无轨迹数据")
            
    def on_trajectory_selected(self, current, previous):
        """选择轨迹"""
        if not current:
            return
            
        traj_key = current.data(Qt.UserRole)
        if not traj_key:
            return
            
        self.current_trajectory = self.stats_manager.person_trajectories.get(traj_key)
        if not self.current_trajectory:
            return
            
        points = self.current_trajectory.get('points', [])
        person_id = self.current_trajectory.get('person_id', 'Unknown')
        session_time = self.current_trajectory.get('session_time', '')
        media_type = self.current_trajectory.get('media_type', '')
        
        # 更新信息
        info_text = f"<b>人员ID:</b> {person_id}<br>"
        info_text += f"<b>检测时间:</b> {session_time[:19]}<br>"
        info_text += f"<b>媒体类型:</b> {media_type}<br>"
        info_text += f"<b>轨迹点数:</b> {len(points)}<br>"
        if points:
            info_text += f"<b>起点:</b> ({points[0][0]:.1f}, {points[0][1]:.1f})<br>"
            info_text += f"<b>终点:</b> ({points[-1][0]:.1f}, {points[-1][1]:.1f})"
        self.info_label.setText(info_text)
        
        # 显示完整轨迹
        self.canvas.set_trajectory(points)
        self.progress_slider.setRange(0, max(0, len(points) - 1))
        self.progress_slider.setValue(0)
        
    def start_replay(self):
        """开始回放"""
        if not self.current_trajectory:
            QMessageBox.information(self, "提示", "请先选择一条轨迹")
            return
            
        speed = self.speed_slider.value()
        interval = int(1000 / (speed * 10))  # 速度1-10，间隔100-10ms
        self.replay_timer.start(interval)
        
    def pause_replay(self):
        """暂停回放"""
        self.replay_timer.stop()
        
    def stop_replay(self):
        """停止回放"""
        self.replay_timer.stop()
        self.replay_index = 0
        self.progress_slider.setValue(0)
        if self.current_trajectory:
            self.canvas.set_trajectory(self.current_trajectory.get('points', []))
            
    def update_replay(self):
        """更新回放帧"""
        if not self.current_trajectory:
            return
            
        points = self.current_trajectory.get('points', [])
        if self.replay_index >= len(points):
            self.replay_timer.stop()
            return
            
        # 显示到当前帧的轨迹
        self.canvas.set_trajectory(points[:self.replay_index + 1], current_pos=points[self.replay_index])
        self.progress_slider.setValue(self.replay_index)
        self.replay_index += 1
        
    def on_progress_changed(self, value):
        """进度条改变"""
        if not self.current_trajectory:
            return
            
        self.replay_index = value
        points = self.current_trajectory.get('points', [])
        if value < len(points):
            self.canvas.set_trajectory(points[:value + 1], current_pos=points[value])
            
    def closeEvent(self, event):
        """关闭时停止计时器"""
        self.replay_timer.stop()
        event.accept()


class TrajectoryCanvas(QWidget):
    """轨迹画布"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.trajectory_points = []
        self.current_position = None
        self.setMinimumSize(800, 600)
        self.setStyleSheet("background-color: #f5f5f5; border: 1px solid #ddd;")
        
    def set_trajectory(self, points, current_pos=None):
        """设置轨迹点"""
        self.trajectory_points = points if points else []
        self.current_position = current_pos
        self.update()
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        width = self.width()
        height = self.height()
        
        # 绘制背景
        painter.fillRect(0, 0, width, height, QColor(245, 245, 245))
        
        if not self.trajectory_points:
            painter.setPen(QPen(Qt.gray))
            painter.setFont(QFont("微软雅黑", 14))
            painter.drawText(0, height // 2 - 20, width, 40, Qt.AlignCenter, "暂无轨迹数据")
            return
            
        # 计算轨迹范围
        min_x = min(p[0] for p in self.trajectory_points)
        max_x = max(p[0] for p in self.trajectory_points)
        min_y = min(p[1] for p in self.trajectory_points)
        max_y = max(p[1] for p in self.trajectory_points)
        
        # 添加边距
        margin = 50
        avail_w = width - 2 * margin
        avail_h = height - 2 * margin
        
        # 计算缩放比例
        range_x = max_x - min_x if max_x > min_x else 1
        range_y = max_y - min_y if max_y > min_y else 1
        scale_x = avail_w / range_x
        scale_y = avail_h / range_y
        scale = min(scale_x, scale_y) * 0.9  # 留一些边距
        
        # 计算偏移使轨迹居中
        offset_x = margin + (avail_w - range_x * scale) / 2 - min_x * scale
        offset_y = margin + (avail_h - range_y * scale) / 2 - min_y * scale
        
        def transform_point(p):
            return (int(offset_x + p[0] * scale), int(offset_y + p[1] * scale))
        
        # 绘制网格
        painter.setPen(QPen(QColor(200, 200, 200), 1, Qt.DotLine))
        for i in range(0, width, 50):
            painter.drawLine(i, 0, i, height)
        for i in range(0, height, 50):
            painter.drawLine(0, i, width, i)
        
        # 绘制轨迹线
        if len(self.trajectory_points) > 1:
            painter.setPen(QPen(QColor(33, 150, 243), 3))
            for i in range(len(self.trajectory_points) - 1):
                p1 = transform_point(self.trajectory_points[i])
                p2 = transform_point(self.trajectory_points[i + 1])
                painter.drawLine(p1[0], p1[1], p2[0], p2[1])
                
        # 绘制起点
        if self.trajectory_points:
            start_pos = transform_point(self.trajectory_points[0])
            painter.setBrush(QBrush(QColor(76, 175, 80)))
            painter.setPen(QPen(Qt.white, 2))
            painter.drawEllipse(start_pos[0] - 8, start_pos[1] - 8, 16, 16)
            painter.setPen(QPen(Qt.black))
            painter.setFont(QFont("微软雅黑", 10, QFont.Bold))
            painter.drawText(start_pos[0] - 20, start_pos[1] - 15, 40, 20, Qt.AlignCenter, "起")
        
        # 绘制终点（如果不是当前位置）
        if len(self.trajectory_points) > 1 and not self.current_position:
            end_pos = transform_point(self.trajectory_points[-1])
            painter.setBrush(QBrush(QColor(244, 67, 54)))
            painter.setPen(QPen(Qt.white, 2))
            painter.drawEllipse(end_pos[0] - 8, end_pos[1] - 8, 16, 16)
            painter.setPen(QPen(Qt.black))
            painter.setFont(QFont("微软雅黑", 10, QFont.Bold))
            painter.drawText(end_pos[0] - 20, end_pos[1] - 15, 40, 20, Qt.AlignCenter, "终")
        
        # 绘制当前位置
        if self.current_position:
            curr_pos = transform_point(self.current_position)
            painter.setBrush(QBrush(QColor(255, 152, 0)))
            painter.setPen(QPen(Qt.white, 2))
            painter.drawEllipse(curr_pos[0] - 10, curr_pos[1] - 10, 20, 20)
            painter.setPen(QPen(Qt.black))
            painter.setFont(QFont("微软雅黑", 10, QFont.Bold))
            painter.drawText(curr_pos[0] - 20, curr_pos[1] - 18, 40, 20, Qt.AlignCenter, "●")
            
        painter.end()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("头盔检测系统 - PyQt5版")
        self.setMinimumSize(1600, 1300)
        self.resize(1600, 1300)
        
        # 检测相关变量
        self.model_path = DEFAULT_MODEL
        self.selected_file = None
        self.file_type = None
        self.detection_thread = None
        self.temp_dir = None
        self.violation_images = []
        
        # 统计管理器
        self.stats_manager = StatisticsManager()
        
        # 摄像头相关变量
        self.camera_thread = None
        self.is_camera_running = False
        
        # 语音播报器
        self.voice_announcer = VoiceAnnouncer()
        
        # 邮件告警器
        self.email_sender = EmailSender()
        
        # 轨迹相关变量
        self.show_trajectory = True
        self.trajectory_length = 50
        
        # 初始化UI
        self.init_ui()
        
        # 定时器用于更新视频帧
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_frame)
        self.current_frame = None
        
    def init_ui(self):
        # 创建中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QHBoxLayout(central_widget)
        
        # 左侧控制面板
        control_panel = self.create_control_panel()
        main_layout.addWidget(control_panel, 1)
        
        # 右侧显示面板
        display_panel = self.create_display_panel()
        main_layout.addWidget(display_panel, 2)
        
        # 违规截图面板
        violation_panel = self.create_violation_panel()
        main_layout.addWidget(violation_panel, 1)
        
    def create_control_panel(self):
        panel = QGroupBox("控制面板")
        layout = QVBoxLayout()
        
        # 文件选择
        file_group = QGroupBox("输入源选择")
        file_layout = QVBoxLayout()
        
        self.btn_select_image = QPushButton("📷 选择图片")
        self.btn_select_image.clicked.connect(self.select_image)
        file_layout.addWidget(self.btn_select_image)
        
        self.btn_select_video = QPushButton("🎬 选择视频")
        self.btn_select_video.clicked.connect(self.select_video)
        file_layout.addWidget(self.btn_select_video)
        
        # 摄像头控制按钮
        self.btn_camera = QPushButton("📹 打开摄像头")
        self.btn_camera.clicked.connect(self.toggle_camera)
        self.btn_camera.setStyleSheet("background-color: #FF5722; color: white; font-weight: bold;")
        file_layout.addWidget(self.btn_camera)
        
        self.file_label = QLabel("未选择文件")
        self.file_label.setStyleSheet("color: #666; font-style: italic;")
        file_layout.addWidget(self.file_label)
        
        # 摄像头状态标签
        self.camera_status_label = QLabel("摄像头: 未启动")
        self.camera_status_label.setStyleSheet("color: #999; font-size: 9pt;")
        file_layout.addWidget(self.camera_status_label)
        
        file_group.setLayout(file_layout)
        layout.addWidget(file_group)
        
        # 模型选择
        model_group = QGroupBox("模型选择")
        model_layout = QVBoxLayout()
        
        self.model_combo = QComboBox()
        # 添加可用的模型选项
        model_options = []

        # 优先检查 模型文件 文件夹中的模型
        best11_custom = os.path.join(SCRIPT_DIR, "模型文件", "best11.pt")
        if os.path.exists(best11_custom):
            model_options.append(("YOLOv11 (自定义)", best11_custom))

        best8_custom = os.path.join(SCRIPT_DIR, "模型文件", "best8.pt")
        if os.path.exists(best8_custom):
            model_options.append(("YOLOv8 (自定义)", best8_custom))

        # YOLOv11 模型（runs/train 目录）
        yolo11_path = os.path.join(SCRIPT_DIR, "runs", "train", "bike_helmets_yolo11", "weights", "best.pt")
        if os.path.exists(yolo11_path):
            model_options.append(("YOLOv11 (推荐)", yolo11_path))

        # YOLOv8 模型（runs/train 目录）
        yolov8_path = os.path.join(SCRIPT_DIR, "runs", "train", "bike_helmets", "weights", "best.pt")
        if os.path.exists(yolov8_path):
            model_options.append(("YOLOv8", yolov8_path))

        # 如果没有找到训练好的模型，添加默认选项
        if not model_options:
            model_options.append(("默认模型 (yolov8n.pt)", "yolov8n.pt"))
        
        for name, path in model_options:
            self.model_combo.addItem(name, path)
        
        self.model_combo.currentIndexChanged.connect(self.on_model_changed)
        model_layout.addWidget(self.model_combo)
        
        self.current_model_label = QLabel(f"当前模型: {os.path.basename(model_options[0][1]) if model_options else '未选择'}")
        self.current_model_label.setStyleSheet("color: #666; font-size: 9pt;")
        model_layout.addWidget(self.current_model_label)
        
        model_group.setLayout(model_layout)
        layout.addWidget(model_group)
        
        # 参数设置
        param_group = QGroupBox("检测参数")
        param_layout = QGridLayout()
        
        # 置信度阈值
        param_layout.addWidget(QLabel("置信度阈值:"), 0, 0)
        self.conf_slider = QSlider(Qt.Horizontal)
        self.conf_slider.setRange(10, 100)
        self.conf_slider.setValue(25)
        self.conf_slider.valueChanged.connect(self.update_conf_label)
        param_layout.addWidget(self.conf_slider, 0, 1)
        
        self.conf_value = QLabel("0.25")
        param_layout.addWidget(self.conf_value, 0, 2)
        
        # 显示模式
        param_layout.addWidget(QLabel("显示模式:"), 1, 0)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["仅显示违规", "显示所有"])
        self.mode_combo.currentTextChanged.connect(self.on_mode_changed)
        param_layout.addWidget(self.mode_combo, 1, 1, 1, 2)
        
        # 跳帧设置（性能优化）
        param_layout.addWidget(QLabel("跳帧数:"), 2, 0)
        self.skip_frames = QSpinBox()
        self.skip_frames.setRange(1, 10)
        self.skip_frames.setValue(3)
        self.skip_frames.setToolTip("数值越大处理越快，但精度可能下降")
        param_layout.addWidget(self.skip_frames, 2, 1, 1, 2)
        
        # 语音播报开关
        param_layout.addWidget(QLabel("语音播报:"), 3, 0)
        self.voice_checkbox = QCheckBox("启用")
        self.voice_checkbox.setChecked(self.voice_announcer.is_enabled())
        self.voice_checkbox.stateChanged.connect(self.on_voice_changed)
        self.voice_checkbox.setEnabled(VOICE_ENABLED)
        if not VOICE_ENABLED:
            self.voice_checkbox.setToolTip("请先安装 pyttsx3: pip install pyttsx3")
        param_layout.addWidget(self.voice_checkbox, 3, 1, 1, 2)
        
        # 轨迹显示开关
        param_layout.addWidget(QLabel("显示轨迹:"), 4, 0)
        self.trajectory_checkbox = QCheckBox("启用")
        self.trajectory_checkbox.setChecked(self.show_trajectory)
        self.trajectory_checkbox.stateChanged.connect(self.on_trajectory_changed)
        param_layout.addWidget(self.trajectory_checkbox, 4, 1, 1, 2)
        
        # 轨迹长度设置
        param_layout.addWidget(QLabel("轨迹长度:"), 5, 0)
        self.trajectory_spin = QSpinBox()
        self.trajectory_spin.setRange(10, 200)
        self.trajectory_spin.setValue(self.trajectory_length)
        self.trajectory_spin.setToolTip("保存的历史轨迹点数量")
        self.trajectory_spin.valueChanged.connect(self.on_trajectory_length_changed)
        param_layout.addWidget(self.trajectory_spin, 5, 1, 1, 2)
        
        # 清除轨迹按钮
        self.btn_clear_trajectory = QPushButton("🗑️ 清除轨迹")
        self.btn_clear_trajectory.clicked.connect(self.clear_trajectories)
        param_layout.addWidget(self.btn_clear_trajectory, 6, 0, 1, 3)
        
        param_group.setLayout(param_layout)
        layout.addWidget(param_group)
        
        # 控制按钮
        btn_group = QGroupBox("控制按钮")
        btn_layout = QGridLayout()
        
        self.btn_start = QPushButton("🚀 开始检测")
        self.btn_start.clicked.connect(self.start_detection)
        self.btn_start.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        btn_layout.addWidget(self.btn_start, 0, 0, 1, 2)
        
        self.btn_stop = QPushButton("⏹️ 停止检测")
        self.btn_stop.clicked.connect(self.stop_detection)
        self.btn_stop.setEnabled(False)
        btn_layout.addWidget(self.btn_stop, 1, 0)
        
        self.btn_save = QPushButton("💾 保存结果")
        self.btn_save.clicked.connect(self.save_results)
        btn_layout.addWidget(self.btn_save, 1, 1)
        
        self.btn_clear = QPushButton("🗑️ 清空历史")
        self.btn_clear.clicked.connect(self.clear_history)
        btn_layout.addWidget(self.btn_clear, 2, 0)
        
        # 数据统计按钮
        self.btn_statistics = QPushButton("📊 数据统计")
        self.btn_statistics.clicked.connect(self.show_statistics)
        self.btn_statistics.setStyleSheet("background-color: #9C27B0; color: white; font-weight: bold;")
        btn_layout.addWidget(self.btn_statistics, 2, 1)
        
        # 轨迹回放按钮
        self.btn_trajectory = QPushButton("🔄 轨迹回放")
        self.btn_trajectory.clicked.connect(self.show_trajectory_replay)
        self.btn_trajectory.setStyleSheet("background-color: #FF9800; color: white; font-weight: bold;")
        btn_layout.addWidget(self.btn_trajectory, 3, 0)
        
        # 邮件告警配置按钮
        self.btn_email_config = QPushButton("📧 邮件告警")
        self.btn_email_config.clicked.connect(self.configure_email)
        self.btn_email_config.setStyleSheet("background-color: #E91E63; color: white; font-weight: bold;")
        btn_layout.addWidget(self.btn_email_config, 3, 1)
        
        # 播放结果视频按钮
        self.btn_play_video = QPushButton("▶️ 播放结果视频")
        self.btn_play_video.clicked.connect(self.play_result_video)
        self.btn_play_video.setEnabled(False)
        self.btn_play_video.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold;")
        btn_layout.addWidget(self.btn_play_video, 4, 0, 1, 2)
        
        btn_group.setLayout(btn_layout)
        layout.addWidget(btn_group)
        
        # 统计信息
        stats_group = QGroupBox("检测统计")
        self.stats_layout = QVBoxLayout()
        
        self.stats_total = QLabel("总人数: 0")
        self.stats_with_helmet = QLabel("戴头盔: 0 ✅")
        self.stats_without_helmet = QLabel("未戴头盔: 0 ⚠️")
        self.stats_compliance = QLabel("佩戴率: 0%")
        self.stats_status = QLabel("状态: 等待检测...")
        
        self.stats_layout.addWidget(self.stats_total)
        self.stats_layout.addWidget(self.stats_with_helmet)
        self.stats_layout.addWidget(self.stats_without_helmet)
        self.stats_layout.addWidget(self.stats_compliance)
        self.stats_layout.addWidget(self.stats_status)
        
        stats_group.setLayout(self.stats_layout)
        layout.addWidget(stats_group)
        
        # 添加弹簧
        layout.addStretch()
        
        panel.setLayout(layout)
        return panel
        
    def create_display_panel(self):
        panel = QGroupBox("检测结果显示")
        layout = QVBoxLayout()
        
        # 视频显示标签
        self.video_label = QLabel()
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setStyleSheet("background-color: black; border: 2px solid #ccc;")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setText("未加载视频/图片\n\n双击图片可放大查看")
        self.video_label.setToolTip("双击可放大查看")
        self.video_label.mouseDoubleClickEvent = self.on_video_label_double_click
        layout.addWidget(self.video_label)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # 日志区域
        log_group = QGroupBox("运行日志")
        log_layout = QVBoxLayout()
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(150)
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background-color: #f5f5f5; font-family: monospace; font-size: 10pt;")
        log_layout.addWidget(self.log_text)
        
        log_group.setLayout(log_layout)
        layout.addWidget(log_group)
        
        panel.setLayout(layout)
        return panel
        
    def create_violation_panel(self):
        panel = QGroupBox("违规截图")
        layout = QVBoxLayout()
        
        # 违规截图列表
        self.violation_list_widget = QListWidget()
        self.violation_list_widget.setMinimumWidth(200)
        self.violation_list_widget.itemClicked.connect(self.on_violation_item_clicked)
        layout.addWidget(self.violation_list_widget)
        
        # 查看所有截图按钮
        self.btn_view_all_violations = QPushButton("📸 查看所有违规截图")
        self.btn_view_all_violations.clicked.connect(self.view_all_violations)
        self.btn_view_all_violations.setEnabled(False)
        layout.addWidget(self.btn_view_all_violations)
        
        panel.setLayout(layout)
        return panel
        
    def update_conf_label(self):
        value = self.conf_slider.value() / 100
        self.conf_value.setText(f"{value:.2f}")
        
    def on_mode_changed(self, text):
        self.log(f"显示模式已更改为: {text} (将在下次检测时生效)")
        
    def on_voice_changed(self, state):
        """语音播报开关状态改变"""
        enabled = state == Qt.Checked
        self.voice_announcer.set_enabled(enabled)
        status = "启用" if enabled else "禁用"
        self.log(f"语音播报已{status}")
    
    def on_trajectory_changed(self, state):
        """轨迹显示开关状态改变"""
        self.show_trajectory = state == Qt.Checked
        status = "启用" if self.show_trajectory else "禁用"
        self.log(f"轨迹显示已{status}")
        
        # 实时更新运行中的线程
        if self.detection_thread and self.detection_thread.isRunning():
            self.detection_thread.show_trajectory = self.show_trajectory
        if self.camera_thread and self.camera_thread.isRunning():
            self.camera_thread.show_trajectory = self.show_trajectory
    
    def on_trajectory_length_changed(self, value):
        """轨迹长度改变"""
        self.trajectory_length = value
        self.log(f"轨迹长度已设置为: {value}")
        
        # 实时更新运行中的线程
        if self.detection_thread and self.detection_thread.isRunning():
            self.detection_thread.trajectory_length = self.trajectory_length
        if self.camera_thread and self.camera_thread.isRunning():
            self.camera_thread.trajectory_length = self.trajectory_length
    
    def clear_trajectories(self):
        """清除所有轨迹"""
        if self.detection_thread and self.detection_thread.isRunning():
            self.detection_thread.trajectories = {}
        if self.camera_thread and self.camera_thread.isRunning():
            self.camera_thread.clear_trajectories()
        self.log("轨迹已清除")
        
    def on_model_changed(self, index):
        """模型选择改变"""
        model_path = self.model_combo.itemData(index)
        model_name = self.model_combo.currentText()
        if model_path and os.path.exists(model_path):
            self.model_path = model_path
            self.current_model_label.setText(f"当前模型: {os.path.basename(model_path)}")
            self.log(f"已切换模型: {model_name} ({os.path.basename(model_path)})")
        else:
            self.log(f"警告: 模型文件不存在 - {model_path}")
        
    def on_violation_detected(self, violation_info=None):
        """检测到违规时的回调"""
        self.log("⚠️ 检测到未佩戴头盔 - 已触发语音播报")
        
        # 如果有违规图片信息，添加到列表
        if violation_info and isinstance(violation_info, dict):
            self.add_violation_to_list(violation_info)
        
    def toggle_camera(self):
        """切换摄像头状态（打开/关闭）"""
        if self.is_camera_running:
            self.stop_camera()
        else:
            self.start_camera()
            
    def start_camera(self):
        """启动摄像头实时检测"""
        if not self.model_path or not os.path.exists(self.model_path):
            QMessageBox.warning(self, "警告", "未找到模型文件！")
            return
            
        if self.camera_thread and self.camera_thread.isRunning():
            QMessageBox.warning(self, "警告", "摄像头已经在运行中！")
            return
            
        # 停止其他检测
        if self.detection_thread and self.detection_thread.isRunning():
            self.stop_detection()
            
        self.log("正在启动摄像头...")
        self.camera_status_label.setText("摄像头: 正在启动...")
        self.camera_status_label.setStyleSheet("color: orange; font-size: 9pt;")
        
        # 清空之前的违规截图列表
        self.violation_images = []
        self.violation_list_widget.clear()
        self.btn_view_all_violations.setEnabled(False)
        
        # 获取参数
        conf_threshold = self.conf_slider.value() / 100
        show_all = self.mode_combo.currentText() == "显示所有"
        
        # 创建摄像头线程
        self.camera_thread = CameraThread(
            model_path=self.model_path,
            camera_id=0,  # 默认摄像头
            conf_threshold=conf_threshold,
            show_all=show_all,
            voice_announcer=self.voice_announcer,
            process_every_n_frames=2,  # 每2帧处理一次，平衡性能和流畅度
            show_trajectory=self.show_trajectory,
            trajectory_length=self.trajectory_length
        )
        
        # 连接信号
        self.camera_thread.frame_ready.connect(self.on_camera_frame_ready)
        self.camera_thread.violation_detected.connect(self.on_violation_detected)
        self.camera_thread.error_occurred.connect(self.on_camera_error)
        self.camera_thread.camera_status.connect(self.on_camera_status)
        
        # 更新UI
        self.btn_camera.setText("⏹️ 关闭摄像头")
        self.btn_camera.setStyleSheet("background-color: #f44336; color: white; font-weight: bold;")
        self.btn_select_image.setEnabled(False)
        self.btn_select_video.setEnabled(False)
        self.btn_start.setEnabled(False)
        self.is_camera_running = True
        
        # 启动线程
        self.camera_thread.start()
        
    def stop_camera(self):
        """停止摄像头"""
        if self.camera_thread and self.camera_thread.isRunning():
            self.camera_thread.stop()
            self.camera_thread.wait()
            self.camera_thread = None
            
        self.is_camera_running = False
        self.log("摄像头已关闭")
        self.camera_status_label.setText("摄像头: 未启动")
        self.camera_status_label.setStyleSheet("color: #999; font-size: 9pt;")
        
        # 恢复UI
        self.btn_camera.setText("📹 打开摄像头")
        self.btn_camera.setStyleSheet("background-color: #FF5722; color: white; font-weight: bold;")
        self.btn_select_image.setEnabled(True)
        self.btn_select_video.setEnabled(True)
        self.btn_start.setEnabled(True)
        
        # 清空显示
        self.video_label.setText("未加载视频/图片")
        self.video_label.setStyleSheet("background-color: black; border: 2px solid #ccc;")
        
    def on_camera_frame_ready(self, frame, stats):
        """摄像头帧准备好时的回调"""
        self.current_frame = frame
        self.update_frame()
        self.update_stats_display(stats)
        
    def on_camera_error(self, error_msg):
        """摄像头错误处理"""
        self.log(f"摄像头错误: {error_msg}")
        QMessageBox.critical(self, "摄像头错误", error_msg)
        self.stop_camera()
        
    def on_camera_status(self, status):
        """摄像头状态更新"""
        self.log(status)
        if "已启动" in status:
            self.camera_status_label.setText("摄像头: 运行中")
            self.camera_status_label.setStyleSheet("color: green; font-size: 9pt;")
        elif "已停止" in status:
            self.camera_status_label.setText("摄像头: 未启动")
            self.camera_status_label.setStyleSheet("color: #999; font-size: 9pt;")
        
    def log(self, message):
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.log_text.append(f"[{timestamp}] {message}")
        
    def select_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", "",
            "图片文件 (*.jpg *.jpeg *.png *.bmp)"
        )
        if file_path:
            self.selected_file = file_path
            self.file_type = "image"
            self.file_label.setText(os.path.basename(file_path))
            self.log(f"已选择图片: {file_path}")
            
    def select_video(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择视频", "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv)"
        )
        if file_path:
            self.selected_file = file_path
            self.file_type = "video"
            self.file_label.setText(os.path.basename(file_path))
            self.log(f"已选择视频: {file_path}")
            
    def start_detection(self):
        if not self.selected_file:
            QMessageBox.warning(self, "警告", "请先选择文件！")
            return
            
        if not self.model_path or not os.path.exists(self.model_path):
            QMessageBox.warning(self, "警告", "未找到模型文件！")
            return
            
        if self.detection_thread and self.detection_thread.isRunning():
            QMessageBox.warning(self, "警告", "检测正在进行中！")
            return
            
        # 更新UI状态
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.btn_select_image.setEnabled(False)
        self.btn_select_video.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        
        self.log("开始检测...")
        self.stats_status.setText("状态: 检测中...")
        
        # 启动定时器以实时显示视频帧
        if self.file_type == "video":
            self.update_timer.start(30)  # 约33fps
        
        # 创建检测线程
        conf_threshold = self.conf_slider.value() / 100
        show_all = self.mode_combo.currentText() == "显示所有"
        skip_frames = self.skip_frames.value()
        
        # 根据语音开关决定是否传入语音播报器
        voice_announcer = self.voice_announcer if self.voice_checkbox.isChecked() else None
        
        self.detection_thread = DetectionThread(
            self.model_path, self.selected_file, self.file_type,
            conf_threshold, show_all, skip_frames, voice_announcer,
            show_trajectory=self.show_trajectory,
            trajectory_length=self.trajectory_length
        )
        
        self.detection_thread.progress_updated.connect(self.update_progress)
        self.detection_thread.frame_ready.connect(self.on_frame_ready)
        self.detection_thread.detection_finished.connect(self.on_detection_finished)
        self.detection_thread.error_occurred.connect(self.on_error)
        self.detection_thread.violation_detected.connect(self.on_violation_detected)
        
        self.detection_thread.start()
        
    def stop_detection(self):
        if self.detection_thread and self.detection_thread.isRunning():
            self.detection_thread.stop()
            self.detection_thread.wait()
            self.log("检测已停止")
            self.reset_ui_state()
            
    def update_progress(self, current, total):
        progress = int((current / total) * 100)
        self.progress_bar.setValue(progress)
        self.stats_status.setText(f"状态: 处理中... {current}/{total} 帧")
        
    def on_frame_ready(self, frame, stats):
        self.current_frame = frame
        self.update_stats_display(stats)
        
        # 如果是图片，立即显示（不依赖定时器）
        if self.file_type == "image":
            self.update_frame()
        
    def update_frame(self):
        if self.current_frame is not None:
            # 转换帧为QImage
            rgb_frame = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)

            # 缩放以适应标签
            scaled_pixmap = QPixmap.fromImage(qt_image).scaled(
                self.video_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self.video_label.setPixmap(scaled_pixmap)

    def on_video_label_double_click(self, event):
        """双击显示区域时弹出放大查看窗口"""
        if self.current_frame is not None:
            rgb_frame = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            pixmap = QPixmap.fromImage(qt_image)

            dialog = ZoomableImageDialog(pixmap, "检测结果放大查看", self)
            dialog.exec_()
        else:
            QMessageBox.information(self, "提示", "暂无图片可查看，请先进行检测或选择图片")
            
    def update_stats_display(self, stats):
        total = stats['total']
        self.stats_total.setText(f"总人数: {total}")
        self.stats_with_helmet.setText(f"戴头盔: {stats['with_helmet']} ✅")
        self.stats_without_helmet.setText(f"未戴头盔: {stats['without_helmet']} ⚠️")
        
        if total > 0:
            compliance = (stats['with_helmet'] / total) * 100
            self.stats_compliance.setText(f"佩戴率: {compliance:.1f}%")
        else:
            self.stats_compliance.setText("佩戴率: 0%")
            
    def on_detection_finished(self, stats, violation_images, media_type):
        self.violation_images = violation_images
        self.temp_dir = self.detection_thread.temp_dir if self.detection_thread else None
        
        # 停止定时器
        if self.update_timer.isActive():
            self.update_timer.stop()
        
        self.log(f"检测完成，结果保存在: {self.temp_dir}")
        self.stats_status.setText(f"状态: 检测完成 - {media_type}")
        self.progress_bar.setVisible(False)
        
        # 收集轨迹数据
        trajectories = {}
        if self.detection_thread and hasattr(self.detection_thread, 'trajectories'):
            for person_id, points in self.detection_thread.trajectories.items():
                if points:  # 只保存有轨迹的人员
                    trajectories[person_id] = points
        
        # 保存到统计管理器（包含违规截图和轨迹）
        self.stats_manager.add_detection_record(stats, media_type, self.selected_file, None, violation_images, trajectories)
        
        # 保存历史记录
        self.save_to_history(stats, media_type, self.selected_file)
        
        self.reset_ui_state()
        
        # 显示最终结果
        self.display_final_result(media_type)
        
        # 更新违规截图列表
        self.update_violation_list()
        
        # 如果是视频，启用播放按钮
        if media_type == "Video":
            self.btn_play_video.setEnabled(True)
        else:
            self.btn_play_video.setEnabled(False)
        
        # 显示结果提示
        if stats['without_helmet'] > 0:
            QMessageBox.information(self, "检测完成", 
                f"检测到 {stats['without_helmet']} 名违规人员，共 {stats['total']} 人\n\n结果已保存到:\n{self.temp_dir}")
            # 发送邮件告警
            self.send_violation_email(violation_images, stats)
        else:
            QMessageBox.information(self, "检测完成", 
                f"未检测到违规人员，{stats['total']} 人均佩戴头盔\n\n结果已保存到:\n{self.temp_dir}")
            
    def display_final_result(self, media_type):
        """显示最终结果（图片或视频第一帧）"""
        if not self.temp_dir or not os.path.exists(self.temp_dir):
            return
            
        try:
            if media_type == "Image":
                # 显示结果图片
                result_path = os.path.join(self.temp_dir, "result.jpg")
                if os.path.exists(result_path):
                    frame = cv2.imread(result_path)
                    if frame is not None:
                        self.current_frame = frame
                        self.update_frame()
                        self.log("显示检测结果图片")
            else:
                # 显示视频第一帧
                result_path = os.path.join(self.temp_dir, "result.mp4")
                if os.path.exists(result_path):
                    cap = cv2.VideoCapture(result_path)
                    ret, frame = cap.read()
                    if ret:
                        self.current_frame = frame
                        self.update_frame()
                        self.log("显示检测结果视频预览")
                    cap.release()
        except Exception as e:
            self.log(f"显示最终结果失败: {str(e)}")
            
    def update_violation_list(self):
        """更新违规截图列表"""
        self.violation_list_widget.clear()
        
        if not self.violation_images:
            item = QListWidgetItem("未检测到违规人员")
            item.setForeground(Qt.gray)
            self.violation_list_widget.addItem(item)
            self.btn_view_all_violations.setEnabled(False)
            return
            
        for img_info in self.violation_images:
            filename = img_info.get('filename', 'unknown.jpg')
            person_id = img_info.get('person_id', 0)
            confidence = img_info.get('confidence', 0)
            
            item = QListWidgetItem(f"ID:{person_id} | 置信度:{confidence:.2f}")
            item.setData(Qt.UserRole, img_info)
            self.violation_list_widget.addItem(item)
            
        self.btn_view_all_violations.setEnabled(True)
        self.log(f"检测到 {len(self.violation_images)} 张违规截图")
            
    def on_error(self, error_msg):
        QMessageBox.critical(self, "错误", f"检测失败: {error_msg}")
        self.log(f"错误: {error_msg}")
        self.btn_play_video.setEnabled(False)
        self.reset_ui_state()
        
    def reset_ui_state(self):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.btn_select_image.setEnabled(True)
        self.btn_select_video.setEnabled(True)
        self.btn_play_video.setEnabled(False)
        self.progress_bar.setVisible(False)
        
        # 停止定时器
        if self.update_timer.isActive():
            self.update_timer.stop()
        
    def save_results(self):
        if not self.temp_dir or not os.path.exists(self.temp_dir):
            QMessageBox.warning(self, "警告", "没有可保存的结果！")
            return
            
        save_dir = os.path.join(EXPORT_DIR, f"detection_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        os.makedirs(save_dir, exist_ok=True)
        
        try:
            for item in os.listdir(self.temp_dir):
                src = os.path.join(self.temp_dir, item)
                dst = os.path.join(save_dir, item)
                if os.path.isfile(src):
                    shutil.copy2(src, dst)
                else:
                    shutil.copytree(src, dst)
                    
            QMessageBox.information(self, "成功", f"结果已保存到:\n{save_dir}")
            self.log(f"结果已保存到: {save_dir}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存结果失败: {str(e)}")
            
    def save_to_history(self, stats, media_type, file_path):
        try:
            history = []
            if os.path.exists(HISTORY_DB):
                with open(HISTORY_DB, 'r', encoding='utf-8') as f:
                    history = json.load(f)
                    
            record = {
                'id': len(history) + 1,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'date': datetime.now().strftime('%Y-%m-%d'),
                'media_type': media_type,
                'media_path': file_path,
                'total_people': stats['total'],
                'with_helmet': stats['with_helmet'],
                'without_helmet': stats['without_helmet'],
                'compliance_rate': f"{(stats['with_helmet'] / stats['total'] * 100):.1f}%" if stats['total'] > 0 else "0%"
            }
            
            history.append(record)
            
            with open(HISTORY_DB, 'w', encoding='utf-8') as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
                
            self.log("历史记录已保存")
        except Exception as e:
            self.log(f"保存历史记录失败: {str(e)}")
            
    def clear_history(self):
        reply = QMessageBox.question(self, "确认", 
            "确定要清空所有历史记录吗？",
            QMessageBox.Yes | QMessageBox.No)
            
        if reply == QMessageBox.Yes:
            try:
                with open(HISTORY_DB, 'w', encoding='utf-8') as f:
                    json.dump([], f)
                QMessageBox.information(self, "成功", "历史记录已清空")
                self.log("历史记录已清空")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"清空历史记录失败: {str(e)}")
                
    def show_statistics(self):
        """显示数据统计对话框"""
        dialog = StatisticsDialog(self.stats_manager, self)
        dialog.exec_()
        
    def show_trajectory_replay(self):
        """显示轨迹回放对话框"""
        dialog = TrajectoryReplayDialog(self.stats_manager, self)
        dialog.exec_()
        
    def configure_email(self):
        """配置邮件告警"""
        dialog = QDialog(self)
        dialog.setWindowTitle("邮件告警配置")
        dialog.setMinimumSize(400, 300)
        
        layout = QFormLayout()
        
        # 发送邮箱
        sender_email = QLineEdit()
        sender_email.setPlaceholderText("你的QQ邮箱地址")
        layout.addRow("发送邮箱:", sender_email)
        
        # 授权码
        sender_password = QLineEdit()
        sender_password.setEchoMode(QLineEdit.Password)
        sender_password.setPlaceholderText("QQ邮箱授权码（不是密码）")
        layout.addRow("授权码:", sender_password)
        
        # 接收邮箱
        receiver_email = QLineEdit()
        receiver_email.setPlaceholderText("接收告警的邮箱地址")
        layout.addRow("接收邮箱:", receiver_email)
        
        # 帮助信息
        help_label = QLabel(
            "<b>如何获取QQ邮箱授权码：</b><br>"
            "1. 登录QQ邮箱网页版<br>"
            "2. 点击设置 → 账户<br>"
            "3. 开启POP3/SMTP服务<br>"
            "4. 获取16位授权码"
        )
        help_label.setWordWrap(True)
        help_label.setStyleSheet("color: #666; font-size: 11px; margin-top: 10px;")
        layout.addRow(help_label)
        
        # 按钮
        btn_layout = QHBoxLayout()
        btn_test = QPushButton("测试发送")
        btn_test.clicked.connect(lambda: self.test_email_config(
            sender_email.text(), 
            sender_password.text(),
            receiver_email.text()
        ))
        btn_layout.addWidget(btn_test)
        
        btn_save = QPushButton("保存配置")
        btn_save.clicked.connect(lambda: self.save_email_config(
            dialog,
            sender_email.text(), 
            sender_password.text(),
            receiver_email.text()
        ))
        btn_layout.addWidget(btn_save)
        
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(dialog.reject)
        btn_layout.addWidget(btn_cancel)
        
        layout.addRow(btn_layout)
        dialog.setLayout(layout)
        dialog.exec_()
        
    def test_email_config(self, sender_email, sender_password, receiver_email):
        """测试邮件配置"""
        if not all([sender_email, sender_password, receiver_email]):
            QMessageBox.warning(self, "提示", "请填写完整信息")
            return
            
        self.email_sender.configure(sender_email, sender_password, receiver_email)
        success = self.email_sender.send_alert(
            "头盔检测系统 - 测试邮件",
            "<h2>邮件配置成功</h2><p>您的邮件告警功能已正常工作！</p>"
        )
        
        if success:
            QMessageBox.information(self, "成功", "测试邮件已发送，请查收！")
        else:
            QMessageBox.critical(self, "失败", "邮件发送失败，请检查配置！")
            
    def save_email_config(self, dialog, sender_email, sender_password, receiver_email):
        """保存邮件配置"""
        if not all([sender_email, sender_password, receiver_email]):
            QMessageBox.warning(self, "提示", "请填写完整信息")
            return
            
        self.email_sender.configure(sender_email, sender_password, receiver_email)
        QMessageBox.information(self, "成功", "邮件配置已保存！")
        dialog.accept()
        
    def send_violation_email(self, violation_images, stats):
        """发送违规告警邮件"""
        if not self.email_sender.enabled:
            return
            
        if not violation_images:
            return
            
        # 构建邮件内容
        subject = f"【告警】检测到 {stats.get('without_helmet', 0)} 名人员未佩戴头盔"
        
        body = f"""
        <h2>安全头盔检测告警</h2>
        <hr>
        <p><b>告警时间：</b>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p><b>检测统计：</b></p>
        <ul>
            <li>总人数：{stats.get('total', 0)}</li>
            <li>佩戴头盔：{stats.get('with_helmet', 0)}</li>
            <li><span style='color: red;'>未佩戴头盔：{stats.get('without_helmet', 0)}</span></li>
            <li>佩戴率：{stats.get('with_helmet', 0) / stats.get('total', 1) * 100:.1f}%</li>
        </ul>
        <p><b>违规截图：</b></p>
        <p>详见附件</p>
        <hr>
        <p style='color: #666; font-size: 12px;'>此邮件由头盔检测系统自动发送</p>
        """
        
        # 获取截图路径
        image_paths = [img.get('path') for img in violation_images if img.get('path')]
        
        # 发送邮件（在线程中执行避免阻塞）
        import threading
        thread = threading.Thread(
            target=self.email_sender.send_alert,
            args=(subject, body, image_paths)
        )
        thread.start()
        
    def add_violation_to_list(self, violation_info):
        """添加违规截图到列表"""
        try:
            # 添加到违规图片列表
            self.violation_images.append(violation_info)
            
            # 创建列表项
            item = QListWidgetItem()
            item.setText(f"ID:{violation_info.get('person_id', '未知')} - {violation_info.get('filename', '未知')}")
            item.setData(Qt.UserRole, violation_info)
            
            # 加载缩略图
            img_path = violation_info.get('path')
            if img_path and os.path.exists(img_path):
                pixmap = QPixmap(img_path)
                if not pixmap.isNull():
                    item.setIcon(QIcon(pixmap.scaled(80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            
            # 添加到列表控件
            self.violation_list_widget.addItem(item)
            self.violation_list_widget.scrollToBottom()
            
            # 启用查看按钮
            self.btn_view_all_violations.setEnabled(True)
            
            self.log(f"已保存违规截图: {violation_info.get('filename', '未知')}")
        except Exception as e:
            print(f"添加违规截图到列表失败: {e}")
                
    def on_violation_item_clicked(self, item):
        """点击违规截图项时显示大图"""
        img_info = item.data(Qt.UserRole)
        if img_info and 'path' in img_info:
            img_path = img_info['path']
            if os.path.exists(img_path):
                # 创建对话框显示大图
                dialog = QDialog(self)
                dialog.setWindowTitle(f"违规人员 ID:{img_info.get('person_id', '未知')}")
                dialog.setMinimumSize(400, 400)
                
                layout = QVBoxLayout()
                
                # 显示图片
                label = QLabel()
                pixmap = QPixmap(img_path)
                label.setPixmap(pixmap.scaled(380, 380, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                label.setAlignment(Qt.AlignCenter)
                layout.addWidget(label)
                
                # 显示信息
                info_label = QLabel(f"置信度: {img_info.get('confidence', 0):.2f}\n帧数: {img_info.get('frame_num', 0)}")
                info_label.setAlignment(Qt.AlignCenter)
                layout.addWidget(info_label)
                
                dialog.setLayout(layout)
                dialog.exec_()
            else:
                QMessageBox.warning(self, "警告", "图片文件不存在或已被删除")
                
    def view_all_violations(self):
        """查看所有违规截图"""
        if not self.violation_images:
            QMessageBox.information(self, "提示", "没有违规截图")
            return
            
        if not self.temp_dir or not os.path.exists(self.temp_dir):
            QMessageBox.warning(self, "警告", "截图目录不存在")
            return
            
        # 打开文件夹
        try:
            if os.name == 'nt':  # Windows
                os.startfile(self.temp_dir)
            else:  # Linux/Mac
                os.system(f'xdg-open "{self.temp_dir}"')
            self.log(f"打开截图文件夹: {self.temp_dir}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法打开文件夹: {str(e)}")
            
    def play_result_video(self):
        """播放结果视频"""
        if not self.temp_dir or not os.path.exists(self.temp_dir):
            QMessageBox.warning(self, "警告", "没有可播放的视频")
            return
            
        video_path = os.path.join(self.temp_dir, "result.mp4")
        if not os.path.exists(video_path):
            QMessageBox.warning(self, "警告", "视频文件不存在")
            return
            
        # 使用系统默认播放器打开视频
        try:
            if os.name == 'nt':  # Windows
                os.startfile(video_path)
            else:  # Linux/Mac
                os.system(f'xdg-open "{video_path}"')
            self.log(f"播放视频: {video_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法播放视频: {str(e)}")
                
    def closeEvent(self, event):
        if self.detection_thread and self.detection_thread.isRunning():
            self.detection_thread.stop()
            self.detection_thread.wait()
        event.accept()

def main():
    app = QApplication(sys.argv)
    
    # 设置应用样式
    app.setStyle("Fusion")
    
    # 创建并显示主窗口
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == '__main__':
    print("=" * 60)
    print("Helmet Detection System - PyQt5 Version")
    print("=" * 60)
    print("Initializing...")
    main()
