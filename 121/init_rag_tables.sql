-- ========================================
-- RAG 知识库 - 向量检索表结构扩展
-- ========================================

-- 文档分块表（存储分块后的文本和向量）
CREATE TABLE IF NOT EXISTS doc_chunks (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '分块ID',
    document_id INT NOT NULL COMMENT '关联的文档ID',
    page_number INT COMMENT '页码',
    chunk_index INT COMMENT '块在页内的索引',
    content TEXT NOT NULL COMMENT '分块文本内容',
    embedding JSON COMMENT '384维向量 (sentence-transformers)',
    token_count INT COMMENT '估算的token数量',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    INDEX idx_document_id (document_id),
    INDEX idx_page_number (page_number),
    FULLTEXT INDEX idx_content (content) WITH PARSER ngram
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档分块及向量表';


-- 检索日志表（用于分析和优化）
CREATE TABLE IF NOT EXISTS rag_query_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    query_text VARCHAR(500) COMMENT '用户查询文本',
    result_count INT COMMENT '返回结果数量',
    top_chunk_id INT COMMENT '最相关的块ID',
    similarity_score FLOAT COMMENT '最高相似度分数',
    query_time_ms INT COMMENT '查询耗时(毫秒)',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='RAG查询日志';


-- ========================================
-- 常用查询语句
-- ========================================

-- 查看分块统计
-- SELECT document_id, COUNT(*) as chunk_count 
-- FROM doc_chunks 
-- GROUP BY document_id;

-- 全文搜索（关键词匹配）
-- SELECT c.id, c.content, d.file_name 
-- FROM doc_chunks c 
-- JOIN documents d ON c.document_id = d.id 
-- WHERE MATCH(c.content) AGAINST('生态保护' IN NATURAL LANGUAGE MODE) 
-- LIMIT 10;
