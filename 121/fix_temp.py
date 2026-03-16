import re

# 读取文件
with open('web_browser.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 修复删除按钮
pattern = r'<button class="btn btn-small btn-delete" onclick="deleteDoc\(\$\{doc\.id\}, [^"]+"\)">🗑️</button>'
replacement = '<button class="btn btn-small btn-delete" onclick="deleteDoc(${doc.id})" title="删除">🗑️</button>'

content = re.sub(pattern, replacement, content)

# 写回文件
with open('web_browser.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("修复完成！")
