"""
Script xây dựng CSDL từ bộ ảnh hoa.

Quy trình:
1. Quét thư mục dataset/flowers/ để tìm tất cả file ảnh
2. Với mỗi ảnh: đọc -> resize -> trích xuất đặc trưng -> lưu vào SQLite
3. Hiển thị tiến trình và thống kê

Sử dụng: python build_database.py
"""

import os
import sys
import cv2
import time
import glob
from tqdm import tqdm

from feature_extraction import extract_all_features
from database_manager import (init_database, insert_flower, get_total_count,
                               clear_database)


# Cấu hình
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'dataset', 'flowers')
TARGET_SIZE = (256, 256)
SUPPORTED_EXTS = ('*.jpg', '*.jpeg', '*.png', '*.bmp', '*.tiff', '*.webp')


def get_image_files(dataset_dir):
    """Tìm tất cả file ảnh trong thư mục dataset."""
    files = []
    for ext in SUPPORTED_EXTS:
        files.extend(glob.glob(os.path.join(dataset_dir, '**', ext),
                               recursive=True))
    return sorted(files)


def extract_category_from_path(filepath, dataset_dir):
    """
    Trích xuất tên loại hoa từ cấu trúc thư mục.
    Ví dụ: dataset/flowers/rose/img001.jpg -> 'rose'
           dataset/flowers/img001.jpg -> 'unknown'
    """
    rel_path = os.path.relpath(filepath, dataset_dir)
    parts = rel_path.split(os.sep)
    if len(parts) > 1:
        return parts[0]
    return 'unknown'


def build_database(dataset_dir=None, rebuild=False):
    """
    Xây dựng CSDL từ bộ ảnh hoa.
    
    Parameters:
        dataset_dir: Thư mục chứa ảnh (mặc định: dataset/flowers/)
        rebuild: True = xóa CSDL cũ và build lại từ đầu
    """
    if dataset_dir is None:
        dataset_dir = DATASET_DIR
    
    print("=" * 60)
    print("   XÂY DỰNG CSDL ẢNH BÔNG HOA")
    print("=" * 60)
    print(f"\nThư mục ảnh: {dataset_dir}")
    
    # Tìm file ảnh
    image_files = get_image_files(dataset_dir)
    total_files = len(image_files)
    
    if total_files == 0:
        print(f"\n[LỖI] Không tìm thấy ảnh trong thư mục: {dataset_dir}")
        print("Hãy đặt ảnh vào thư mục dataset/flowers/")
        print("  Cấu trúc gợi ý:")
        print("  dataset/flowers/")
        print("  ├── rose/")
        print("  │   ├── img001.jpg")
        print("  │   └── img002.jpg")
        print("  ├── daisy/")
        print("  │   ├── img003.jpg")
        print("  │   └── img004.jpg")
        print("  └── ... (hoặc đặt ngang hàng)")
        return
    
    print(f"Tìm thấy: {total_files} ảnh")
    
    # Khởi tạo CSDL
    init_database()
    
    if rebuild:
        clear_database()
        print("[DB] Đã xóa dữ liệu cũ.")
    
    # Xử lý từng ảnh
    success = 0
    errors = 0
    start_time = time.time()
    
    print(f"\nBắt đầu trích xuất đặc trưng và lưu CSDL...")
    
    for filepath in tqdm(image_files, desc="Processing", unit="ảnh"):
        try:
            # Đọc ảnh
            image = cv2.imread(filepath)
            if image is None:
                errors += 1
                continue
            
            # Lấy thông tin file
            filename = os.path.basename(filepath)
            file_size_kb = os.path.getsize(filepath) / 1024.0
            h_orig, w_orig = image.shape[:2]
            
            # Resize
            image_resized = cv2.resize(image, TARGET_SIZE)
            
            # Trích xuất đặc trưng
            features = extract_all_features(image_resized)
            
            # Lấy category từ tên thư mục
            category = extract_category_from_path(filepath, dataset_dir)
            
            # Lưu vào CSDL
            insert_flower(
                filename=filename,
                filepath=os.path.abspath(filepath),
                width=w_orig,
                height=h_orig,
                file_size_kb=file_size_kb,
                features_dict=features,
                category=category
            )
            
            success += 1
            
        except Exception as e:
            errors += 1
            print(f"\n[LỖI] {filepath}: {e}")
    
    elapsed = time.time() - start_time
    
    # Thống kê
    print("\n" + "=" * 60)
    print("   KẾT QUẢ XÂY DỰNG CSDL")
    print("=" * 60)
    print(f"  Tổng ảnh xử lý:    {total_files}")
    print(f"  Thành công:         {success}")
    print(f"  Lỗi:               {errors}")
    print(f"  Thời gian:          {elapsed:.1f}s ({elapsed/max(success,1):.2f}s/ảnh)")
    print(f"  Tổng ảnh trong DB:  {get_total_count()}")
    print("=" * 60)


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Xây dựng CSDL ảnh bông hoa')
    parser.add_argument('--dir', type=str, default=None,
                        help='Thư mục chứa ảnh (mặc định: dataset/flowers/)')
    parser.add_argument('--rebuild', action='store_true',
                        help='Xóa CSDL cũ và build lại')
    
    args = parser.parse_args()
    build_database(dataset_dir=args.dir, rebuild=args.rebuild)
