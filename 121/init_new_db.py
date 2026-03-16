import pymysql

def clone_database(src_db='ai_knowledge_1', dest_db='ai_knowledge_2'):
    print(f"🔄 准备从 {src_db} 复制表结构到 {dest_db}...")
    
    # 连接到 MySQL 服务器
    conn = pymysql.connect(
        host='localhost',
        user='root',
        password='123456',
        charset='utf8mb4'
    )
    
    try:
        with conn.cursor() as cursor:
            # 1. 创建新数据库
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {dest_db} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            print(f"✅ 成功创建/确认目标数据库: {dest_db}")
            
            # 2. 获取源数据库中的所有表
            cursor.execute(f"USE {src_db}")
            cursor.execute("SHOW TABLES")
            tables = [row[0] for row in cursor.fetchall()]
            
            if not tables:
                print(f"⚠️ 源数据库 {src_db} 中没有找到任何表。")
                return
            
            print(f"📋 源数据库共有 {len(tables)} 张表: {', '.join(tables)}")
            
            # 3. 在目标数据库中创建相同结构的表
            cursor.execute(f"USE {dest_db}")
            
            for table in tables:
                # 获取创建表的 SQL 语句
                cursor.execute(f"SHOW CREATE TABLE {src_db}.{table}")
                create_stmt = cursor.fetchone()[1]
                
                # 在新数据库中执行创建语句 (如果是新建)
                try:
                    cursor.execute(f"CREATE TABLE IF NOT EXISTS `{table}` LIKE {src_db}.`{table}`")
                    print(f"   - 表 {table} 结构同步成功")
                except Exception as e:
                    print(f"   ❌ 表 {table} 同步失败: {e}")
            
            print(f"\n🎉 复制完成！数据库 {dest_db} 的表结构已与 {src_db} 保持一致。")
            
    finally:
        conn.close()

if __name__ == '__main__':
    clone_database('ai_knowledge_1', 'ai_knowledge_2')
