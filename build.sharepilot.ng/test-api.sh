#!/bin/bash
echo "🧪 Testing Coding Crew API..."

echo "1. Checking health endpoint:"
curl -s http://localhost:3000/health | jq . 2>/dev/null || curl -s http://localhost:3000/health

echo -e "\n2. Checking root endpoint:"
curl -s http://localhost:3000/ | jq . 2>/dev/null || curl -s http://localhost:3000/

echo -e "\n3. Checking container status:"
docker-compose ps

echo -e "\n✅ Basic tests completed"
