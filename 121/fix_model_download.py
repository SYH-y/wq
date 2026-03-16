"""
修复 sentence-transformers 模型下载问题的脚本
"""

import os
import sys

def fix_model_download():
    """修复模型下载问题"""
    
    print("="*60)
    print(" 修复 Sentence-Transformers 模型下载")
    print("="*60)
    
    # 方案 1: 检查网络和代理设置
    print("\n【方案 1】检查网络连接...")
    print("- 确保网络连接正常")
    print("- 如果在公司网络，可能需要配置代理")
    
    # 方案 2: 设置 Hugging Face 代理
    print("\n【方案 2】使用 Hugging Face 镜像（国内推荐）...")
    
    # 检测操作系统并设置代理
    if sys.platform == "win32":
        print("检测到 Windows 系统")
        print("设置代理命令（命令行执行）:")
        print("""
  # 使用清华大学镜像
  set HF_ENDPOINT=https://hf-mirror.com
  
  或者编辑 C:\\Users\\<username>\\.huggingface\\hub\\config
  加入: [inference] api_url = https://hf-mirror.com
        """)
    else:
        print("检测到 Unix/Linux 系统")
        print("设置代理命令（终端执行）:")
        print("""
  # 使用清华大学镜像
  export HF_ENDPOINT=https://hf-mirror.com
        """)
    
    # 方案 3: 手动下载模型
    print("\n【方案 3】手动下载模型...")
    print("""
1. 访问: https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
2. 点击 'Files and versions' 下载所有文件
3. 保存到本地目录，如: D:\\\\models\\\\paraphrase-multilingual-MiniLM-L12-v2
4. 修改代码中的 MODEL_NAME 为本地路径
    """)
    
    # 方案 4: 使用脚本重试下载
    print("\n【方案 4】使用脚本重试下载（推荐）...")
    print("执行以下代码:")
    print("""
from sentence_transformers import SentenceTransformer
import os

# 设置超时和重试
os.environ['HF_HUB_DOWNLOAD_TIMEOUT'] = '60'  # 60秒超时
os.environ['HF_HUB_OFFLINE'] = 'False'

try:
    print("正在下载模型，请稍候...")
    model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
    print("模型下载成功！")
except Exception as e:
    print(f"下载失败: {e}")
    print("请检查网络连接或尝试使用代理")
    """)
    
    print("\n" + "="*60)
    print(" 推荐步骤：")
    print("="*60)
    print("1️⃣  首先检查网络连接是否正常")
    print("2️⃣  如果在中国，设置 Hugging Face 镜像")
    print("3️⃣  使用方案 4 的脚本尝试重新下载")
    print("4️⃣  如果还是失败，使用方案 3 手动下载")
    

def setup_huggingface_mirror():
    """设置 Hugging Face 镜像"""
    print("\n正在配置 Hugging Face 镜像...")
    
    # 创建 huggingface 配置目录
    hf_home = os.path.expanduser("~/.huggingface")
    os.makedirs(hf_home, exist_ok=True)
    
    # 写入配置
    config_content = """[inference]
api_url = https://hf-mirror.com
"""
    
    config_file = os.path.join(hf_home, "hub", "config.yaml")
    os.makedirs(os.path.dirname(config_file), exist_ok=True)
    
    with open(config_file, "w") as f:
        f.write(config_content)
    
    print(f"✅ 已配置 Hugging Face 镜像: {config_file}")
    

if __name__ == "__main__":
    fix_model_download()
    
    # 可选：自动配置镜像
    response = input("\n是否自动配置 Hugging Face 镜像? (y/n): ")
    if response.lower() == 'y':
        setup_huggingface_mirror()
