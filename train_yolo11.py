"""
YOLOv11 训练脚本 - Helmets 数据集
高精度定位优化版本
"""

import os
from ultralytics import YOLO

# 获取脚本所在目录并切换
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(SCRIPT_DIR)

def main():
    # 配置参数
    EPOCHS = 100
    BATCH = 4
    IMGSZ = 640
    DEVICE = '0'

    # 使用 yolo11n.pt 从头训练
    print(f"【从头训练】使用: yolo11n.pt")
    model = YOLO('yolo11n.pt')
    resume = False

    print(f"训练轮数: {EPOCHS}")
    print(f"批次大小: {BATCH}")
    print(f"图片尺寸: {IMGSZ}")
    print(f"设备: GPU ({DEVICE})")
    print("-" * 50)

    # 训练模型
    model.train(
        data='datasets/helmets-v2/data.yaml',
        epochs=EPOCHS,
        batch=BATCH,
        imgsz=IMGSZ,
        device=DEVICE,
        project='runs/train',
        name='helmets_yolo11_v2',
        exist_ok=True,
        resume=resume,
        workers=2,
        optimizer='AdamW',
        lr0=0.001,
        lrf=0.005,
        cos_lr=True,
        patience=80,
        save=True,
        save_period=20,
        plots=True,
        amp=True,
        hsv_h=0.015,
        hsv_s=0.7,
        hsv_v=0.4,
        degrees=10.0,
        translate=0.1,
        scale=0.5,
        shear=3.0,
        perspective=0.0003,
        flipud=0.0,
        fliplr=0.5,
        mosaic=1.0,
        mixup=0.1,
        copy_paste=0.1,
        box=10.0,
        cls=0.5,
        dfl=2.0,
        close_mosaic=30,
        warmup_epochs=5.0,
    )

    print("\n训练完成!")
    print(f"模型保存在: runs/train/helmets_yolo11_v2/weights/best.pt")


if __name__ == '__main__':
    main()
