"""
RAG 知识库 API 服务器
允许远程客户端通过 HTTP 请求查询知识库

使用方法：
1. 安装依赖: pip install flask flask-cors
2. 运行服务: python api_server.py
3. 访问地址: http://你的IP:5000/api/search
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import sys
import os

# 添加 qw 目录到路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'qw'))

from qw.rag_processor import RAGKnowledgeBase

app = Flask(__name__)
CORS(app)  # 允许跨域请求

# 全局知识库实例
kb = None


def get_kb():
    """获取知识库连接（延迟初始化）"""
    global kb
    if kb is None:
        kb = RAGKnowledgeBase()
        kb.connect()
        print(" 知识库连接成功")
    return kb


@app.route('/')
def index():
    """首页 - API 说明"""
    return jsonify({
        "name": "RAG 知识库 API",
        "version": "1.0",
        "endpoints": {
            "/api/search": "POST - 语义搜索",
            "/api/documents": "GET - 获取文档列表",
            "/api/stats": "GET - 知识库统计"
        }
    })


@app.route('/api/search', methods=['POST'])
def search():
    """
    语义搜索接口
    
    请求体 (JSON):
    {
        "query": "你的查询问题",
        "top_k": 5  // 可选，返回结果数量
    }
    
    返回:
    {
        "success": true,
        "query": "查询内容",
        "count": 5,
        "results": [
            {
                "id": 1,
                "file_name": "文档名.pdf",
                "page_number": 5,
                "content": "相关文本内容...",
                "similarity": 0.8234
            }
        ]
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'query' not in data:
            return jsonify({
                "success": False,
                "error": "请提供 query 参数"
            }), 400
        
        query = data['query']
        top_k = data.get('top_k', 5)
        
        kb = get_kb()
        results = kb.search(query, top_k=top_k)
        
        return jsonify({
            "success": True,
            "query": query,
            "count": len(results),
            "results": results
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/search/filename', methods=['POST'])
def search_by_filename():
    """
    文件名搜索接口（快速）
    
    请求体 (JSON):
    {
        "query": "关键词",
        "limit": 20  // 可选，返回结果数量，默认20
    }
    
    返回:
    {
        "success": true,
        "query": "查询内容",
        "count": 5,
        "documents": [
            {
                "id": 1,
                "file_name": "文档名.pdf",
                "total_pages": 10,
                "created_at": "2023-10-27 10:00:00"
            }
        ]
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'query' not in data:
            return jsonify({
                "success": False,
                "error": "请提供 query 参数"
            }), 400
        
        query = data['query']
        limit = data.get('limit', 20)
        
        kb = get_kb()
        
        # 使用 SQL LIKE 查询文件名
        with kb.conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, file_name, total_pages, upload_time as created_at
                FROM documents
                WHERE file_name LIKE %s
                ORDER BY upload_time DESC
                LIMIT %s
            """, (f"%{query}%", limit))
            docs = cursor.fetchall()
        
        return jsonify({
            "success": True,
            "query": query,
            "count": len(docs),
            "documents": docs
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/documents', methods=['GET'])
def list_documents():
    """
    获取文档列表
    
    支持分页参数:
    - page: 页码 (默认 1)
    - page_size: 每页数量 (默认 50，最大 500)
    - all: 设为 true 返回所有记录（不分页）
    """
    try:
        kb = get_kb()
        
        # 获取分页参数 (默认返回全部)
        return_all = request.args.get('all', 'true').lower() != 'false'
        page = int(request.args.get('page', 1))
        page_size = min(int(request.args.get('page_size', 50)), 500)
        
        with kb.conn.cursor() as cursor:
            # 先获取总数
            cursor.execute("SELECT COUNT(*) as total FROM documents")
            total = cursor.fetchone()['total']
            
            if return_all:
                # 返回所有记录
                cursor.execute("""
                    SELECT id, file_name, total_pages, upload_time as created_at
                    FROM documents
                    ORDER BY upload_time DESC
                """)
            else:
                # 分页查询
                offset = (page - 1) * page_size
                cursor.execute("""
                    SELECT id, file_name, total_pages, upload_time as created_at
                    FROM documents
                    ORDER BY upload_time DESC
                    LIMIT %s OFFSET %s
                """, (page_size, offset))
            
            docs = cursor.fetchall()
        
        return jsonify({
            "success": True,
            "total": total,
            "page": page if not return_all else 1,
            "page_size": page_size if not return_all else total,
            "count": len(docs),
            "documents": docs
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """
    获取知识库统计信息
    """
    try:
        kb = get_kb()
        stats = kb.get_stats()
        
        return jsonify({
            "success": True,
            "stats": stats
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        "status": "ok",
        "message": "服务运行正常"
    })


@app.route('/api/download/<int:doc_id>', methods=['GET'])
def download_pdf(doc_id):
    """
    下载/预览 PDF 原文件
    支持参数: ?disposition=inline (预览, 默认) 或 ?disposition=attachment (下载)
    """
    try:
        from urllib.parse import quote
        kb = get_kb()
        
        # 获取 disposition 参数，默认为 inline (预览)
        disposition = request.args.get('disposition', 'inline')
        if disposition not in ['inline', 'attachment']:
            disposition = 'inline'
        
        with kb.conn.cursor() as cursor:
            cursor.execute("SELECT file_name, pdf_data FROM documents WHERE id = %s", (doc_id,))
            result = cursor.fetchone()
        
        if not result:
            return jsonify({"success": False, "error": "Document not found"}), 404
            
        file_name = result['file_name']
        pdf_data = result['pdf_data']
        
        if not pdf_data:
            return jsonify({"success": False, "error": "No PDF data found for this document"}), 404

        # 生成响应
        from flask import make_response
        response = make_response(pdf_data)
        response.headers['Content-Type'] = 'application/pdf'
        
        # 使用 URL 编码文件名以支持中文
        encoded_filename = quote(file_name)
        response.headers['Content-Disposition'] = f"{disposition}; filename*=UTF-8''{encoded_filename}"
        
        return response

    except Exception as e:
        print(f"Error downloading PDF: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='RAG 知识库 API 服务器')
    parser.add_argument('--port', type=int, default=5000, help='服务端口 (默认: 5000)')
    parser.add_argument('--host', default='0.0.0.0', help='监听地址 (默认: 0.0.0.0)')
    args = parser.parse_args()
    
    print("=" * 60)
    print("🚀 RAG 知识库 API 服务器")
    print("=" * 60)
    print()
    print(f"📡 服务地址: http://{args.host}:{args.port}")
    print()
    print("📖 API 接口:")
    print(f"   POST http://localhost:{args.port}/api/search    - 语义搜索 (需要模型)")
    print(f"   POST http://localhost:{args.port}/api/search/filename - 文件名搜索 (快速)")
    print(f"   GET  http://localhost:{args.port}/api/documents - 文档列表")
    print(f"   GET  http://localhost:{args.port}/api/stats     - 统计信息")
    print(f"   GET  http://localhost:{args.port}/api/download/<id> - 下载 PDF")
    print(f"   GET  http://localhost:{args.port}/api/health    - 健康检查")
    print()
    print("-" * 60)
    
    # 启动服务
    app.run(host=args.host, port=args.port, debug=False)
