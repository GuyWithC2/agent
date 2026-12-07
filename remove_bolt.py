from src.models import get_db

conn = get_db()
# First delete jobs for bolt
bolt_company = conn.execute('SELECT id FROM companies WHERE name = ?', ('bolt',)).fetchone()
if bolt_company:
    bolt_id = bolt_company['id']
    conn.execute('DELETE FROM jobs WHERE company_id = ?', (bolt_id,))
    conn.execute('DELETE FROM companies WHERE id = ?', (bolt_id,))
    conn.commit()
    print('Removed Bolt from database')
else:
    print('Bolt not found in companies')

# Verify
companies = conn.execute('SELECT name FROM companies WHERE category = "mobility"').fetchall()
print('Mobility companies:', [c['name'] for c in companies])