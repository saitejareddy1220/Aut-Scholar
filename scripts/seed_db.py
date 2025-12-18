#!/usr/bin/env python3
"""Seed database with sample data for testing."""

import asyncio
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from packages.core.config import settings
from packages.core.database import Base, ResearchRun, Paper, RunPaper, RunReport, RunMetric


async def seed_database():
    """Populate database with sample research runs and papers."""
    print("🌱 Seeding database...")
    
    # Create engine
    db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(db_url, echo=False)
    
    # Create session factory
    async_session_maker = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session_maker() as session:
        # Check if already seeded
        result = await session.execute(select(ResearchRun))
        if result.scalars().first():
            print("ℹ️  Database already seeded")
            return
        
        # Create sample research runs
        print(" Creating research runs...")
        run1 = ResearchRun(
            goal="Survey recent advances in quantum computing for cryptography",
            status="completed",
            progress=100.0,
            config={"max_papers": 50, "sources": ["arxiv", "semantic_scholar"]},
            created_at=datetime.now(timezone.utc),
        )
        run2 = ResearchRun(
            goal="Investigate transformer architectures for time series forecasting",
           status="running",
            progress=65.0,
            config={"max_papers": 30, "sources": ["arxiv"]},
            created_at=datetime.now(timezone.utc),
        )
        
        session.add_all([run1, run2])
        await session.flush()
        
        # Create sample papers
        print("📄 Creating papers...")
        papers_data = [
            {
                "title": "Quantum Key Distribution Using Entangled Photons",
                "abstract": "We present a novel approach to quantum key distribution leveraging multi-photon entanglement for enhanced security in cryptographic protocols.",
                "year": 2023,
                "source": "arxiv",
                "url": "https://arxiv.org/abs/2301.12345",
                "citations": 45,
            },
            {
                "title": "Post-Quantum Cryptographic Algorithms: A Comprehensive Review",
                "abstract": "This survey examines current post-quantum cryptographic methods designed to resist attacks from quantum computers.",
                "year": 2023,
                "source": "semantic_scholar",
                "url": "https://www.semanticscholar.org/paper/2302.67890",
                "citations": 78,
            },
            {
                "title": "Lattice-Based Cryptography for Quantum-Resistant Security",
                "abstract": "We explore lattice-based approaches to cryptography that offer resistance to quantum algorithmic attacks.",
                "year": 2023,
                "source": "arxiv",
                "url": "https://arxiv.org/abs/2303.11111",
                "citations": 62,
            },
            {
                "title": "Transformer Models for Multivariate Time Series Analysis",
                "abstract": "This paper introduces a transformer-based architecture optimized for long-term dependencies in multivariate time series data.",
                "year": 2024,
                "source": "arxiv",
                "url": "https://arxiv.org/abs/2304.22222",
                "citations": 134,
            },
            {
                "title": "Attention Mechanisms in Time Series Forecasting",
                "abstract": "We evaluate various attention mechanisms for their effectiveness in time series prediction tasks.",
                "year": 2024,
                "source": "semantic_scholar",
                "url": "https://www.semanticscholar.org/paper/2305.33333",
                "citations": 89,
            },
            {
                "title": "Temporal Convolutional Networks vs Transformers for Forecasting",
                "abstract": "A comparative study of TCNs and transformer architectures applied to financial time series forecasting.",
                "year": 2024,
                "source": "arxiv",
                "url": "https://arxiv.org/abs/2306.44444",
                "citations": 56,
            },
            {
                "title": "Hybrid Quantum-Classical Cryptographic Protocols",
                "abstract": "We propose hybrid schemes combining classical and quantum elements for transitional security frameworks.",
                "year": 2023,
                "source": "semantic_scholar",
                "url": "https://www.semanticscholar.org/paper/2307.55555",
                "citations": 41,
            },
            {
                "title": "Seasonal Decomposition with Transformer Encoders",
                "abstract": "A novel approach to seasonal time series decomposition using multi-head attention mechanisms.",
                "year": 2024,
                "source": "arxiv",
                "url": "https://arxiv.org/abs/2308.66666",
                "citations": 72,
            },
            {
                "title": "Quantum-Resistant Digital Signatures: State of the Art",
                "abstract": "Comprehensive review of signature schemes designed to withstand quantum computational attacks.",
                "year": 2023,
                "source": "arxiv",
                "url": "https://arxiv.org/abs/2309.77777",
                "citations": 95,
            },
            {
               "title": "Self-Attention Layers for Irregular Time Series",
                "abstract": "Adapting transformer self-attention for time series with missing values and irregular sampling.",
                "year": 2024,
                "source": "semantic_scholar",
                "url": "https://www.semanticscholar.org/paper/2310.88888",
                "citations": 67,
            },
        ]
        
        papers = [Paper(**data) for data in papers_data]
        session.add_all(papers)
        await session.flush()
        
        # Link first 6 papers to run1 (quantum crypto papers)
        print("🔗 Creating run-paper links...")
        for i in range(min(6, len(papers))):
            if "Quantum" in papers[i].title or "Crypto" in papers[i].title or "Lattice" in papers[i].title:
                run_paper = RunPaper(
                    run_id=run1.id,
                    paper_id=papers[i].id,
                    relevance_score=0.85 - (i * 0.05),
                    final_score=0.90 - (i * 0.05),
                )
                session.add(run_paper)
        
        # Link last 4 papers to run2 (transformer/time series papers)
        for i in range(6, min(10, len(papers))):
            if "Transform" in papers[i].title or "Time Series" in papers[i].title or "Attention" in papers[i].title:
                run_paper = RunPaper(
                    run_id=run2.id,
                    paper_id=papers[i].id,
                    relevance_score=0.88 - ((i-6) * 0.05),
                    final_score=0.92 - ((i-6) * 0.05),
                )
                session.add(run_paper)
        
        # Create sample metrics
        print("📊 Creating run metrics...")
        metric1 = RunMetric(
            run_id=run1.id,
            stage="completed",
            name="papers_discovered",
            value=6.0,
        )
        metric2 = RunMetric(
            run_id=run1.id,
            stage="completed",
            name="avg_relevance",
            value=0.82,
        )
        metric3 = RunMetric(
            run_id=run2.id,
            stage="running",
            name="papers_discovered",
            value=4.0,
        )
        
        session.add_all([metric1, metric2, metric3])
        
        # Create sample report for run1
        print("📝 Creating run reports...")
        report1 = RunReport(
            run_id=run1.id,
            report_markdown="# Quantum Cryptography Research Report\\n\\n## Summary\\nFound 6 highly relevant papers on quantum-resistant cryptographic methods.\\n\\n## Top Papers\\n- Quantum Key Distribution Using Entangled Photons\\n- Post-Quantum Cryptographic Algorithms\\n- Lattice-Based Cryptography\\n\\n## Conclusion\\nSignificant progress in post-quantum cryptography with focus on lattice-based and quantum key distribution methods.",
            report_json={
                "total_papers": 6,
                "avg_citations": 63,
                "key_topics": ["quantum key distribution", "post-quantum", "lattice-based"],
            },
        )
        
        session.add(report1)
        
        # Commit all changes
        await session.commit()
        
        print("✅ Database seeded successfully!")
        print(f"   - Created {len([run1, run2])} research runs")
        print(f"   - Created {len(papers)} papers")
        print("   - Created run-paper links and metrics")
    
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed_database())
