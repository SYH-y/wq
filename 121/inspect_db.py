import pymysql

conn = pymysql.connect(host='localhost', user='root', password='123456', database='ai_knowledge_1', cursorclass=pymysql.cursors.DictCursor)
c = conn.cursor()

c.execute('SHOW TABLES')
tables = [list(r.values())[0] for r in c.fetchall()]

schema = {}
for t in tables:
    c.execute(f'DESCRIBE `{t}`')
    schema[t] = c.fetchall()

for t, cols in schema.items():
    print(f'\n{"="*60}')
    print(f'TABLE: {t}')
    print(f'{"="*60}')
    print(f'{"列名":<28} {"类型":<28} {"可空":<6} {"键":<6} {"默认值"}')
    print('-'*80)
    for col in cols:
        default = str(col['Default']) if col['Default'] is not None else 'NULL'
        extra = col.get('Extra', '')
        print(f"{col['Field']:<28} {col['Type']:<28} {col['Null']:<6} {col['Key']:<6} {default}  {extra}")

print('\n' + '='*60)
print('行数统计')
print('='*60)
for t in tables:
    c.execute(f'SELECT COUNT(*) as n FROM `{t}`')
    n = c.fetchone()['n']
    print(f'  {t:<30} {n:>10} 行')

conn.close()
