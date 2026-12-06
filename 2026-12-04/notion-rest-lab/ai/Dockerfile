FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY ai/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY ai/ /app/ai/
COPY shared/ /app/shared/

RUN test ! -f /app/ai/.env

EXPOSE 8001

CMD ["python","-m","uvicorn","ai.app:app","--host","0.0.0.0","--port","8001"]