# Demo Script - Aut Scholar

**3-5 Minute Screen Recording Walkthrough**

## Setup (Pre-Recording)

Before starting the recording:

1. **Start all services**:
   ```bash
   docker-compose up -d
   # Wait 30 seconds for services to be ready
   ```

2. **Verify services are healthy**:
   ```bash
   curl http://localhost:8000/health
   ```

3. **Clear browser cache** (for clean UI experience)

4. **Prepare talking points** and **practice timing**

---

## Recording Script (5 minutes)

### **00:00 - 00:30** | Introduction

**Screen**: Desktop or terminal

**Script**:
> "Hello! I'm going to demonstrate Aut Scholar, a self-initiated research agent that autonomously discovers, ranks, and analyzes academic papers.
> 
> The system uses FastAPI for the backend, Celery for async job processing, and Streamlit for the UI. It fetches papers from arXiv and Semantic Scholar, then uses machine learning to rank and cluster them."

**Action**: Show architecture diagram or project structure in IDE

---

### **00:30 - 01:30** | Create Research Run

**Screen**: Navigate to http://localhost:8501

**Script**:
> "Let's start by creating a new research run. I'll search for recent advances in quantum computing for cryptography."

**Actions**:
1. Fill in form:
   - **Goal**: "Survey recent advances in quantum computing for cryptography"
   - **Max Papers**: 30
   - **Sources**: Select both arXiv and Semantic Scholar
   - **Focus Areas**: "QKD, lattice cryptography, post-quantum"

2. Click "Start Research"

> "The system creates a database record and enqueues a Celery task for background processing."

**Screen**: Auto-navigate to Progress page

---

### **01:30 - 02:30** | Monitor Progress

**Screen**: Progress Timeline page (auto-refreshing)

**Script**:
> "Now we're on the progress timeline. The page auto-refreshes every 5 seconds while the pipeline is running.
>
> Watch as the progress bar moves through each stage:
> - Discovery: Fetching from APIs
> - Ranking: Computing relevance scores
> - Tagging: Classifying papers
> - Clustering: Grouping by theme
> - Gap Analysis: Identifying missing topics"

**Actions**:
- Let it run for 20-30 seconds
- Point out key metrics appearing:
  - Papers discovered: 45
  - Papers ranked: 45
  - Papers tagged: 20
  - Clusters: 5
- **Note**: If too slow, speed up video 2x in editing

---

### **02:30 - 03:30** | Browse Ranked Papers

**Screen**: Click "Papers" in sidebar once completed

**Script**:
> "Now let's look at the ranked papers. Each paper has a final score combining three factors:
> - Relevance: Semantic similarity to our query
> - Recency: More recent papers score higher
> - Citations: Popularity indicator"

**Actions**:
1. Show first paper card (expand it):
   - Highlight score breakdown
   - Show abstract preview
   - Click paper URL link (opens in new tab)
   
2. Demonstrate pagination:
   - Change page size to 50
   - Navigate to page 2

---

### **03:30 - 04:15** | View Metrics

**Screen**: Click "Metrics" in sidebar

**Script**:
> "The metrics panel shows detailed performance data:
> - Paper statistics: 45 fetched, 38 unique after deduplication
> - Pipeline timing: Total 125 seconds
>   - Discovery took 28 seconds
>   - Ranking took 4 seconds
> - Cache hit rate: 73% (reducing API calls)
> - 5 clusters created, 3 research gaps identified"

**Actions**:
- Scroll through all metric sections
- Pause on interesting numbers (cache hit rate, timings)

---

### **04:15 - 04:45** | Download Report

**Screen**: Click "Report" in sidebar

**Script**:
> "Finally, the system generates a comprehensive markdown report with:
> - Executive summary
> - Top-ranked papers
> - Key findings from clusters
> - Identified research gaps"

**Actions**:
1. Scroll through markdown preview
2. Click "Download Markdown Report" button
3. Show downloaded file in finder/explorer
4. (Optional) Open in VS Code to show formatting

---

### **04:45 - 05:00** | API Demo (Optional)

**Screen**: Terminal or Postman

**Script**:
> "For programmatic access, the FastAPI service provides REST endpoints. Let me quickly show the API docs."

**Actions**:
1. Navigate to http://localhost:8000/docs
2. Quick scroll through endpoints
3. (Optional) Show GET /runs/{id} response with full metrics

---

### **05:00 - 05:15** | Conclusion

**Screen**: Return to UI or show architecture diagram

**Script**:
> "That's Aut Scholar! A production-ready system for automated research discovery with:
> - Multi-source discovery
> - ML-based ranking
> - Semantic clustering
>- Comprehensive metrics
> 
> The code is open source, fully tested, and production-ready with Docker Compose.
> 
> Thanks for watching!"

**Action**: Show GitHub repo link or fade to black

---

## Editing Notes

### Post-Production

1. **Speed up slow sections**: 1.5-2x for progress monitoring
2. **Add text overlays** for key points:
   - "45 papers discovered"
   - "MRR@10: 0.513"
   - "73% cache hit rate"
3. **Add background music** (soft, non-intrusive)
4. **Add intro/outro cards**:
   - Title: "Aut Scholar - Demo"
   - End: GitHub link + contact info

### Timing Buffer

If running short (< 4 min):
- Expand on API demo
- Show more paper details
- Demonstrate inquiry feature

If running long (> 5.5 min):
- Cut some metric scrolling
- Speed up progress section more
- Combine browse + report sections

---

## Troubleshooting

**If services aren't ready**:
- Check `docker-compose ps`
- Wait for all health checks to pass
- Verify `make migrate-up` ran successfully

**If pipeline is too slow**:
- Reduce `max_papers` to 10-15
- Use only arXiv (faster than S2)
- Pre-warm cache with test run

**If UI doesn't load**:
- Clear browser cache
- Restart Streamlit: `streamlit run apps/ui/main.py`
- Check API is responding: `curl http://localhost:8000/health`

---

## Recording Tools

**Recommended**:
- **OBS Studio** (free, cross-platform)
- **QuickTime** (Mac)
- **Camtasia** (paid, professional)

**Settings**:
- Resolution: 1920x1080 (1080p)
- Frame rate: 30 fps
- Audio: Clear microphone, minimal background noise
- Cursor: Highlight on click

---

**Total Duration**: 5:00 ± 0:15 minutes
**Target Audience**: Developers, researchers, ML engineers
**Tone**: Professional, technical, concise
