"""
YOLOv12 预测脚本 - Bike Helmets 检测
使用训练好的模型进行预测
"""

import argparse
from pathlib import Path
from ultralytics import YOLO
import cv2


def predict_image(model_path, source, conf=0.25, save=True, show=False):
    """
    使用模型预测图片
    
    Args:
        model_path: 模型路径
        source: 图片/视频/文件夹路径
        conf: 置信度阈值
        save: 是否保存结果
        show: 是否显示结果
    """
    # 加载模型
    print(f"加载模型: {model_path}")
    model = YOLO(model_path)
    
    # 预测
    print(f"预测: {source}")
    results = model.predict(
        source=source,
        conf=conf,
        save=save,
        show=show,
        project='runs/predict',
        name='helmets',
        exist_ok=True,
        save_txt=True,
        save_conf=True,
        line_width=2
    )
    
    # 显示结果统计
    print("\n预测完成!")
    for i, result in enumerate(results):
        boxes = result.boxes
        print(f"\n图片 {i+1}:")
        print(f"  检测到 {len(boxes)} 个目标")
        
        if len(boxes) > 0:
            class_counts = {}
            for box in boxes:
                cls = int(box.cls[0])
                class_name = model.names[cls]
                conf = float(box.conf[0])
                class_counts[class_name] = class_counts.get(class_name, 0) + 1
                print(f"  - {class_name}: {conf:.2f}")
            
            print(f"\n  统计:")
            for class_name, count in class_counts.items():
                print(f"  - {class_name}: {count} 个")
    
    if save:
        print(f"\n结果已保存到: runs/predict/helmets/")
    
    return results


def predict_video(model_path, video_path, conf=0.25, save=True):
    """
    预测视频
    
    Args:
        model_path: 模型路径
        video_path: 视频路径
        conf: 置信度阈值
        save: 是否保存结果
    """
    print(f"加载模型: {model_path}")
    model = YOLO(model_path)
    
    print(f"处理视频: {video_path}")
    results = model.predict(
        source=video_path,
        conf=conf,
        save=save,
        project='runs/predict',
        name='helmets_video',
        exist_ok=True,
        stream=True
    )
    
    # 处理视频流
    for i, result in enumerate(results):
        if i % 30 == 0:  # 每30帧打印一次
            boxes = result.boxes
            print(f"帧 {i}: 检测到 {len(boxes)} 个目标")
    
    print(f"\n视频处理完成!")
    if save:
        print(f"结果已保存到: runs/predict/helmets_video/")


def predict_webcam(model_path, conf=0.25):
    """
    使用摄像头实时预测
    
    Args:
        model_path: 模型路径
        conf: 置信度阈值
    """
    print(f"加载模型: {model_path}")
    model = YOLO(model_path)
    
    print("开始摄像头检测 (按 'q' 退出)")
    results = model.predict(
        source=0,  # 摄像头
        conf=conf,
        show=True,
        stream=True
    )
    
    for result in results:
        pass  # 实时显示


def main():
    parser = argparse.ArgumentParser(description='YOLOv12 Bike Helmets 预测脚本')
    parser.add_argument('--model', type=str, default='runs/train/helmets/weights/best.pt',
                        help='模型路径')
    parser.add_argument('--source', type=str, required=True,
                        help='图片/视频/文件夹路径，或使用 "webcam" 进行摄像头检测')
    parser.add_argument('--conf', type=float, default=0.25,
                        help='置信度阈值 (default: 0.25)')
    parser.add_argument('--save', action='store_true', default=True,
                        help='保存预测结果')
    parser.add_argument('--show', action='store_true',
                        help='显示预测结果')
    
    args = parser.parse_args()
    
    # 检查模型是否存在
    if not Path(args.model).exists():
        print(f"错误: 模型文件不存在: {args.model}")
        print("请先运行 train.py 训练模型")
        return
    
    print("=" * 60)
    print("YOLOv12 Bike Helmets 预测")
    print("=" * 60)
    
    # 判断输入类型
    if args.source.lower() == 'webcam':
        # 摄像头检测
        predict_webcam(args.model, args.conf)
    elif args.source.lower().endswith(('.mp4', '.avi', '.mov', '.mkv')):
        # 视频文件
        predict_video(args.model, args.source, args.conf, args.save)
    else:
        # 图片或文件夹
        predict_image(args.model, args.source, args.conf, args.save, args.show)


if __name__ == '__main__':
    main()
