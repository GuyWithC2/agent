from src.models import get_db
from src.intelligence import JobScorer
from src.config import load_config
import json

config = load_config()
scorer = JobScorer(config)
conn = get_db()

jobs = conn.execute('SELECT j.*, c.name as company FROM jobs j JOIN companies c ON j.company_id = c.id').fetchall()

for job in jobs:
    job_dict = dict(job)
    job_dict['company'] = job_dict.pop('company')
    job_dict['id'] = job_dict['id']
    
    result = scorer.score_job(job_dict)
    
    # Ensure reasoning is string
    reasoning = result['reasoning']
    if isinstance(reasoning, list):
        reasoning = '; '.join(reasoning)
    
    matched = result['matched_skills']
    if isinstance(matched, str):
        matched = json.loads(matched)
    missing = result['missing_skills']
    if isinstance(missing, str):
        missing = json.loads(missing)
    
    conn.execute('''
        INSERT OR REPLACE INTO job_scores (job_id, score, rule_score, vector_score, llm_score, verdict, reasoning, matched_skills, missing_skills)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (result['job_id'], result['score'], result['rule_score'], result['vector_score'], result['llm_score'],
          result['verdict'], reasoning, json.dumps(matched), json.dumps(missing)))
    
    print('Scored: ' + job_dict['title'] + ' @ ' + job_dict['company'] + ' = ' + str(result['score']) + ' (' + result['verdict'] + ')')

conn.commit()
conn.close()
print('Scoring complete!')