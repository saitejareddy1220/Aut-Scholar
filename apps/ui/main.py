"""Streamlit UI for Aut Scholar Research Agent"""

import os
import time
from typing import Dict, List, Optional

import requests
import streamlit as st

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

# Page config
st.set_page_config(
    page_title="Aut Scholar",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown(
    """
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .stage-completed {
        color: #28a745;
    }
    .stage-running {
        color: #007bff;
    }
    .stage-pending {
        color: #6c757d;
    }
    .paper-score {
        font-weight: bold;
        color: #007bff;
    }
</style>
""",
    unsafe_allow_html=True,
)


# =============== API Helper Functions ===============


def create_run(
    goal: str, max_papers: int, sources: List[str], focus_areas: List[str]
) -> Optional[Dict]:
    """Create a new research run"""
    try:
        response = requests.post(
            f"{API_BASE_URL}/runs",
            json={
                "goal": goal,
                "max_papers": max_papers,
                "sources": sources,
                "focus_areas": focus_areas,
            },
            timeout=10,
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Failed to create run: {e}")
        return None


def get_run_status(run_id: int) -> Optional[Dict]:
    """Get run status and progress"""
    try:
        response = requests.get(f"{API_BASE_URL}/runs/{run_id}", timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Failed to get run status: {e}")
        return None


def get_run_papers(run_id: int, page: int = 1, page_size: int = 20) -> Optional[Dict]:
    """Get ranked papers for a run"""
    try:
        response = requests.get(
            f"{API_BASE_URL}/runs/{run_id}/papers",
            params={"page": page, "page_size": page_size},
            timeout=10,
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Failed to get papers: {e}")
        return None


def get_run_report(run_id: int) -> Optional[Dict]:
    """Get research report"""
    try:
        response = requests.get(f"{API_BASE_URL}/runs/{run_id}/report", timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        if "425" in str(e):
            st.warning("Report not yet available. Run is still in progress.")
        else:
            st.error(f"Failed to get report: {e}")
        return None


# =============== UI Components ===============


def render_header():
    """Render app header"""
    st.markdown('<div class="main-header">🎓 Aut Scholar</div>', unsafe_allow_html=True)
    st.markdown("*Self-Initiated Research Agent for Automated Academic Discovery*")
    st.markdown("---")


def render_create_run_form():
    """Render form to create a new research run"""
    st.header("📝 Create New Research Run")

    with st.form("create_run_form"):
        goal = st.text_area(
            "Research Goal",
            placeholder="e.g., Survey recent advances in quantum computing for cryptography",
            height=100,
            help="Describe your research question or objective (10-500 characters)",
        )

        col1, col2 = st.columns(2)

        with col1:
            max_papers = st.slider(
                "Maximum Papers",
                min_value=10,
                max_value=100,
                value=20,
                step=10,
                help="Maximum number of papers to retrieve",
            )

        with col2:
            sources = st.multiselect(
                "Data Sources",
                options=["arxiv", "semantic_scholar"],
                default=["arxiv", "semantic_scholar"],
                help="Select which sources to search",
            )

        focus_areas = st.text_input(
            "Focus Areas (comma-separated)",
            placeholder="e.g., QKD, lattice cryptography, post-quantum",
            help="Specific topics or areas to focus on",
        )

        submit = st.form_submit_button("🚀 Start Research", use_container_width=True)

        if submit:
            if not goal or len(goal) < 10:
                st.error("Please enter a research goal (at least 10 characters)")
            elif not sources:
                st.error("Please select at least one data source")
            else:
                # Parse focus areas
                focus_list = [area.strip() for area in focus_areas.split(",") if area.strip()]

                # Create run
                with st.spinner("Creating research run..."):
                    result = create_run(goal, max_papers, sources, focus_list)

                if result:
                    st.success(f"✅ Research run created! Run ID: {result['run_id']}")
                    st.session_state.current_run_id = result["run_id"]
                    st.session_state.page = "progress"
                    st.rerun()


def render_progress_timeline(run_id: int):
    """Render progress timeline for a run"""
    st.header(f"📊 Progress Timeline - Run #{run_id}")

    # Get status
    status_data = get_run_status(run_id)

    if not status_data:
        st.error("Failed to load run status")
        return

    # Status header
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        status_emoji = {
            "pending": "⏳",
            "running": "🔄",
            "completed": "✅",
            "failed": "❌",
        }.get(status_data["status"], "❓")
        st.metric("Status", f"{status_emoji} {status_data['status'].title()}")

    with col2:
        st.metric("Progress", f"{status_data['progress']:.1f}%")

    with col3:
        if status_data.get("celery_state"):
            st.metric("Task State", status_data["celery_state"])

    with col4:
        if status_data.get("metrics", {}).get("total_duration"):
            st.metric("Duration", f"{status_data['metrics']['total_duration']:.1f}s")

    # Progress bar
    st.progress(status_data["progress"] / 100)

    # Goal
    st.info(f"**Goal:** {status_data['goal']}")

    # Metrics
    if status_data.get("metrics"):
        st.subheader("📈 Key Metrics")
        metrics = status_data["metrics"]

        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.metric("Papers Discovered", metrics.get("papers_discovered", 0))
        with col2:
            st.metric("Papers Ranked", metrics.get("papers_ranked", 0))
        with col3:
            st.metric("Papers Tagged", metrics.get("papers_tagged", 0))
        with col4:
            st.metric("Clusters", metrics.get("clusters_created", 0))
        with col5:
            st.metric("Gaps Found", metrics.get("gaps_identified", 0))

    # Auto-refresh if running
    if status_data["status"] in ["pending", "running"]:
        st.info("🔄 Auto-refreshing every 5 seconds...")
        time.sleep(5)
        st.rerun()


def render_papers_table(run_id: int):
    """Render ranked papers table"""
    st.header(f"📚 Ranked Papers - Run #{run_id}")

    # Pagination controls
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        page = st.number_input("Page", min_value=1, value=1, step=1)
    with col2:
        page_size = st.selectbox("Papers per page", options=[10, 20, 50, 100], index=1)

    # Get papers
    papers_data = get_run_papers(run_id, page, page_size)

    if not papers_data:
        st.warning("No papers found or run not yet completed")
        return

    # Display info
    st.caption(
        f"Showing page {papers_data['page']} of {papers_data['total_pages']} ({papers_data['total']} total papers)"  # noqa: E501
    )

    # Render papers
    for i, paper in enumerate(papers_data["papers"], 1):
        with st.expander(f"**{(page-1)*page_size + i}. {paper['title']}**", expanded=False):
            # Metadata
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.markdown(f"**Year:** {paper.get('year', 'N/A')}")
            with col2:
                st.markdown(f"**Citations:** {paper.get('citations', 0)}")
            with col3:
                st.markdown(f"**Venue:** {paper.get('venue', 'N/A')}")
            with col4:
                if paper.get("url"):
                    st.markdown(f"[View Paper]({paper['url']})")

            # Authors
            if paper.get("authors"):
                author_names = ", ".join([a["name"] for a in paper["authors"][:5]])
                if len(paper["authors"]) > 5:
                    author_names += f" (+{len(paper['authors']) - 5} more)"
                st.markdown(f"**Authors:** {author_names}")

            # Scores
            st.markdown("**Scores:**")
            score_cols = st.columns(4)

            with score_cols[0]:
                st.metric(
                    "Relevance",
                    (
                        f"{paper.get('relevance_score', 0):.3f}"
                        if paper.get("relevance_score")
                        else "N/A"
                    ),
                )
            with score_cols[1]:
                st.metric(
                    "Recency",
                    f"{paper.get('recency_score', 0):.3f}" if paper.get("recency_score") else "N/A",
                )
            with score_cols[2]:
                st.metric(
                    "Citations",
                    (
                        f"{paper.get('citation_score', 0):.3f}"
                        if paper.get("citation_score")
                        else "N/A"
                    ),
                )
            with score_cols[3]:
                st.metric(
                    "**Final Score**",
                    f"{paper.get('final_score', 0):.3f}" if paper.get("final_score") else "N/A",
                )

            # Abstract
            if paper.get("abstract"):
                st.markdown("**Abstract:**")
                st.markdown(
                    paper["abstract"][:500] + "..."
                    if len(paper["abstract"]) > 500
                    else paper["abstract"]
                )

            # Tags
            if paper.get("tags"):
                st.markdown(f"**Tags:** {', '.join(paper['tags'])}")


def render_report_viewer(run_id: int):
    """Render research report viewer"""
    st.header(f"📄 Research Report - Run #{run_id}")

    # Get report
    report_data = get_run_report(run_id)

    if not report_data:
        return

    # Download button
    if report_data.get("markdown"):
        st.download_button(
            label="📥 Download Markdown Report",
            data=report_data["markdown"],
            file_name=f"research_report_{run_id}.md",
            mime="text/markdown",
        )

    # Tabs for different views
    tab1, tab2 = st.tabs(["📝 Markdown", "🔧 JSON Data"])

    with tab1:
        if report_data.get("markdown"):
            st.markdown(report_data["markdown"])
        else:
            st.warning("Markdown report not available")

    with tab2:
        if report_data.get("json_data"):
            st.json(report_data["json_data"])
        else:
            st.warning("JSON data not available")


def render_metrics_panel(run_id: int):
    """Render detailed metrics panel"""
    st.header(f"📊 Detailed Metrics - Run #{run_id}")

    # Get status with metrics
    status_data = get_run_status(run_id)

    if not status_data or not status_data.get("metrics"):
        st.warning("Metrics not yet available")
        return

    metrics = status_data["metrics"]

    # Paper counts
    st.subheader("📚 Paper Statistics")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Papers Fetched", metrics.get("papers_fetched", 0))
    with col2:
        st.metric("Papers Deduped", metrics.get("papers_deduped", 0))
    with col3:
        st.metric("Papers Ranked", metrics.get("papers_ranked", 0))
    with col4:
        st.metric("Papers Tagged", metrics.get("papers_tagged", 0))

    # Timing
    st.subheader("⏱️ Pipeline Timing")
    col1, col2, col3 = st.columns(3)

    with col1:
        if metrics.get("pipeline_total_seconds"):
            st.metric("Total Time", f"{metrics['pipeline_total_seconds']:.2f}s")
        if metrics.get("discover_seconds"):
            st.metric("Discovery", f"{metrics['discover_seconds']:.2f}s")

    with col2:
        if metrics.get("rank_seconds"):
            st.metric("Ranking", f"{metrics['rank_seconds']:.2f}s")
        if metrics.get("tag_seconds"):
            st.metric("Tagging", f"{metrics['tag_seconds']:.2f}s")

    with col3:
        if metrics.get("cluster_seconds"):
            st.metric("Clustering", f"{metrics['cluster_seconds']:.2f}s")
        if metrics.get("gap_analysis_seconds"):
            st.metric("Gap Analysis", f"{metrics['gap_analysis_seconds']:.2f}s")

    # Performance metrics
    st.subheader("⚡ Performance Metrics")
    col1, col2, col3 = st.columns(3)

    with col1:
        if metrics.get("cache_hit_rate") is not None:
            st.metric("Cache Hit Rate", f"{metrics['cache_hit_rate']:.1%}")

    with col2:
        if metrics.get("avg_llm_latency_ms"):
            st.metric("Avg LLM Latency", f"{metrics['avg_llm_latency_ms']:.0f}ms")

    with col3:
        if metrics.get("summary_compression_ratio"):
            st.metric("Compression Ratio", f"{metrics['summary_compression_ratio']:.3f}")

    # Clusters and gaps
    if metrics.get("clusters_created") or metrics.get("gaps_identified"):
        st.subheader("🔍 Analysis Results")
        col1, col2 = st.columns(2)

        with col1:
            st.metric("Clusters Created", metrics.get("clusters_created", 0))
        with col2:
            st.metric("Gaps Identified", metrics.get("gaps_identified", 0))


# =============== Main App ===============


def main():
    """Main app logic"""
    render_header()

    # Initialize session state
    if "page" not in st.session_state:
        st.session_state.page = "create"
    if "current_run_id" not in st.session_state:
        st.session_state.current_run_id = None

    # Sidebar navigation
    with st.sidebar:
        st.title("Navigation")

        if st.button("➕ New Run", use_container_width=True):
            st.session_state.page = "create"
            st.rerun()

        # Run selector
        if st.session_state.current_run_id:
            st.markdown("---")
            st.subheader(f"Current Run: #{st.session_state.current_run_id}")

            if st.button("📊 Progress", use_container_width=True):
                st.session_state.page = "progress"
                st.rerun()

            if st.button("📚 Papers", use_container_width=True):
                st.session_state.page = "papers"
                st.rerun()

            if st.button("📄 Report", use_container_width=True):
                st.session_state.page = "report"
                st.rerun()

            if st.button("📊 Metrics", use_container_width=True):
                st.session_state.page = "metrics"
                st.rerun()

        # API status
        st.markdown("---")
        st.caption(f"API: {API_BASE_URL}")

        try:
            response = requests.get(f"{API_BASE_URL}/health", timeout=5)
            if response.status_code == 200:
                st.success("✅ API Online")
            else:
                st.error("❌ API Error")
        except Exception:
            st.error("❌ API Offline")

    # Main content area
    if st.session_state.page == "create":
        render_create_run_form()

    elif st.session_state.page == "progress":
        if st.session_state.current_run_id:
            render_progress_timeline(st.session_state.current_run_id)
        else:
            st.warning("No run selected. Please create a new run.")

    elif st.session_state.page == "papers":
        if st.session_state.current_run_id:
            render_papers_table(st.session_state.current_run_id)
        else:
            st.warning("No run selected. Please create a new run.")

    elif st.session_state.page == "report":
        if st.session_state.current_run_id:
            render_report_viewer(st.session_state.current_run_id)
        else:
            st.warning("No run selected. Please create a new run.")

    elif st.session_state.page == "metrics":
        if st.session_state.current_run_id:
            render_metrics_panel(st.session_state.current_run_id)
        else:
            st.warning("No run selected. Please create a new run.")


if __name__ == "__main__":
    main()
