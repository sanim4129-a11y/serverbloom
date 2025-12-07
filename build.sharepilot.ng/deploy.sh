#!/bin/bash
set -e

echo "🚀 Deploying Coding Crew API..."

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "❌ .env file not found! Create it from .env.example first"
    exit 1
fi

echo "📦 Stopping any existing containers..."
docker-compose down

echo "🔧 Building new containers..."
docker-compose build --no-cache

echo "🚀 Starting services..."
docker-compose up -d

echo "⏳ Waiting for services to initialize (30 seconds)..."
sleep 30

echo "🔍 Checking API health..."
if curl -s -f http://localhost:3000/health > /dev/null; then
    echo "✅ API is healthy and responding!"
else
    echo "❌ API health check failed"
    echo "Checking API logs..."
    docker-compose logs api --tail=50
    echo "Checking Sandbox logs..."
    docker-compose logs sandbox --tail=50
    exit 1
fi

echo "🔍 Checking container status..."
docker-compose ps

echo "🎉 Deployment completed successfully!"
echo ""
echo "🌐 API URL: http://localhost:3000"
echo "📚 API Documentation: http://localhost:3000/docs"
