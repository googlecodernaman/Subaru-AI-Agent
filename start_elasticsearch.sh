#!/bin/bash
echo "============================================"
echo "Starting Elasticsearch for Subaru AI"
echo "============================================"
echo ""

# Check if Docker is available
if ! command -v docker &> /dev/null; then
    echo "ERROR: Docker is not installed"
    echo "Please install Docker from: https://docs.docker.com/get-docker/"
    exit 1
fi

# Check if Elasticsearch container already exists
if docker ps -a --filter "name=subaru-elasticsearch" --format "{{.Names}}" | grep -q "subaru-elasticsearch"; then
    echo "Elasticsearch container already exists."
    echo "Starting existing container..."
    docker start subaru-elasticsearch
else
    echo "Creating new Elasticsearch container..."
    docker run -d \
        --name subaru-elasticsearch \
        -p 9200:9200 \
        -p 9300:9300 \
        -e "discovery.type=single-node" \
        -e "xpack.security.enabled=false" \
        -e "ES_JAVA_OPTS=-Xms512m -Xmx512m" \
        docker.elastic.co/elasticsearch/elasticsearch:8.11.0
fi

echo ""
echo "Waiting for Elasticsearch to start..."
sleep 10

# Check if Elasticsearch is healthy
if ! curl -s http://localhost:9200/_cluster/health > /dev/null 2>&1; then
    echo "Elasticsearch is still starting..."
    sleep 10
fi

echo ""
echo "============================================"
echo "Elasticsearch Status:"
echo "============================================"
curl -s http://localhost:9200/_cluster/health?pretty

echo ""
echo "============================================"
echo "Elasticsearch is ready!"
echo "URL: http://localhost:9200"
echo "============================================"
