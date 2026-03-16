
import pymysql

def check_count():
    try:
        conn = pymysql.connect(
            host='localhost',
            user='root',
            password='123456',
            database='ai_knowledge_1',
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        with conn.cursor() as cursor:
            cursor.execute("SELECT count(*) as count FROM documents")
            result = cursor.fetchone()
            print(f"Current document count in ai_knowledge_1.documents: {result['count']}")
            
            cursor.execute("SELECT count(*) as count FROM doc_chunks")
            result = cursor.fetchone()
            print(f"Current chunk count in ai_knowledge_1.doc_chunks: {result['count']}")
            
            # Also check if there are other databases confusingly named
            cursor.execute("SHOW DATABASES LIKE 'ai_knowledge_%'")
            dbs = cursor.fetchall()
            print("Found similar databases:", [d['Database (ai_knowledge_%)'] for d in dbs])

        conn.close()
    except Exception as e:
        print(f"Error connecting to database: {e}")

if __name__ == "__main__":
    check_count()
