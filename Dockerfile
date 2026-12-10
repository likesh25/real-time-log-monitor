
# Stage 1: Build the React frontend
FROM node:22-alpine AS frontend-build

WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json ./

RUN npm ci

COPY frontend/ ./

RUN npm run build


# Stage 2: Prepare the Python application
FROM python:3.12-slim

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy the backend application
COPY app/ ./app/

# Copy the production React build from Stage 1
COPY --from=frontend-build /frontend/dist ./frontend/dist

# Create a non-root application user and database directory
RUN groupadd --system app && \
    useradd --system --gid app app && \
    mkdir -p /app/data && \
    chown -R app:app /app

# Application configuration
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV DATABASE_URL=sqlite:///./data/logs.db
ENV FRONTEND_DIST=frontend/dist

USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
