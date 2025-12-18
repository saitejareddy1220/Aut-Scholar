#!/bin/bash
# Aut Scholar Environment Doctor
# Checks system requirements and provides actionable next steps

set +e  # Don't exit on errors, we want to check everything

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

ISSUES=()
WARNINGS=()
NEXT_STEPS=()

echo "========================================================================"
echo "🏥 Aut Scholar Environment Doctor"
echo "========================================================================"
echo ""

# Check 1: Docker daemon
echo "🐳 Checking Docker daemon..."
if docker ps > /dev/null 2>&1; then
    echo -e "${GREEN}✓${NC} Docker daemon is running"
else
    echo -e "${RED}✗${NC} Docker daemon is not accessible"
    ISSUES+=("Docker daemon not running")
    NEXT_STEPS+=("1. Start Docker Desktop: open -a Docker")
    NEXT_STEPS+=("   OR install Docker: https://docs.docker.com/get-docker/")
fi
echo ""

# Check 2: Port availability
echo "🔌 Checking port availability..."
PORTS=(5432 6379 8000 8501)
PORT_NAMES=("PostgreSQL" "Redis" "API" "UI")

for i in "${!PORTS[@]}"; do
    PORT="${PORTS[$i]}"
    NAME="${PORT_NAMES[$i]}"
    
    if lsof -Pi :$PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
        PROCESS=$(lsof -Pi :$PORT -sTCP:LISTEN | grep LISTEN | awk '{print $1}' | head -1)
        echo -e "${YELLOW}⚠${NC}  Port $PORT ($NAME) is in use by: $PROCESS"
        WARNINGS+=("Port $PORT in use by $PROCESS")
        
        # Only add next step for non-Docker processes
        if [[ "$PROCESS" != "com.docke" && "$PROCESS" != "docker" ]]; then
            NEXT_STEPS+=("   Kill process on port $PORT: lsof -ti:$PORT | xargs kill -9")
        fi
    else
        echo -e "${GREEN}✓${NC} Port $PORT ($NAME) is available"
    fi
done
echo ""

# Check 3: Python version
echo "🐍 Checking Python version..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
    PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
    PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)
    
    echo "   Found: Python $PYTHON_VERSION"
    
    if [[ $PYTHON_MAJOR -lt 3 ]] || [[ $PYTHON_MAJOR -eq 3 && $PYTHON_MINOR -lt 10 ]]; then
        echo -e "${YELLOW}⚠${NC}  Python version is $PYTHON_VERSION (recommended: ≥3.10)"
        WARNINGS+=("Python version $PYTHON_VERSION < 3.10")
        NEXT_STEPS+=("   Install Python 3.10+: brew install python@3.11")
        NEXT_STEPS+=("   OR use Docker to run tests (recommended)")
    else
        echo -e "${GREEN}✓${NC} Python version $PYTHON_VERSION is compatible"
    fi
else
    echo -e "${RED}✗${NC} Python 3 not found"
    ISSUES+=("Python 3 not installed")
    NEXT_STEPS+=("   Install Python: brew install python@3.11")
fi
echo ""

# Check 4: .env file
echo "⚙️  Checking .env configuration..."
if [ -f ".env" ]; then
    echo -e "${GREEN}✓${NC} .env file exists"
    
    # Check required variables
    REQUIRED_VARS=("DATABASE_URL" "REDIS_URL" "API_BASE_URL")
    MISSING_VARS=()
    
    for VAR in "${REQUIRED_VARS[@]}"; do
        if grep -q "^${VAR}=" .env; then
            VALUE=$(grep "^${VAR}=" .env | cut -d= -f2-)
            if [ -z "$VALUE" ] || [[ "$VALUE" == *"your_"* ]] || [[ "$VALUE" == *"_here"* ]]; then
                echo -e "${YELLOW}⚠${NC}  $VAR is set but may need configuration"
                WARNINGS+=("$VAR may need configuration")
            else
                echo -e "${GREEN}✓${NC} $VAR is configured"
            fi
        else
            echo -e "${RED}✗${NC} $VAR is missing"
            MISSING_VARS+=("$VAR")
        fi
    done
    
    if [ ${#MISSING_VARS[@]} -gt 0 ]; then
        ISSUES+=("Missing environment variables: ${MISSING_VARS[*]}")
        NEXT_STEPS+=("   Review .env and add: ${MISSING_VARS[*]}")
    fi
else
    echo -e "${RED}✗${NC} .env file not found"
    ISSUES+=(".env file missing")
    NEXT_STEPS+=("   Create .env: cp .env.example .env")
fi
echo ""

# Check 5: Docker Compose configuration
echo "📦 Checking Docker Compose setup..."
if [ -f "docker-compose.yml" ]; then
    echo -e "${GREEN}✓${NC} docker-compose.yml exists"
    
    # Check if containers exist
    if docker ps -a --format '{{.Names}}' | grep -q "autscholar"; then
        RUNNING=$(docker ps --format '{{.Names}}' | grep "autscholar" | wc -l | tr -d ' ')
        TOTAL=$(docker ps -a --format '{{.Names}}' | grep "autscholar" | wc -l | tr -d ' ')
        echo "   Found $RUNNING running / $TOTAL total containers"
        
        if [ "$RUNNING" -lt "$TOTAL" ]; then
            WARNINGS+=("Some containers are stopped")
        fi
    else
        echo "   No containers found (not built yet)"
    fi
else
    echo -e "${RED}✗${NC} docker-compose.yml not found"
    ISSUES+=("docker-compose.yml missing")
fi
echo ""

# Check 6: Dependencies installed (if running locally)
echo "📚 Checking Python dependencies..."
if command -v python3 &> /dev/null; then
    if python3 -c "import redis, sqlalchemy, fastapi" 2>/dev/null; then
        echo -e "${GREEN}✓${NC} Core Python dependencies are installed"
    else
        echo -e "${YELLOW}⚠${NC}  Some Python dependencies missing"
        WARNINGS+=("Python dependencies not installed")
        NEXT_STEPS+=("   Install dependencies: pip install -e \".[dev]\"")
        NEXT_STEPS+=("   (Or use Docker to run tests)")
    fi
fi
echo ""

# Summary
echo "========================================================================"
echo "📊 Summary"
echo "========================================================================"

if [ ${#ISSUES[@]} -eq 0 ]; then
    echo -e "${GREEN}✓ No critical issues found!${NC}"
else
    echo -e "${RED}✗ Found ${#ISSUES[@]} critical issue(s):${NC}"
    for issue in "${ISSUES[@]}"; do
        echo -e "  ${RED}•${NC} $issue"
    done
fi
echo ""

if [ ${#WARNINGS[@]} -gt 0 ]; then
    echo -e "${YELLOW}⚠ Found ${#WARNINGS[@]} warning(s):${NC}"
    for warning in "${WARNINGS[@]}"; do
        echo -e "  ${YELLOW}•${NC} $warning"
    done
    echo ""
fi

# Next steps
if [ ${#NEXT_STEPS[@]} -gt 0 ] || [ ${#ISSUES[@]} -gt 0 ]; then
    echo "========================================================================"
    echo "🚀 Recommended Next Steps"
    echo "========================================================================"
    
    if [ ${#NEXT_STEPS[@]} -gt 0 ]; then
        for step in "${NEXT_STEPS[@]}"; do
            echo "$step"
        done
    fi
    
    echo ""
    echo "Once issues are resolved, run:"
    echo ""
    
    if docker ps > /dev/null 2>&1; then
        echo -e "${BLUE}# Start services:${NC}"
        echo "  make up"
        echo ""
        echo -e "${BLUE}# Run database migrations:${NC}"
        echo "  make migrate"
        echo ""
        echo -e "${BLUE}# Run tests:${NC}"
        echo "  make test"
    else
        echo -e "${YELLOW}(Docker not available - start Docker first)${NC}"
    fi
else
    echo "========================================================================"
    echo "🎉 Environment looks good!"
    echo "========================================================================"
    echo ""
    echo "You can now:"
    echo -e "${BLUE}1.${NC} Start services:  ${GREEN}make up${NC}"
    echo -e "${BLUE}2.${NC} Run migrations: ${GREEN}make migrate${NC}"
    echo -e "${BLUE}3.${NC} Run tests:      ${GREEN}make test${NC}"
    echo -e "${BLUE}4.${NC} View API docs:  ${GREEN}http://localhost:8000/docs${NC}"
    echo -e "${BLUE}5.${NC} Open UI:        ${GREEN}http://localhost:8501${NC}"
fi

echo ""
echo "========================================================================"

# Exit with error code if there are critical issues
if [ ${#ISSUES[@]} -gt 0 ]; then
    exit 1
else
    exit 0
fi
