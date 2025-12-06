@echo off
echo ============================================
echo Starting Elasticsearch for Subaru AI
echo ============================================
echo.

REM Check if Docker is available
docker --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker is not installed or not in PATH
    echo Please install Docker Desktop from: https://www.docker.com/products/docker-desktop
    pause
    exit /b 1
)

REM Check if Elasticsearch container already exists
docker ps -a --filter "name=subaru-elasticsearch" --format "{{.Names}}" | findstr /i "subaru-elasticsearch" >nul
if not errorlevel 1 (
    echo Elasticsearch container already exists.
    echo Starting existing container...
    docker start subaru-elasticsearch
) else (
    echo Creating new Elasticsearch container...
    docker run -d ^
        --name subaru-elasticsearch ^
        -p 9200:9200 ^
        -p 9300:9300 ^
        -e "discovery.type=single-node" ^
        -e "xpack.security.enabled=false" ^
        -e "ES_JAVA_OPTS=-Xms512m -Xmx512m" ^
        docker.elastic.co/elasticsearch/elasticsearch:8.11.0
)

echo.
echo Waiting for Elasticsearch to start...
timeout /t 10 /nobreak >nul

REM Check if Elasticsearch is healthy
curl -s http://localhost:9200/_cluster/health >nul 2>&1
if errorlevel 1 (
    echo Elasticsearch is still starting...
    timeout /t 10 /nobreak >nul
)

echo.
echo ============================================
echo Elasticsearch Status:
echo ============================================
curl -s http://localhost:9200/_cluster/health?pretty

echo.
echo ============================================
echo Elasticsearch is ready!
echo URL: http://localhost:9200
echo ============================================
pause
