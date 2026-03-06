<<<<<<< HEAD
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
=======
# fluxCV Dockerfile for ModelScope Deployment
# 千面千变，让每一份投递都精准命中招聘需求

FROM modelscope-registry.cn-beijing.cr.aliyuncs.com/modelscope-repo/python:3.10

# 设置工作目录
WORKDIR /home/user/app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# 先复制 requirements.txt 并安装依赖（利用 Docker 缓存层）
COPY backend/requirements.txt /home/user/app/backend/requirements.txt

# 安装 Python 依赖
RUN pip install --no-cache-dir -r backend/requirements.txt

# 安装 Gradio
RUN pip install --no-cache-dir gradio

# 复制整个项目
COPY ./ /home/user/app

# 设置环境变量
ENV PYTHONPATH=/home/user/app
ENV CORS_ORIGINS=*

# 暴露端口
EXPOSE 7860

# 启动命令
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
ENTRYPOINT ["python", "-u", "app.py"]
