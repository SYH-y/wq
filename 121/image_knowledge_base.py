"""
图片AI知识库管理系统
功能：
1. 将图片文件存入MySQL数据库（BLOB）
2. 生成图片的向量嵌入
3. 支持按标签、描述检索
4. 批量导入图片目录
"""

import mysql.connector
from mysql.connector import Error
import os
import json
from pathlib import Path
from datetime import datetime
import hashlib
from PIL import Image
from io import BytesIO
import base64
import openai

# ====== 数据库配置 ======
DB_CONFIG = {
    'user': 'root',
    'password': '123456',
    'host': 'localhost',
    'database': 'ai_docs'
}

# ====== OpenAI配置（可选）======
USE_OPENAI_EMBEDDING = False
OPENAI_API_KEY = "sk-..."  # 如果使用，替换为你的 key

if USE_OPENAI_EMBEDDING:
    openai.api_key = OPENAI_API_KEY


class ImageKnowledgeBase:
    """图片知识库管理类"""
    
    def __init__(self, db_config):
        self.db_config = db_config
        self.conn = None
        self.cursor = None
        
    def connect(self):
        """连接数据库"""
        try:
            self.conn = mysql.connector.connect(**self.db_config)
            self.cursor = self.conn.cursor()
            print(" 数据库连接成功")
        except Error as e:
            print(f" 数据库连接失败: {e}")
            exit()
    
    def create_tables(self):
        """创建必要的表（如果不存在）"""
        try:
            # 图片主表
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS image_repository (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    file_name VARCHAR(255) NOT NULL,
                    file_hash VARCHAR(64) UNIQUE,
                    image_data LONGBLOB NOT NULL,
                    image_ext VARCHAR(10),
                    image_size INT,
                    image_width INT,
                    image_height INT,
                    tags VARCHAR(500),
                    description TEXT,
                    embedding JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_tags (tags(100)),
                    INDEX idx_created_at (created_at)
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
            """)
            
            # 图片分类表
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS image_categories (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    image_id INT NOT NULL,
                    category VARCHAR(100),
                    sub_category VARCHAR(100),
                    confidence FLOAT,
                    FOREIGN KEY (image_id) REFERENCES image_repository(id) ON DELETE CASCADE,
                    INDEX idx_category (category)
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
            """)
            
            # 图片关系表（用于知识图谱）
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS image_relations (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    image_id_from INT NOT NULL,
                    image_id_to INT NOT NULL,
                    relation_type VARCHAR(100),
                    confidence FLOAT,
                    FOREIGN KEY (image_id_from) REFERENCES image_repository(id) ON DELETE CASCADE,
                    FOREIGN KEY (image_id_to) REFERENCES image_repository(id) ON DELETE CASCADE
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
            """)
            
            self.conn.commit()
            print(" 数据库表创建成功")
        except Error as e:
            print(f" 创建表失败: {e}")
    
    def get_image_hash(self, image_bytes):
        """计算图片的SHA-256哈希值（用于去重）"""
        return hashlib.sha256(image_bytes).hexdigest()
    
    def get_image_embedding(self, description):
        """获取文本描述的向量表示"""
        if not USE_OPENAI_EMBEDDING or not description:
            return None
        try:
            response = openai.embeddings.create(
                model="text-embedding-3-small",
                input=description
            )
            return json.dumps(response.data[0].embedding)
        except Exception as e:
            print(f" 嵌入获取失败: {e}")
            return None
    
    def insert_image(self, file_path, tags="", description="", category=""):
        """
        将单个图片插入数据库
        
        Args:
            file_path: 图片文件路径
            tags: 标签（逗号分隔）
            description: 图片描述
            category: 分类
        
        Returns:
            image_id 或 None
        """
        try:
            # 读取图片文件
            with open(file_path, 'rb') as f:
                image_bytes = f.read()
            
            # 计算哈希值（去重）
            file_hash = self.get_image_hash(image_bytes)
            
            # 检查是否已存在
            self.cursor.execute("SELECT id FROM image_repository WHERE file_hash = %s", (file_hash,))
            if self.cursor.fetchone():
                print(f" 图片已存在（重复），跳过: {file_path}")
                return None
            
            # 获取图片信息
            img = Image.open(BytesIO(image_bytes))
            width, height = img.size
            ext = img.format.lower() if img.format else Path(file_path).suffix.strip('.')
            size = len(image_bytes)
            
            # 获取嵌入
            embedding = self.get_image_embedding(description)
            
            # 插入图片
            file_name = os.path.basename(file_path)
            self.cursor.execute("""
                INSERT INTO image_repository 
                (file_name, file_hash, image_data, image_ext, image_size, image_width, image_height, 
                 tags, description, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (file_name, file_hash, image_bytes, ext, size, width, height, tags, description, embedding))
            
            self.conn.commit()
            image_id = self.cursor.lastrowid
            
            # 如果有分类，插入分类表
            if category:
                self.cursor.execute("""
                    INSERT INTO image_categories (image_id, category, sub_category, confidence)
                    VALUES (%s, %s, %s, %s)
                """, (image_id, category, "", 1.0))
                self.conn.commit()
            
            print(f" 图片已保存 (ID: {image_id}): {file_name} | 大小: {size/1024:.1f}KB | 分辨率: {width}x{height}")
            return image_id
        
        except Exception as e:
            print(f" 插入图片失败 ({file_path}): {e}")
            return None
    
    def batch_insert_images(self, directory, tags="", recursive=True):
        """
        批量导入图片目录
        
        Args:
            directory: 目录路径
            tags: 标签（应用于所有图片）
            recursive: 是否递归子目录
        """
        img_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp', '.tiff'}
        count = 0
        
        path = Path(directory)
        pattern = "**/*" if recursive else "*"
        
        for img_file in path.glob(pattern):
            if img_file.is_file() and img_file.suffix.lower() in img_extensions:
                # 使用相对路径作为描述
                relative_path = str(img_file.relative_to(directory))
                full_tags = f"{tags},{relative_path}" if tags else relative_path
                
                result = self.insert_image(str(img_file), tags=full_tags)
                if result:
                    count += 1
        
        print(f"\n 批量导入完成，共导入 {count} 张图片")
        return count
    
    def search_by_tags(self, tag_keyword, limit=10):
        """按标签搜索图片"""
        try:
            self.cursor.execute("""
                SELECT id, file_name, image_width, image_height, tags, description, created_at
                FROM image_repository
                WHERE tags LIKE %s
                ORDER BY created_at DESC
                LIMIT %s
            """, (f"%{tag_keyword}%", limit))
            
            results = self.cursor.fetchall()
            print(f"\n 按标签搜索结果（关键词: '{tag_keyword}'）：找到 {len(results)} 张图片")
            
            for row in results:
                print(f"  ID: {row[0]:4d} | {row[1]:30s} | {row[2]}x{row[3]} | 标签: {row[4]}")
            
            return results
        except Error as e:
            print(f" 搜索失败: {e}")
            return []
    
    def search_by_description(self, keyword, limit=10):
        """按描述搜索图片"""
        try:
            self.cursor.execute("""
                SELECT id, file_name, image_width, image_height, description, created_at
                FROM image_repository
                WHERE description LIKE %s
                ORDER BY created_at DESC
                LIMIT %s
            """, (f"%{keyword}%", limit))
            
            results = self.cursor.fetchall()
            print(f"\n 按描述搜索结果（关键词: '{keyword}'）：找到 {len(results)} 张图片")
            
            for row in results:
                print(f"  ID: {row[0]:4d} | {row[1]:30s} | {row[2]}x{row[3]} | 描述: {row[4][:50]}")
            
            return results
        except Error as e:
            print(f" 搜索失败: {e}")
            return []
    
    def get_image_by_id(self, image_id, output_path=None):
        """
        根据ID获取图片
        
        Args:
            image_id: 图片ID
            output_path: 如果指定，则保存到该路径
        """
        try:
            self.cursor.execute("""
                SELECT image_data, file_name, image_ext
                FROM image_repository
                WHERE id = %s
            """, (image_id,))
            
            row = self.cursor.fetchone()
            if not row:
                print(f" 找不到ID为 {image_id} 的图片")
                return None
            
            image_bytes, file_name, ext = row
            
            if output_path:
                with open(output_path, 'wb') as f:
                    f.write(image_bytes)
                print(f" 图片已导出: {output_path}")
            
            return image_bytes
        except Error as e:
            print(f" 获取图片失败: {e}")
            return None
    
    def get_image_info(self, image_id):
        """获取图片的详细信息"""
        try:
            self.cursor.execute("""
                SELECT id, file_name, image_size, image_width, image_height, 
                       tags, description, created_at
                FROM image_repository
                WHERE id = %s
            """, (image_id,))
            
            row = self.cursor.fetchone()
            if row:
                print(f"\n 图片详情 (ID: {row[0]}):")
                print(f"  文件名: {row[1]}")
                print(f"  大小: {row[2]/1024:.1f} KB")
                print(f"  分辨率: {row[3]}x{row[4]}")
                print(f"  标签: {row[5]}")
                print(f"  描述: {row[6]}")
                print(f"  创建时间: {row[7]}")
                return row
            else:
                print(f" 找不到ID为 {image_id} 的图片")
                return None
        except Error as e:
            print(f" 获取信息失败: {e}")
            return None
    
    def list_all_images(self, limit=20):
        """列出所有图片"""
        try:
            self.cursor.execute("""
                SELECT id, file_name, image_width, image_height, image_size, 
                       tags, created_at
                FROM image_repository
                ORDER BY created_at DESC
                LIMIT %s
            """, (limit,))
            
            results = self.cursor.fetchall()
            print(f"\n 图片列表（共显示 {len(results)} 张）:")
            print(f"{'ID':>4} | {'文件名':30s} | {'分辨率':>12} | {'大小':>8} | {'标签'}")
            print("-" * 90)
            
            for row in results:
                print(f"{row[0]:4d} | {row[1]:30s} | {row[2]}x{row[3]:>4} | {row[4]/1024:>6.1f}KB | {row[5][:30]}")
            
            return results
        except Error as e:
            print(f" 列表查询失败: {e}")
            return []
    
    def delete_image(self, image_id):
        """删除图片"""
        try:
            self.cursor.execute("DELETE FROM image_repository WHERE id = %s", (image_id,))
            self.conn.commit()
            if self.cursor.rowcount > 0:
                print(f" 图片已删除 (ID: {image_id})")
            else:
                print(f" 找不到ID为 {image_id} 的图片")
        except Error as e:
            print(f" 删除失败: {e}")
    
    def update_image_description(self, image_id, description, tags=""):
        """更新图片描述和标签"""
        try:
            embedding = self.get_image_embedding(description)
            self.cursor.execute("""
                UPDATE image_repository
                SET description = %s, tags = %s, embedding = %s
                WHERE id = %s
            """, (description, tags, embedding, image_id))
            self.conn.commit()
            print(f" 图片信息已更新 (ID: {image_id})")
        except Error as e:
            print(f" 更新失败: {e}")
    
    def get_stats(self):
        """获取知识库统计信息"""
        try:
            self.cursor.execute("SELECT COUNT(*) FROM image_repository")
            total_images = self.cursor.fetchone()[0]
            
            self.cursor.execute("SELECT SUM(image_size) FROM image_repository")
            total_size = self.cursor.fetchone()[0] or 0
            
            self.cursor.execute("""
                SELECT image_width, image_height FROM image_repository 
                ORDER BY image_size DESC LIMIT 1
            """)
            largest = self.cursor.fetchone()
            
            print(f"\n 知识库统计:")
            print(f"  总图片数: {total_images}")
            print(f"  总大小: {total_size/1024/1024:.2f} MB")
            if largest:
                print(f"  最大图片: {largest[0]}x{largest[1]}")
        except Error as e:
            print(f" 统计失败: {e}")
    
    def close(self):
        """关闭数据库连接"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print(" 数据库连接已关闭")


# ========== 使用示例 ==========
def demo():
    """演示使用"""
    kb = ImageKnowledgeBase(DB_CONFIG)
    kb.connect()
    kb.create_tables()
    
    # 1️ 批量导入图片目录  推荐先运行这个
    print("\n" + "="*60)
    print(" 开始批量导入图片...")
    print("="*60)
    kb.batch_insert_images("d:/VScode/121/images", tags="pdf_extract,document", recursive=True)
    
    # 2️ 列出所有图片
    print("\n" + "="*60)
    print(" 显示所有导入的图片")
    print("="*60)
    kb.list_all_images(limit=50)
    
    # 3️ 按标签搜索
    print("\n" + "="*60)
    print(" 按标签搜索 'pdf_extract' 的图片")
    print("="*60)
    kb.search_by_tags("pdf_extract", limit=10)
    
    # 4️ 获取统计信息
    print("\n" + "="*60)
    print(" 知识库统计信息")
    print("="*60)
    kb.get_stats()
    
    # 5️ 其他操作（可选）
    # kb.search_by_description("page1")
    # kb.get_image_info(1)
    # kb.get_image_by_id(1, output_path="d:/VScode/121/test_export.png")
    
    kb.close()


if __name__ == "__main__":
    demo()
