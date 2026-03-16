
import pymysql

def check_schema():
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
            cursor.execute("DESCRIBE documents")
            columns = cursor.fetchall()
            print("Columns in 'documents' table:")
            for col in columns:
                print(f" - {col['Field']} ({col['Type']})")

        conn.close()
    except Exception as e:
        print(f"Error connecting to database: {e}")

if __name__ == "__main__":
    check_schema()
