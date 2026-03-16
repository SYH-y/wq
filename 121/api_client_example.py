"""
知识库 API 客户端示例
在别人的电脑上使用这个代码调用你的知识库

使用前修改 API_BASE_URL 为你电脑的实际 IP 地址
"""

import requests
import json


# ============ 配置 ============
# 修改为你电脑的 IP 地址
API_BASE_URL = "http://192.168.1.100:5000"
# ==============================


def search(query: str, top_k: int = 5) -> dict:
    """
    语义搜索知识库
    
    Args:
        query: 查询问题
        top_k: 返回结果数量
    
    Returns:
        搜索结果字典
    """
    url = f"{API_BASE_URL}/api/search"
    
    response = requests.post(url, json={
        "query": query,
        "top_k": top_k
    })
    
    return response.json()


def get_documents() -> dict:
    """获取文档列表"""
    url = f"{API_BASE_URL}/api/documents"
    response = requests.get(url)
    return response.json()


def get_stats() -> dict:
    """获取知识库统计信息"""
    url = f"{API_BASE_URL}/api/stats"
    response = requests.get(url)
    return response.json()


def check_health() -> bool:
    """检查服务是否正常"""
    try:
        url = f"{API_BASE_URL}/api/health"
        response = requests.get(url, timeout=5)
        return response.json().get("status") == "ok"
    except:
        return False


# ============ AI 集成示例 ============

def query_knowledge_base_for_ai(question: str) -> str:
    """
    为 AI 提供知识库查询功能
    
    这个函数可以被 AI 程序调用，获取相关的背景知识
    
    Args:
        question: 用户问题
    
    Returns:
        相关知识文本（可作为 AI 的上下文）
    """
    result = search(question, top_k=3)
    
    if not result.get("success"):
        return "知识库查询失败"
    
    if result["count"] == 0:
        return "未找到相关信息"
    
    # 拼接相关文档内容作为 AI 的上下文
    context_parts = []
    for i, item in enumerate(result["results"], 1):
        context_parts.append(f"""
【参考资料 {i}】
来源: {item['file_name']} 第{item['page_number']}页
相关度: {item['similarity']:.2%}
内容:
{item['content']}
""")
    
    return "\n".join(context_parts)


# ============ 测试代码 ============

if __name__ == "__main__":
    print("=" * 60)
    print(" 知识库 API 客户端测试")
    print("=" * 60)
    
    # 1. 检查连接
    print("\n📡 检查服务连接...")
    if check_health():
        print("服务连接正常")
    else:
        print(" 无法连接到服务器，请检查:")
        print(f"   - 服务器是否在运行: {API_BASE_URL}")
        print("   - IP 地址是否正确")
        print("   - 防火墙是否放行 5000 端口")
        exit(1)
    
    # 2. 获取统计信息
    print("\n 知识库统计:")
    stats = get_stats()
    if stats.get("success"):
        for key, value in stats["stats"].items():
            print(f"   {key}: {value}")
    
    # 3. 测试搜索
    print("\n 测试语义搜索:")
    test_query = "生态保护规划"
    print(f"   查询: {test_query}")
    
    result = search(test_query, top_k=3)
    
    if result.get("success"):
        print(f"   找到 {result['count']} 个结果:\n")
        for i, item in enumerate(result["results"], 1):
            print(f"   [{i}] 相似度: {item['similarity']:.4f}")
            print(f"       来源: {item['file_name']}")
            print(f"       内容: {item['content'][:80]}...")
            print()
    else:
        print(f"    搜索失败: {result.get('error')}")
    
    # 4. AI 集成示例
    print("\n AI 集成示例:")
    print("-" * 40)
    context = query_knowledge_base_for_ai("国土空间规划")
    print(context[:500] + "..." if len(context) > 500 else context)
