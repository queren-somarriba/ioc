FROM python:3.12-slim

WORKDIR /app

COPY p2/api/requirements.txt p2-requirements.txt
COPY p1/requirements.txt p1-requirements.txt
COPY p3/requirements.txt p3-requirements.txt

# CPU-only torch first: the default PyPI build pulls several GB of NVIDIA
# libraries that are useless without a GPU. The requirements below then find
# torch already installed and keep it.
RUN pip install --upgrade pip && \
    pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r p2-requirements.txt -r p1-requirements.txt -r p3-requirements.txt

COPY p1/ /app/p1
COPY p2/api/ /app/
COPY p3/ /app/p3

ENV PYTHONPATH=/app/p1:/app/p3

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]