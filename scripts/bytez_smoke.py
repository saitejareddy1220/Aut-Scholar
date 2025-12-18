#!/usr/bin/env python3
"""STRICT Bytez API smoke test - must return HTTP 200 for all operations"""

import os
import sys
import time
import requests

def mask_key(key):
    """Mask API key showing only first 4 chars"""
    return f"{key[:4]}***" if key and len(key) > 4 else "****"

def main():
    api_key = os.getenv("BYTEZ_API_KEY")
    if not api_key:
        print("ERROR: BYTEZ_API_KEY not set")
        sys.exit(1)
    
    base_url = "https://api.bytez.com"
    headers = {"Authorization": api_key, "Content-Type": "application/json"}
    
    plan_model = os.getenv("BYTEZ_PLAN_MODEL", "facebook/bart-large-cnn")
    classify_model = os.getenv("BYTEZ_CLASSIFY_MODEL", "facebook/bart-large-mnli")
    summarize_model = os.getenv("BYTEZ_SUMMARIZE_MODEL", "facebook/bart-large-cnn")
    embed_model = os.getenv("BYTEZ_EMBED_MODEL", "nomic-ai/nomic-embed-text-v1.5")
    
    print("=" * 60)
    print("STRICT Bytez API Smoke Test")
    print("=" * 60)
    print(f"✓ API key: {mask_key(api_key)}")
    print(f"✓ Plan model: {plan_model}")
    print(f"✓ Classify model: {classify_model}")
    print(f"✓ Summarize model: {summarize_model}")
    print(f"✓ Embed model: {embed_model}")
    print()
    
    all_passed = True
    
    # Test 1: Plan
    print("📋 Testing PLAN...")
    start = time.time()
    try:
        resp = requests.post(
            f"{base_url}/models/v2/{plan_model}",
            headers=headers,
            json={"text": "Create research plan for: AI safety. List 3-5 search queries."},
            timeout=30
        )
        duration = time.time() - start
        data = resp.json()
        error = data.get("error")
        output = data.get("output", "")
        
        if resp.status_code != 200 or error:
            print(f"   ✗ FAILED: status={resp.status_code}, error={error}, output={str(output)[:100]}")
            all_passed = False
        else:
            print(f"   ✅ PASS: 200 OK, {duration:.2f}s, output={str(output)[:100]}")
    except Exception as e:
        print(f"   ✗ FAILED: {e}")
        all_passed = False
    
    # Test 2: Classify  
    print("🏷️  Testing CLASSIFY...")
    start = time.time()
    try:
        resp = requests.post(
            f"{base_url}/models/v2/{classify_model}",
            headers=headers,
            json={
                "text": "This paper discusses autonomous vehicles and self-driving technology.",
                "candidate_labels": ["transportation", "medicine", "physics"]
            },
            timeout=30
        )
        duration = time.time() - start
        data = resp.json()
        error = data.get("error")
        output = data.get("output", {})
        
        if resp.status_code != 200 or error:
            print(f"   ✗ FAILED: status={resp.status_code}, error={error}, output={str(output)[:100]}")
            all_passed = False
        else:
            print(f"   ✅ PASS: 200 OK, {duration:.2f}s, labels={output.get('labels', [])}")
    except Exception as e:
        print(f"   ✗ FAILED: {e}")
        all_passed = False
    
    # Test 3: Summarize
    print("📝 Testing SUMMARIZE...")
    start = time.time()
    try:
        resp = requests.post(
            f"{base_url}/models/v2/{summarize_model}",
            headers=headers,
            json={"text": "Recent advances in computer vision include transformer-based models that can process images and video with high accuracy. These models use attention mechanisms to focus on relevant parts of the input."},
            timeout=30
        )
        duration = time.time() - start
        data = resp.json()
        error = data.get("error")
        output = data.get("output", "")
        
        if resp.status_code != 200 or error:
            print(f"   ✗ FAILED: status={resp.status_code}, error={error}, output={str(output)[:100]}")
            all_passed = False
        else:
            print(f"   ✅ PASS: 200 OK, {duration:.2f}s, summary={str(output)[:100]}")
    except Exception as e:
        print(f"   ✗ FAILED: {e}")
        all_passed = False
    
    # Test 4: Embed
    print("🔢 Testing EMBED...")
    start = time.time()
    try:
        resp = requests.post(
            f"{base_url}/models/v2/{embed_model}",
            headers=headers,
            json={"text": "test embedding"},
            timeout=30
        )
        duration = time.time() - start
        data = resp.json()
        error = data.get("error")
        output = data.get("output", [])
        
        if resp.status_code != 200 or error:
            print(f"   ✗ FAILED: status={resp.status_code}, error={error}")
            all_passed = False
        else:
            dim = len(output) if isinstance(output, list) else "unknown"
            print(f"   ✅ PASS: 200 OK, {duration:.2f}s, dim={dim}")
    except Exception as e:
        print(f"   ✗ FAILED: {e}")
        all_passed = False
    
    print()
    if all_passed:
        print("✅ ALL TESTS PASSED - All HTTP 200")
        sys.exit(0)
    else:
        print("✗ TESTS FAILED - See errors above")
        sys.exit(1)

if __name__ == "__main__":
    main()
