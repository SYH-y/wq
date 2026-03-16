"""
批量向量化脚本
对所有已导入但未向量化的文档运行向量化
"""
import sys
import os
sys.path.append(r'd:\VScode\121')

from qw.rag_processor import RAGKnowledgeBase

print("=" * 60)
print("🔄 知识库批量向量化工具")
print("=" * 60)
print()

rag_kb = RAGKnowledgeBase()
rag_kb.connect()

# 统计当前情况
import pymysql
conn_check = pymysql.connect(host='localhost', user='root', password='123456', 
                              database='ai_knowledge_1', cursorclass=pymysql.cursors.DictCursor)
with conn_check.cursor() as cur:
    cur.execute("SELECT COUNT(*) as n FROM documents")
    total_docs = cur.fetchone()['n']
    cur.execute("SELECT COUNT(DISTINCT document_id) as n FROM doc_chunks")
    vectorized_docs = cur.fetchone()['n']
conn_check.close()

print(f"📊 数据库统计:")
print(f"   总文档数: {total_docs}")
print(f"   已向量化: {vectorized_docs}")
print(f"   待向量化: {total_docs - vectorized_docs}")
print()

if total_docs == vectorized_docs:
    print("✅ 所有文档已经向量化，无需处理！")
else:
    print("🚀 开始批量向量化（这可能需要很长时间，请耐心等待）...")
    print("-" * 60)
    
    processed = rag_kb.process_unprocessed_documents()
    
    print()
    print("=" * 60)
    print(f"✅ 全部完成！共向量化了 {processed} 个文档。")
    print("   现在可以使用语义搜索功能了！")
    print("=" * 60)

rag_kb.close()
