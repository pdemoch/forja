FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY frontend/Surface.tsx frontend/surface.css frontend/interaction.css frontend/api.ts frontend/package.json frontend/package-lock.json ./export_ui/
COPY --from=ui /ui/dist ./dist
USER 10001
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
