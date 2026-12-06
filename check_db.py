from src.models import get_db

conn = get_db()
jobs = conn.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]
scores = conn.execute('SELECT COUNT(*) FROM job_scores').fetchone()[0]
go = conn.execute("SELECT COUNT(*) FROM job_scores WHERE verdict='GO'").fetchone()[0]
print('Jobs:', jobs, 'Scored:', scores, 'GO:', go)

go_jobs = conn.execute("SELECT j.title, c.name, js.score, js.verdict, j.url FROM job_scores js JOIN jobs j ON js.job_id=j.id JOIN companies c ON j.company_id=c.id WHERE js.verdict='GO'").fetchall()
for job in go_jobs:
    print('  GO:', job[0], '@', job[1], '(score:', job[2], ')')