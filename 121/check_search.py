import sys
sys.path.append(r'd:\VScode\121')

import pymysql
conn = pymysql.connect(host='localhost', user='root', password='123456', database='ai_knowledge_1', cursorclass=pymysql.cursors.DictCursor)

with conn.cursor() as cursor:
    cursor.execute("SELECT COUNT(*) as total FROM documents")
    print("Documents:", cursor.fetchone())
    
    cursor.execute("SELECT COUNT(*) as total FROM doc_chunks WHERE embedding IS NOT NULL")
    print("Chunks WITH embedding:", cursor.fetchone())
    
    cursor.execute("SELECT COUNT(*) as total FROM doc_chunks WHERE embedding IS NULL")
    print("Chunks WITHOUT embedding:", cursor.fetchone())

    cursor.execute("SELECT id, document_id, LENGTH(embedding) as emb_len FROM doc_chunks WHERE embedding IS NOT NULL LIMIT 3")
    print("Sample chunks:", cursor.fetchall())

conn.close()
