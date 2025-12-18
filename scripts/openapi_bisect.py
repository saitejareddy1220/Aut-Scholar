#!/usr/bin/env python3
"""Bisect OpenAPI generation to find routes causing serialization errors."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from apps.api.main import app


def test_openapi_generation():
    """Test if app.openapi() works."""
    try:
        schema = app.openapi()
        return True, schema
    except Exception as e:
        return False, str(e)


def bisect_routes():
    """Find routes causing OpenAPI serialization issues."""
    print("=" * 80)
    print("OpenAPI Route Bisect Tool")
    print("=" * 80)
    
    # First test - does it work at all?
    works, result = test_openapi_generation()
    if works:
        print("✅ OpenAPI generation works fine!")
        return
    
    print(f"❌ OpenAPI generation failed: {result}\n")
    
    # Get all routes
    routes = []
    for route in app.routes:
        if hasattr(route, 'path') and hasattr(route, 'methods'):
            routes.append(route)
    
    print(f"Found {len(routes)} routes to test\n")
    
    # Test by disabling routes one at a time
    culprits = []
    
    for i, route in enumerate(routes):
        # Save original state
        original_include = route.include_in_schema
        
        # Disable this route
        route.include_in_schema = False
        
        # Test
        works, result = test_openapi_generation()
        
        # Restore
        route.include_in_schema = original_include
        
        status = "✅" if works else "❌"
        print(f"[{i+1}/{len(routes)}] {status} Testing without: {route.path} {route.methods}")
        
        if works and not original_include:
            # This route was already excluded, skip
            continue
        elif works:
            # Found a culprit!
            culprits.append(route)
            print(f"    🎯 CULPRIT FOUND: Disabling this route fixes OpenAPI!")
    
    print("\n" + "=" * 80)
    if culprits:
        print(f"Found {len(culprits)} culprit route(s):\n")
        for route in culprits:
            print(f"  Path: {route.path}")
            print(f"  Methods: {route.methods}")
            print(f"  Endpoint: {route.endpoint.__name__}")
            if hasattr(route, 'response_model') and route.response_model:
                print(f"  Response Model: {route.response_model}")
            if hasattr(route, 'dependencies') and route.dependencies:
                print(f"  Dependencies: {route.dependencies}")
            print()
    else:
        print("No single culprit route found.")
        print("The issue may be in route combination or in global schemas.")
        
        # Try disabling all routes to see if that helps
        print("\nTesting with ALL routes disabled...")
        for route in routes:
            route.include_in_schema = False
        
        works, result = test_openapi_generation()
        
        # Restore all
        for route in routes:
            route.include_in_schema = True
        term
        if works:
            print("✅ Works with all routes disabled - issue is in route schemas")
        else:
            print(f"❌ Still fails: {result}")
            print("Issue is in global configuration or base models")
    
    print("=" * 80)


if __name__ == "__main__":
    bisect_routes()
