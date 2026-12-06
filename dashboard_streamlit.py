"""
Streamlit Dashboard for Job & Learning Agent
Run: streamlit run dashboard_streamlit.py
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.models import get_db, init_db
from src.config import load_config
from src.scheduler import scheduler
from src.connectors import get_connector
from src.intelligence import score_jobs

st.set_page_config(page_title="Job & Learning Agent", page_icon="🤖", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    .metric-card { background: #f0f2f6; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; }
    .job-card { border: 1px solid #ddd; border-radius: 0.5rem; padding: 1rem; margin: 0.5rem 0; }
    .verdict-go { border-left: 5px solid #28a745; }
    .verdict-no { border-left: 5px solid #dc3545; }
    .verdict-pending { border-left: 5px solid #ffc107; }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_connection():
    init_db()
    return get_db()

def load_data():
    conn = get_connection()
    companies = pd.read_sql("SELECT name, display_name, category, region, is_active, last_fetched, fetch_error_count FROM companies WHERE is_active=1", conn)
    jobs = pd.read_sql("SELECT j.*, c.name as company_name, c.category as company_category FROM jobs j JOIN companies c ON j.company_id = c.id ORDER BY j.fetched_at DESC", conn)
    scores = pd.read_sql("SELECT js.*, j.title, j.url, j.location, j.workplace_type, j.company_id, c.name as company_name, c.category as company_category FROM job_scores js JOIN jobs j ON js.job_id = j.id JOIN companies c ON j.company_id = c.id ORDER BY js.score DESC", conn)
    apps = pd.read_sql("SELECT a.*, j.title, j.url, j.location, c.name as company_name FROM applications a JOIN jobs j ON a.job_id = j.id JOIN companies c ON j.company_id = c.id ORDER BY a.applied_at DESC NULLS LAST", conn)
    dgt = pd.read_sql("SELECT * FROM dgt_sessions ORDER BY started_at DESC", conn)
    spanish = pd.read_sql("SELECT * FROM spanish_progress ORDER BY date DESC", conn)
    events = pd.read_sql("SELECT * FROM events ORDER BY created_at DESC LIMIT 100", conn)
    return {'companies': companies, 'jobs': jobs, 'scores': scores, 'apps': apps, 'dgt': dgt, 'spanish': spanish, 'events': events}

def main():
    st.title("🤖 Job & Learning Agent Dashboard")

    with st.sidebar:
        st.header("Controls")
        if st.button("🔄 Refresh Data", use_container_width=True): st.cache_data.clear(); st.rerun()
        if st.button("⚡ Fetch Jobs Now", use_container_width=True):
            with st.spinner("Fetching..."):
                for name in ["mobility_es", "mobility_eu", "marketplace_es", "marketplace_eu", "ett_es"]:
                    scheduler.trigger_now(name)
            st.success("Fetch triggered!"); st.rerun()
        st.divider()
        workflow_filter = st.multiselect("Filter Workflows", ["mobility_es", "mobility_eu", "marketplace_es", "marketplace_eu", "ett_es"], default=["mobility_es", "mobility_eu", "marketplace_es", "marketplace_eu", "ett_es"])
        verdict_filter = st.multiselect("Filter Verdict", ["GO", "NO_GO", "PENDING"], default=["GO", "NO_GO", "PENDING"])
        st.divider()
        config = load_config()
        st.caption(f"Location: {config['location']['city']}, {config['location']['country']}"); st.caption(f"Radius: {config['location']['radius_km']} km"); st.caption(f"Min Score: {config['filters']['min_score']}"); st.caption(f"LLM: {config['llm']['provider']}")

    data = load_data()
    scores_df = data['scores']
    if workflow_filter: scores_df = scores_df[scores_df['company_category'].isin([w.replace('_es','').replace('_eu','') for w in workflow_filter])]
    if verdict_filter: scores_df = scores_df[scores_df['verdict'].isin(verdict_filter)]

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1: st.metric("Companies", len(data['companies']))
    with col2: st.metric("Jobs Fetched", len(data['jobs']))
    with col3: go_count = len(data['scores'][data['scores']['verdict'] == 'GO']); st.metric("✅ GO Jobs", go_count)
    with col4: st.metric("📤 Applications", len(data['apps']))
    with col5: avg_score = data['scores']['score'].mean() if len(data['scores']) > 0 else 0; st.metric("Avg Score", f"{avg_score:.0f}")

    tab1, tab2, tab3, tab4, tab5 = st.tabs(["🎯 Job Hunting", "🏍️ DGT Learning", "🇪🇸 Spanish", "📋 Applications", "⚙️ System"])

    with tab1:
        st.subheader("Job Listings")
        col1, col2 = st.columns(2)
        with col1:
            verdict_counts = data['scores']['verdict'].value_counts()
            if len(verdict_counts) > 0:
                fig = px.pie(values=verdict_counts.values, names=verdict_counts.index, title="Verdict Distribution", color=verdict_counts.index, color_discrete_map={'GO':'#28a745', 'NO_GO':'#dc3545', 'PENDING':'#ffc107'}); st.plotly_chart(fig, use_container_width=True)
        with col2:
            company_counts = data['jobs']['company_name'].value_counts().head(10); fig = px.bar(x=company_counts.values, y=company_counts.index, orientation='h', title="Jobs by Company"); st.plotly_chart(fig, use_container_width=True)
        st.divider(); st.subheader("Scored Jobs")
        for _, row in scores_df.iterrows():
            verdict_class = f"verdict-{row['verdict'].lower()}" if row['verdict'] in ['GO', 'NO_GO'] else "verdict-pending"
            st.markdown(f"<div class='job-card {verdict_class}'><h4>{row['title']} @ {row['company_name']}</h4><p><b>Location:</b> {row['location'] or 'Remote'} | <b>Type:</b> {row['workplace_type']} | <b>Score:</b> {row['score']}/100 | <b>Verdict:</b> {row['verdict']}</p></div>", unsafe_allow_html=True)
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1: 
                if st.button(f"🔗 Open", key=f"open_{row['job_id']}"): st.write(f"URL: {row['url']}")
            with col2: 
                if row['verdict'] == 'GO' and st.button(f"📝 Tailor", key=f"tailor_{row['job_id']}"): st.info("Resume tailoring would run here")
            with col3: 
                with st.expander("Reasoning"):
                    st.write(row['reasoning'] or "No reasoning")
                    if row['matched_skills']: st.write(f"**Matched:** {row['matched_skills']}")
                    if row['missing_skills']: st.write(f"**Missing:** {row['missing_skills']}")

    with tab2:
        st.subheader("DGT License Preparation")
        dgt_df = data['dgt']
        if len(dgt_df) == 0: 
            st.info("No DGT sessions yet.")
            if st.button("📝 Generate Daily Quiz"): st.success("Quiz generated!")
        else:
            col1, col2, col3 = st.columns(3); 
            with col1: st.metric("Total Sessions", len(dgt_df))
            with col2: st.metric("Average Score", f"{dgt_df['score'].mean():.1f}%")
            with col3: st.metric("Best Score", f"{dgt_df['score'].max():.1f}%")
            if len(dgt_df) > 0:
                fig = px.line(dgt_df.sort_values('started_at'), x='started_at', y='score', color='license_type', title="Score Progress", markers=True); fig.add_hline(y=90, line_dash="dash", line_color="green", annotation_text="Pass (90%)"); st.plotly_chart(fig, use_container_width=True)
            st.dataframe(dgt_df[['license_type', 'mode', 'score', 'total_questions', 'correct_answers', 'started_at']].head(10))
            col1, col2 = st.columns(2); 
            with col1: 
                if st.button("🏍️ Motorcycle Practice", use_container_width=True): st.info("Starting...")
            with col2: 
                if st.button("🚗 Car Practice", use_container_width=True): st.info("Starting...")

    with tab3:
        st.subheader("Spanish Learning (A1 → B2)")
        spanish_df = data['spanish']
        if len(spanish_df) == 0: 
            st.info("No Spanish progress yet.")
        else:
            col1, col2, col3, col4 = st.columns(4); 
            with col1: st.metric("Active Days", len(spanish_df))
            with col2: st.metric("Total Speaking", f"{spanish_df['speaking_minutes'].sum()} min")
            with col3: st.metric("Vocab Reviewed", spanish_df['vocab_reviewed'].sum())
            with col4: st.metric("Max Streak", f"🔥 {spanish_df['streak_days'].max()} days")
            if len(spanish_df) > 0: 
                fig = px.bar(spanish_df.sort_values('date'), x='date', y='streak_days', title="Daily Streak", color='streak_days', color_continuous_scale='YlOrRd'); st.plotly_chart(fig, use_container_width=True)
            st.dataframe(spanish_df[['date', 'speaking_minutes', 'vocab_reviewed', 'new_words_learned', 'grammar_exercises', 'streak_days']].head(14))
            col1, col2, col3 = st.columns(3); 
            with col1: 
                if st.button("🗣️ Speaking Practice", use_container_width=True): st.info("Starting...")
            with col2: 
                if st.button("📖 Vocab Review", use_container_width=True): st.info("Starting...")
            with col3: 
                if st.button("🎧 Listening", use_container_width=True): st.info("Starting...")

    with tab4:
        st.subheader("Application Tracking")
        apps_df = data['apps']
        if len(apps_df) == 0: 
            st.info("No applications yet.")
        else:
            status_order = ['NEW', 'APPLIED', 'INTERVIEW', 'OFFER', 'REJECTED', 'WITHDRAWN', 'NO_RESPONSE']
            status_counts = apps_df['status'].value_counts().reindex(status_order, fill_value=0)
            colors = {'NEW':'#6c757d', 'APPLIED':'#007bff', 'INTERVIEW':'#17a2b8', 'OFFER':'#28a745', 'REJECTED':'#dc3545', 'WITHDRAWN':'#6c757d', 'NO_RESPONSE':'#ffc107'}
            cols = st.columns(len(status_order))
            for i, (status, count) in enumerate(status_counts.items()):
                with cols[i]:
                    st.markdown(f"<div style='background:{colors.get(status, '#6c757d')}; color:white; padding:1rem; border-radius:0.5rem; text-align:center;'><h3>{count}</h3><p>{status}</p></div>", unsafe_allow_html=True)
            st.dataframe(apps_df[['title', 'company_name', 'location', 'status', 'applied_at', 'follow_up_date']].head(20))
            upcoming = apps_df[(apps_df['follow_up_date'].notna()) & (pd.to_datetime(apps_df['follow_up_date']) >= pd.Timestamp.now()) & (~apps_df['status'].isin(['OFFER', 'REJECTED', 'WITHDRAWN']))].sort_values('follow_up_date')
            if len(upcoming) > 0:
                st.subheader("⏰ Upcoming Follow-ups")
                for _, row in upcoming.head(5).iterrows():
                    days_left = (pd.to_datetime(row['follow_up_date']) - pd.Timestamp.now()).days
                    st.warning(f"**{row['title']}** @ {row['company_name']} - Follow up in {days_left} days ({row['follow_up_date']})")

    with tab5:
        st.subheader("System Health")
        conn = get_connection(); health = pd.read_sql("SELECT * FROM connector_health", conn); 
        if len(health) > 0: st.dataframe(health[['connector_name', 'last_success', 'total_fetches', 'successful_fetches', 'consecutive_failures', 'last_error']])
        events_df = data['events']; 
        if len(events_df) > 0: 
            st.subheader("Recent Events")
            st.dataframe(events_df[['workflow', 'event_type', 'message', 'level', 'created_at']].head(20))
        jobs_status = scheduler.get_job_status(); 
        if jobs_status: st.dataframe(pd.DataFrame(jobs_status))

if __name__ == "__main__":
    main()