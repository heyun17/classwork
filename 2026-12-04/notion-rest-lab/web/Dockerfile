FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY web/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY web/ /app/web/
COPY shared/ /app/shared/

EXPOSE 8000

CMD ["python","-m","uvicorn","web.app:app","--host","0.0.0.0","--port","8000"]