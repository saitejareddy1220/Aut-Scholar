#!/bin/bash
# Streamlit UI smoke test - creates run and verifies all endpoints work

set -euo pipefail

API_URL="${API_URL:-http://localhost:8000}"
EVIDENCE_DIR="evidence/ui_run_smoke"
mkdir -p "$EVIDENCE_DIR"

echo "=== Streamlit UI Smoke Test ==="
echo "API: $API_URL"
echo "Evidence: $EVIDENCE_DIR"
echo ""

# Step 1: Create run
echo "[1/5] Creating research run..."
RUN_RESPONSE=$(curl -sS -X POST "$API_URL/runs" \
  -H "Content-Type: application/json" \
  -d '{
    "goal":"latest research on self-driving cars urban perception",
    "max_papers":10,
    "data_sources":["arxiv","semantic_scholar"]
  }' | tee "$EVIDENCE_DIR/create_run_response.json")

RUN_ID=$(echo "$RUN_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['run_id'])")
echo "Created run_id=$RUN_ID"
echo ""

# Step 2: Poll until completed
echo "[2/5] Polling run status until completed..."
MAX_POLLS=120
for i in $(seq 1 $MAX_POLLS); do
  sleep 3
  STATUS_JSON=$(curl -sS "$API_URL/runs/$RUN_ID" | tee "$EVIDENCE_DIR/run_status_poll_$i.json")
  STATUS=$(echo "$STATUS_JSON" | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])" 2>/dev/null || echo "error")
  PROGRESS=$(echo "$STATUS_JSON" | python3 -c "import sys,json; print(json.load(sys.stdin)['progress'])" 2>/dev/null || echo "0")
  
  echo "[$i/$MAX_POLLS] Status: $STATUS, Progress: $PROGRESS%"
  
  if [ "$STATUS" = "completed" ] || [ "$STATUS" = "failed" ]; then
    echo "Run finished with status: $STATUS"
    break
  fi
done

if [ "$STATUS" != "completed" ]; then
  echo "ERROR: Run did not complete successfully. Final status: $STATUS"
  exit 1
fi
echo ""

# Step 3: Fetch /runs/{id}
echo "[3/5] Fetching run status..."
curl -i "$API_URL/runs/$RUN_ID" > "$EVIDENCE_DIR/run_status_headers.txt" 2>&1
curl -sS "$API_URL/runs/$RUN_ID" | python3 -m json.tool > "$EVIDENCE_DIR/run_status.json"
STATUS_CODE=$(head -n 1 "$EVIDENCE_DIR/run_status_headers.txt" | grep -o '[0-9]\{3\}')
if [ "$STATUS_CODE" != "200" ]; then
  echo "ERROR: GET /runs/$RUN_ID returned $STATUS_CODE"
  exit 1
fi
echo "✓ GET /runs/$RUN_ID: 200 OK"
echo ""

# Step 4: Fetch /runs/{id}/papers
echo "[4/5] Fetching papers..."
curl -i "$API_URL/runs/$RUN_ID/papers" > "$EVIDENCE_DIR/papers_headers.txt" 2>&1
curl -sS "$API_URL/runs/$RUN_ID/papers" | python3 -m json.tool > "$EVIDENCE_DIR/papers.json"
PAPERS_CODE=$(head -n 1 "$EVIDENCE_DIR/papers_headers.txt" | grep -o '[0-9]\{3\}')
if [ "$PAPERS_CODE" != "200" ]; then
  echo "ERROR: GET /runs/$RUN_ID/papers returned $PAPERS_CODE"
  exit 1
fi
PAPERS_COUNT=$(python3 -c "import json; print(json.load(open('$EVIDENCE_DIR/papers.json'))['total'])")
echo "✓ GET /runs/$RUN_ID/papers: 200 OK ($PAPERS_COUNT papers)"
echo ""

# Step 5: Fetch /runs/{id}/report
echo "[5/5] Fetching report..."
curl -i "$API_URL/runs/$RUN_ID/report" > "$EVIDENCE_DIR/report_headers.txt" 2>&1
curl -sS "$API_URL/runs/$RUN_ID/report" | python3 -m json.tool > "$EVIDENCE_DIR/report.json"
REPORT_CODE=$(head -n 1 "$EVIDENCE_DIR/report_headers.txt" | grep -o '[0-9]\{3\}')
if [ "$REPORT_CODE" != "200" ]; then
  echo "ERROR: GET /runs/$RUN_ID/report returned $REPORT_CODE"
  exit 1
fi
REPORT_LEN=$(python3 -c "import json; print(len(json.load(open('$EVIDENCE_DIR/report.json'))['markdown']))")
echo "✓ GET /runs/$RUN_ID/report: 200 OK ($REPORT_LEN chars)"
echo ""

echo "=== SMOKE TEST PASSED ==="
echo "All endpoints returned 200 OK"
echo "Evidence saved to: $EVIDENCE_DIR"
echo "Run ID: $RUN_ID"
