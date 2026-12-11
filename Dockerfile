FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt . 

RUN pip install --upgrade pip

RUN pip install psycopg[binary] 

RUN --mount=type=cache,target=/root/.cache/pip \
pip install --default-timeout=1000 -r requirements.txt


COPY . .

RUN alembic current

RUN alembic revision --autogenerate -m 'update tables'

RUN alembic upgrade head

EXPOSE 8000

CMD ["uvicorn", "main:s_app", "--host", "0.0.0.0", "--port", "8000", "--ws", "wsproto" "--proxy-headers", "--forwarded-allow-ips=*"]