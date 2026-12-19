FROM python:3.12-slim
WORKDIR /agent
RUN pip install --no-cache-dir 'fastapi>=0.115,<1' 'uvicorn>=0.34,<1'
COPY core.py review.py host.py widget.js ./
ENV FORJA_MANIFEST=/config/project.json
CMD ["uvicorn","host:app","--host","0.0.0.0","--port","8000"]
