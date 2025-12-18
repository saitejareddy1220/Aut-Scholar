#!/usr/bin/env python3
"""
Aut Scholar Environment Doctor (Python version)
Checks system requirements and provides actionable next steps
"""

import os
import subprocess
import sys
import re
from typing import List, Tuple

# ANSI color codes
class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    BOLD = '\033[1m'
    NC = '\033[0m'


def print_header(text: str):
    print("=" * 72)
    print(f"🏥 {text}")
    print("=" * 72)
    print()


def check_docker() -> Tuple[bool, str]:
    """Check if Docker daemon is accessible"""
    try:
        subprocess.run(
            ["docker", "ps"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=5
        )
        return True, "Docker daemon is running"
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return False, "Docker daemon is not accessible"


def check_port(port: int) -> Tuple[bool, str]:
    """Check if a port is available"""
    try:
        result = subprocess.run(
            ["lsof", "-Pi", f":{port}", "-sTCP:LISTEN", "-t"],
            capture_output=True,
            text=True,
            timeout=2
        )
        if result.returncode == 0 and result.stdout.strip():
            # Port is in use
            process_result = subprocess.run(
                ["lsof", "-Pi", f":{port}", "-sTCP:LISTEN"],
                capture_output=True,
                text=True,
                timeout=2
            )
            lines = process_result.stdout.strip().split('\n')
            if len(lines) > 1:
                process = lines[1].split()[0]
                return False, f"Port {port} in use by {process}"
            return False, f"Port {port} is in use"
        return True, f"Port {port} is available"
    except Exception as e:
        return True, f"Port {port} check failed: {e}"


def check_python_version() -> Tuple[bool, str, str]:
    """Check Python version"""
    version = sys.version.split()[0]
    major, minor = sys.version_info[:2]
    
    if major < 3 or (major == 3 and minor < 10):
        return False, version, f"Python {version} < 3.10 (recommended: ≥3.10)"
    return True, version, f"Python {version} is compatible"


def check_env_file() -> Tuple[bool, List[str]]:
    """Check .env file and required variables"""
    if not os.path.exists(".env"):
        return False, []
    
    required_vars = ["DATABASE_URL", "REDIS_URL", "API_BASE_URL"]
    missing_vars = []
    
    with open(".env", "r") as f:
        content = f.read()
    
    for var in required_vars:
        pattern = f"^{var}=(.*)$"
        match = re.search(pattern, content, re.MULTILINE)
        if not match:
            missing_vars.append(var)
        else:
            value = match.group(1).strip()
            if not value or "your_" in value or "_here" in value:
                missing_vars.append(f"{var} (needs configuration)")
    
    return True, missing_vars


def check_dependencies() -> Tuple[bool, List[str]]:
    """Check if Python dependencies are installed"""
    required_modules = ["redis", "sqlalchemy", "fastapi", "pydantic", "httpx"]
    missing = []
    
    for module in required_modules:
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    
    return len(missing) == 0, missing


def main():
    issues = []
    warnings = []
    next_steps = []
    
    print_header("Aut Scholar Environment Doctor")
    
    # Check 1: Docker
    print("🐳 Checking Docker daemon...")
    docker_ok, docker_msg = check_docker()
    if docker_ok:
        print(f"{Colors.GREEN}✓ {docker_msg}{Colors.NC}")
    else:
        print(f"{Colors.RED}✗ {docker_msg}{Colors.NC}")
        issues.append("Docker daemon not running")
        next_steps.append("1. Start Docker Desktop: open -a Docker")
        next_steps.append("   OR install: https://docs.docker.com/get-docker/")
    print()
    
    # Check 2: Ports
    print("🔌 Checking port availability...")
    ports_config = [
        (5432, "PostgreSQL"),
        (6379, "Redis"),
        (8000, "API"),
        (8501, "UI"),
    ]
    
    for port, name in ports_config:
        port_ok, port_msg = check_port(port)
        if port_ok:
            print(f"{Colors.GREEN}✓ {port_msg}{Colors.NC}")
        else:
            print(f"{Colors.YELLOW}⚠  {port_msg}{Colors.NC}")
            if "docker" not in port_msg.lower():
                warnings.append(port_msg)
                next_steps.append(f"   Kill process on port {port}: lsof -ti:{port} | xargs kill -9")
    print()
    
    # Check 3: Python version
    print("🐍 Checking Python version...")
    py_ok, py_version, py_msg = check_python_version()
    print(f"   Found: Python {py_version}")
    if py_ok:
        print(f"{Colors.GREEN}✓ {py_msg}{Colors.NC}")
    else:
        print(f"{Colors.YELLOW}⚠  {py_msg}{Colors.NC}")
        warnings.append(py_msg)
        next_steps.append("   Install Python 3.10+: brew install python@3.11")
        next_steps.append("   OR use Docker (recommended)")
    print()
    
    # Check 4: .env file
    print("⚙️  Checking .env configuration...")
    env_exists, missing_vars = check_env_file()
    if env_exists:
        print(f"{Colors.GREEN}✓ .env file exists{Colors.NC}")
        if missing_vars:
            print(f"{Colors.YELLOW}⚠  Missing/incomplete vars: {', '.join(missing_vars)}{Colors.NC}")
            warnings.append(f"Environment variables need review")
            next_steps.append(f"   Configure in .env: {', '.join(missing_vars)}")
        else:
            print(f"{Colors.GREEN}✓ All required variables configured{Colors.NC}")
    else:
        print(f"{Colors.RED}✗ .env file not found{Colors.NC}")
        issues.append(".env file missing")
        next_steps.append("   Create .env: cp .env.example .env")
    print()
    
    # Check 5: Docker Compose
    print("📦 Checking Docker Compose setup...")
    if os.path.exists("docker-compose.yml"):
        print(f"{Colors.GREEN}✓ docker-compose.yml exists{Colors.NC}")
    else:
        print(f"{Colors.RED}✗ docker-compose.yml not found{Colors.NC}")
        issues.append("docker-compose.yml missing")
    print()
    
    # Check 6: Dependencies
    print("📚 Checking Python dependencies...")
    deps_ok, missing_deps = check_dependencies()
    if deps_ok:
        print(f"{Colors.GREEN}✓ Core Python dependencies installed{Colors.NC}")
    else:
        print(f"{Colors.YELLOW}⚠  Missing: {', '.join(missing_deps)}{Colors.NC}")
        warnings.append("Python dependencies not installed")
        next_steps.append('   Install: pip install -e ".[dev]"')
        next_steps.append("   (Or use Docker)")
    print()
    
    # Summary
    print_header("Summary")
    
    if not issues:
        print(f"{Colors.GREEN}✓ No critical issues found!{Colors.NC}")
    else:
        print(f"{Colors.RED}✗ Found {len(issues)} critical issue(s):{Colors.NC}")
        for issue in issues:
            print(f"  {Colors.RED}•{Colors.NC} {issue}")
    print()
    
    if warnings:
        print(f"{Colors.YELLOW}⚠ Found {len(warnings)} warning(s):{Colors.NC}")
        for warning in warnings:
            print(f"  {Colors.YELLOW}•{Colors.NC} {warning}")
        print()
    
    # Next steps
    if next_steps or issues:
        print_header("Recommended Next Steps")
        for step in next_steps:
            print(step)
        print()
        print("Once issues are resolved, run:")
        print()
        if docker_ok:
            print(f"{Colors.BLUE}# Start services:{Colors.NC}")
            print("  make up")
            print()
            print(f"{Colors.BLUE}# Run migrations:{Colors.NC}")
            print("  make migrate")
            print()
            print(f"{Colors.BLUE}# Run tests:{Colors.NC}")
            print("  make test")
        else:
            print(f"{Colors.YELLOW}(Docker not available - start Docker first){Colors.NC}")
    else:
        print_header("Environment looks good!")
        print()
        print("You can now:")
        print(f"{Colors.BLUE}1.{Colors.NC} Start services:  {Colors.GREEN}make up{Colors.NC}")
        print(f"{Colors.BLUE}2.{Colors.NC} Run migrations: {Colors.GREEN}make migrate{Colors.NC}")
        print(f"{Colors.BLUE}3.{Colors.NC} Run tests:      {Colors.GREEN}make test{Colors.NC}")
        print(f"{Colors.BLUE}4.{Colors.NC} View API docs:  {Colors.GREEN}http://localhost:8000/docs{Colors.NC}")
        print(f"{Colors.BLUE}5.{Colors.NC} Open UI:        {Colors.GREEN}http://localhost:8501{Colors.NC}")
    
    print()
    print("=" * 72)
    
    # Exit with error code if there are critical issues
    sys.exit(1 if issues else 0)


if __name__ == "__main__":
    main()
