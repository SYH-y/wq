-- ========================================
-- AI知识库 - 图片存储数据库初始化脚本
-- ========================================

-- 创建图片仓库主表
CREATE TABLE IF NOT EXISTS image_repository (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '图片ID',
    file_name VARCHAR(255) NOT NULL COMMENT '原始文件名',
    file_hash VARCHAR(64) UNIQUE COMMENT '文件SHA-256哈希（用于去重）',
    image_data LONGBLOB NOT NULL COMMENT '图片二进制数据',
    image_ext VARCHAR(10) COMMENT '图片格式（jpg/png/gif等）',
    image_size INT COMMENT '图片大小（字节）',
    image_width INT COMMENT '图片宽度（像素）',
    image_height INT COMMENT '图片高度（像素）',
    tags VARCHAR(500) COMMENT '标签（逗号分隔）',
    description TEXT COMMENT '图片描述',
    embedding JSON COMMENT '图片的向量嵌入（用于语义搜索）',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_tags (tags(100)),
    INDEX idx_created_at (created_at),
    INDEX idx_file_hash (file_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='图片知识库主表';


-- 创建图片分类表
CREATE TABLE IF NOT EXISTS image_categories (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '分类ID',
    image_id INT NOT NULL COMMENT '关联的图片ID',
    category VARCHAR(100) COMMENT '主分类',
    sub_category VARCHAR(100) COMMENT '子分类',
    confidence FLOAT COMMENT '分类置信度',
    FOREIGN KEY (image_id) REFERENCES image_repository(id) ON DELETE CASCADE,
    INDEX idx_image_id (image_id),
    INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='图片分类表';


-- 创建图片关系表（知识图谱）
CREATE TABLE IF NOT EXISTS image_relations (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '关系ID',
    image_id_from INT NOT NULL COMMENT '源图片ID',
    image_id_to INT NOT NULL COMMENT '目标图片ID',
    relation_type VARCHAR(100) COMMENT '关系类型（相似/相关/包含等）',
    confidence FLOAT COMMENT '关系置信度',
    FOREIGN KEY (image_id_from) REFERENCES image_repository(id) ON DELETE CASCADE,
    FOREIGN KEY (image_id_to) REFERENCES image_repository(id) ON DELETE CASCADE,
    INDEX idx_from (image_id_from),
    INDEX idx_to (image_id_to)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='图片关系表';


-- 创建查询日志表（用于分析）
CREATE TABLE IF NOT EXISTS query_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    query_text VARCHAR(255),
    query_type VARCHAR(50) COMMENT '查询类型：tag/description/embedding',
    result_count INT,
    query_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_query_type (query_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='查询日志表';


-- ========================================
-- 示例数据插入
-- ========================================

-- 插入示例图片（这里仅演示结构，实际使用Python代码导入）
-- INSERT INTO image_repository 
-- (file_name, image_ext, image_size, image_width, image_height, tags, description)
-- VALUES 
-- ('example1.png', 'png', 102400, 1920, 1080, 'chart,document', '这是一个示例图表'),
-- ('example2.jpg', 'jpg', 204800, 2048, 1536, 'photo,landscape', '风景照片示例');


-- ========================================
-- 常用查询语句
-- ========================================

-- 1. 查询所有图片
-- SELECT id, file_name, image_width, image_height, image_size, created_at FROM image_repository ORDER BY created_at DESC;

-- 2. 按标签搜索
-- SELECT * FROM image_repository WHERE tags LIKE '%chart%' LIMIT 10;

-- 3. 按描述搜索
-- SELECT * FROM image_repository WHERE description LIKE '%示例%' LIMIT 10;

-- 4. 获取最大的图片
-- SELECT file_name, image_size, image_width, image_height FROM image_repository ORDER BY image_size DESC LIMIT 1;

-- 5. 统计信息
-- SELECT 
--     COUNT(*) as total_images,
--     SUM(image_size) as total_size,
--     AVG(image_size) as avg_size,
--     MAX(image_size) as max_size
-- FROM image_repository;

-- 6. 按分类查询
-- SELECT ir.id, ir.file_name, ic.category, ic.sub_category 
-- FROM image_repository ir
-- LEFT JOIN image_categories ic ON ir.id = ic.image_id
-- WHERE ic.category = '图表';

-- ========================================
-- 性能优化建议
-- ========================================
-- 1. 对 image_data（BLOB字段）的查询应该只在需要时才检索
-- 2. 对高频查询字段建立索引（tags, description, created_at）
-- 3. 定期清理已删除记录，使用 OPTIMIZE TABLE 优化表空间
-- 4. 使用分区表处理超大规模数据
