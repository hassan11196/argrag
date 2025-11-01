#!/bin/bash

# Test all questions from the QNA file

echo "Waiting for app to be ready..."
sleep 10

echo "======================================"
echo "Question 1: List all projects"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "List all projects that exist in the company, including past, current, and planned ones.", "top_k": 30}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "Question 2: What is EcoFlex?"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is EcoFlex?", "top_k": 20}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "Question 3: Who is working on the Ecoflex weekly report?"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Who is working on the Ecoflex weekly report?", "top_k": 20}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "Question 4: What are the different elements of the Ecoflex app interface?"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What are the different elements of the Ecoflex app interface?", "top_k": 20}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "Question 5: Who is Camille and what is she working on?"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Who is Camille and what is she working on?", "top_k": 20}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "Question 6: Give me all emails sent by Camille"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Give me all emails sent by Camille.", "top_k": 30}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "Question 7: In which file is the summary of Aisha's and Nils' meeting?"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "In which file is the summary of Aisha'\''s and Nils'\'' meeting?", "top_k": 20}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "Question 8: Who won the game at the winter retreat?"
echo "======================================"
curl -s -X POST http://localhost:8005/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Who won the game at the winter retreat?", "top_k": 20}' \
  | python3 -c "import sys, json; data=json.load(sys.stdin); print('Answer:', data['answer'])" 2>/dev/null || echo "Failed"

echo ""
echo "======================================"
echo "All tests completed!"
echo "======================================"
