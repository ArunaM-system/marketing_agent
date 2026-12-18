FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ADOPLE_DB=/data/adople.sqlite3
WORKDIR /srv
COPY backend/requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd --create-home studio && mkdir /data && chown studio:studio /data
COPY backend/app ./app
COPY backend/static ./static
USER studio
EXPOSE 8000
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
