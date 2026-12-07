from src.models import get_db

conn = get_db()
conn.execute('DELETE FROM companies WHERE name = ?', ('bolt',))
conn.commit()
print('Bolt removed from companies')

companies = conn.execute('SELECT name FROM companies WHERE category = "mobility"').fetchall()
print('Mobility:', [c['name'] for c in companies])