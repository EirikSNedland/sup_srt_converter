FROM python:3.11-slim

# Ensure Python logs transfer immediately to standard out/container runtimes
ENV PYTHONUNBUFFERED=1

# Install system dependencies, OCR runtimes, and development headers
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    mkvtoolnix \
    tesseract-ocr \
    libtesseract-dev \
    tesseract-ocr-eng \
    tesseract-ocr-nor \
    tesseract-ocr-deu \
    tesseract-ocr-fra \
    tesseract-ocr-spa \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Upgrade pip and install Python packages using standard build caching strategies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy configuration files and execution logic
COPY languages.json .
COPY converter_script.py .

# Run script on startup
CMD ["python", "converter_script.py"]