# fluxCV - AI Resume Assistant
# ModelScope Deployment Docker Image

FROM modelscope-registry.cn-beijing.cr.aliyuncs.com/modelscope-repo/python:3.10

# Set working directory
WORKDIR /home/user/app

# Copy requirements first for better layer caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

# Copy backend code
COPY backend/ ./backend/

# Copy frontend built files
COPY frontend/dist/ ./frontend/dist/

# Copy entry point
COPY app.py .

# Create data directory for file-based storage
RUN mkdir -p ./backend/data

# Expose port
EXPOSE 7860

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:7860/health', timeout=5)"

# Start application
ENTRYPOINT ["python", "-u", "app.py"]
