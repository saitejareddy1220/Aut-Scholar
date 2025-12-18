"""Regression tests for GET /runs/{run_id} endpoint"""

import pytest
from sqlalchemy import select


@pytest.mark.asyncio
async def test_get_run_with_missing_metrics(test_client, test_db):
    """Test that GET /runs/{id} returns 200 even with no metrics"""
    from packages.core.models import ResearchRun
    
    # Create run with no metrics
    run = ResearchRun(
        goal="test run with no metrics",
        status="pending",
        progress=0.0,
        config={}
    )
    test_db.add(run)
    await test_db.commit()
    await test_db.refresh(run)
    
    # Test endpoint
    response = await test_client.get(f"/runs/{run.id}")
    assert response.status_code == 200
    
    data = response.json()
    assert data["run_id"] == run.id
    assert data["status"] == "pending"
    assert data["progress"] == 0.0
    assert "metrics" in data
    # All metric fields should have default values
    assert data["metrics"]["papers_discovered"] == 0
    assert data["metrics"]["papers_fetched"] == 0


@pytest.mark.asyncio
async def test_get_run_with_legacy_metrics(test_client, test_db):
    """Test that GET /runs/{id} handles legacy/unknown metric names gracefully"""
    from packages.core.models import ResearchRun, RunMetric
    
    # Create run
    run = ResearchRun(
        goal="test run with legacy metrics",
        status="completed",
        progress=100.0,
        config={}
    )
    test_db.add(run)
    await test_db.flush()
    
    # Add metrics with legacy/unknown stage or name
    legacy_metrics = [
        RunMetric(run_id=run.id, stage="RANKCLUSTER", name="test", value=1.0),
        RunMetric(run_id=run.id, stage="WEIRD_OLD_STAGE", name="foo", value=2.0),
        RunMetric(run_id=run.id, stage="rank-cluster", name="bar", value=3.0),
    ]
    for metric in legacy_metrics:
        test_db.add(metric)
    
    await test_db.commit()
    await test_db.refresh(run)
    
    # Test endpoint - should NOT crash
    response = await test_client.get(f"/runs/{run.id}")
    assert response.status_code == 200
    
    data = response.json()
    assert data["run_id"] == run.id
    assert data["status"] == "completed"
    # Should handle unknown metrics gracefully


@pytest.mark.asyncio
async def test_get_run_response_has_required_fields(test_client, test_db):
    """Test that GET /runs/{id} response includes all required fields"""
    from packages.core.models import ResearchRun
    
    run = ResearchRun(
        goal="test required fields",
        status="running",
        progress=50.0,
        config={"max_papers": 10}
    )
    test_db.add(run)
    await test_db.commit()
    await test_db.refresh(run)
    
    response = await test_client.get(f"/runs/{run.id}")
    assert response.status_code == 200
    
    data = response.json()
    # Required fields
    assert "run_id" in data
    assert "status" in data
    assert "progress" in data
    assert "goal" in data
    assert "metrics" in data
    assert data["run_id"] == run.id
    assert data["status"] == "running"
    assert data["progress"] == 50.0
    assert data["goal"] == "test required fields"
