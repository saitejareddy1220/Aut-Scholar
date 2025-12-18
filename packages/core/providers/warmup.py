"""Bytez provider warmup utility to reduce cold start latency"""

import asyncio
import logging

logger = logging.getLogger(__name__)


async def warmup_bytez_embeddings():
    """
    Warm up Bytez embeddings model on process start.
    
    Makes a background embed() call to trigger model loading.
    Does not crash if warmup fails - just logs warning.
    """
    try:
        from packages.core.config import settings
        
        if not settings.bytez_api_key:
            logger.info("Skipping Bytez warmup - no API key configured")
            return
        
        from packages.core.providers.bytez_provider import BytezProvider
        
        logger.info("🔥 Warming up Bytez embeddings model...")
        
        provider = BytezProvider(api_key=settings.bytez_api_key)
        
        try:
            # Make warmup call in background
            result = await provider.embed(["warmup"])
            logger.info(f"✅ Bytez warmup successful ({len(result[0].embedding)} dims)")
        finally:
            await provider.close()
            
    except Exception as e:
        # Don't crash - just log warning
        logger.warning(f"⚠️  Bytez warmup failed (non-fatal): {e}")


def warmup_bytez_sync():
    """Synchronous wrapper for warmup - runs warmup in background task"""
    try:
        # Create new event loop for warmup
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            loop.run_until_complete(warmup_bytez_embeddings())
        finally:
            loop.close()
    except Exception as e:
        logger.warning(f"⚠️  Bytez warmup task failed: {e}")
