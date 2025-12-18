"""Test API endpoint serialization and report generation"""

import json
import pytest
from sqlalchemy import select


@pytest.mark.asyncio
async def test_run_papers_serialization_semantic_scholar_authors(test_client, test_db):
    """Test that papers endpoint handles Semantic Scholar author dict format"""
    from packages.core.models import Paper, ResearchRun, RunPaper
    
    # Create test run
    run = ResearchRun(goal="test", status="completed", progress=100, config={})
    test_db.add(run)
    await test_db.flush()
    
    # Create paper with Semantic Scholar author format (dict)
    paper = Paper(
        title="Test Paper",
        abstract="Test abstract",
        source="semantic_scholar",
        url="https://example.com",
        raw_json={
            "authors": [
                {"authorId": "123", "name": "John Doe"},
                {"authorId": "456", "name": "Jane Smith"}
            ]
        }
    )
    test_db.add(paper)
    await test_db.flush()
    
    # Link paper to run
    run_paper = RunPaper(
        run_id=run.id,
        paper_id=paper.id,
        final_score=0.8
    )
    test_db.add(run_paper)
    await test_db.commit()
    
    # Test API endpoint
    response = await test_client.get(f"/runs/{run.id}/papers")
    assert response.status_code == 200
    
    data = response.json()
    assert len(data["papers"]) == 1
    assert data["papers"][0]["authors"][0]["name"] == "John Doe"
    assert data["papers"][0]["authors"][1]["name"] == "Jane Smith"


@pytest.mark.asyncio
async def test_run_papers_serialization_string_authors(test_client, test_db):
    """Test that papers endpoint handles string author format (arXiv)"""
    from packages.core.models import Paper, ResearchRun, RunPaper
    
    # Create test run
    run = ResearchRun(goal="test", status="completed", progress=100, config={})
    test_db.add(run)
    await test_db.flush()
    
    # Create paper with string author format
    paper = Paper(
        title="Test Paper 2",
        abstract="Test abstract 2",
        source="arxiv",
        url="https://arxiv.org/abs/123",
        raw_json={
            "authors": ["Alice Johnson", "Bob Wilson"]
        }
    )
    test_db.add(paper)
    await test_db.flush()
    
    # Link paper to run
    run_paper = RunPaper(
        run_id=run.id,
        paper_id=paper.id,
        final_score=0.9
    )
    test_db.add(run_paper)
    await test_db.commit()
    
    # Test API endpoint
    response = await test_client.get(f"/runs/{run.id}/papers")
    assert response.status_code == 200
    
    data = response.json()
    assert len(data["papers"]) == 1
    assert data["papers"][0]["authors"][0]["name"] == "Alice Johnson"
    assert data["papers"][0]["authors"][1]["name"] == "Bob Wilson"


@pytest.mark.asyncio
async def test_report_persisted_and_retrievable(test_client, test_db):
    """Test that report is saved to DB and retrievable via API"""
    from packages.core.models import ResearchRun, RunReport
    
    # Create test run
    run = ResearchRun(goal="test report", status="completed", progress=100, config={})
    test_db.add(run)
    await test_db.flush()
    
    # Create report
    report = RunReport(
        run_id=run.id,
        report_markdown="# Test Report\n\nThis is a test report.",
        report_json={"test": "data"}
    )
    test_db.add(report)
    await test_db.commit()
    
    # Test API endpoint
    response = await test_client.get(f"/runs/{run.id}/report")
    assert response.status_code == 200
    
    data = response.json()
    assert "report_markdown" in data
    assert "Test Report" in data["report_markdown"]
    assert data["report_json"]["test"] == "data"
