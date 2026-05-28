"""
YOLOv8 训练脚本 - Bike Helmets 数据集
训练150轮，GPU训练
"""

import os
from ultralytics import YOLO


def main():
    # 配置参数
    EPOCHS = 150
    BATCH = 4
    IMGSZ = 640
    DEVICE = '0'
    
    # 模型路径
    resume_model = 'runs/train/helmets/weights/last.pt'

    # 检查是否有断点文件
    if os.path.exists(resume_model):
        print(f"【断点续训】使用: {resume_model}")
        print(f"将从第100轮继续训练到第150轮")
        model = YOLO(resume_model)
        resume = True
    else:
        print(f"【从头训练】使用: yolov8n.pt")
        model = YOLO('yolov8n.pt')
        resume = False

    print(f"训练轮数: {EPOCHS}")
    print(f"批次大小: {BATCH}")
    print(f"图片尺寸: {IMGSZ}")
    print(f"设备: GPU ({DEVICE})")
    print("-" * 50)

    # 训练模型
    model.train(
        data='datasets/helmets/data.yaml',
        epochs=EPOCHS,
        batch=BATCH,
        imgsz=IMGSZ,
        device=DEVICE,
        project='runs/train',
        name='helmets',
        exist_ok=True,
        resume=resume,
        workers=2,
        optimizer='AdamW',
        lr0=0.001,
        lrf=0.01,
        cos_lr=True,
        patience=50,
        save=True,
        save_period=20,
        plots=True,
        amp=True,
        hsv_h=0.02,
        hsv_s=0.8,
        hsv_v=0.5,
        degrees=15.0,
        translate=0.15,
        scale=0.6,
        shear=5.0,
        perspective=0.0005,
        flipud=0.0,
        fliplr=0.5,
        mosaic=1.0,
        mixup=0.15,
        copy_paste=0.1,
        box=7.5,
        cls=0.5,
        dfl=1.5,
        close_mosaic=20,
        warmup_epochs=5.0,
    )

    print("\n训练完成!")
    print(f"模型保存在: runs/train/helmets/weights/best.pt")


if __name__ == '__main__':
    main()
