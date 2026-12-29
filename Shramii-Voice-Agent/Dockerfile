FROM python:3.12-slim
WORKDIR /project
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY database database
COPY data data
CMD ["uvicorn","app.main:api","--host","0.0.0.0","--port","8000"]
