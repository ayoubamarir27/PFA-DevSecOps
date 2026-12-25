# Image de base
FROM python:3.13-slim

# Configuration Python
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Dossier de travail
WORKDIR /app

# Installation des dependances
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

# Creation d'un utilisateur non-root
RUN useradd --create-home appuser && chown appuser:appuser /app

# Copie du code source
COPY manage.py .
COPY securetask/ ./securetask/
COPY tasks/ ./tasks/

# Execution sans privileges root
USER appuser

# Port de l'application
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 CMD ["python", "-c", "import socket; socket.create_connection(('127.0.0.1', 8000), 3).close()"]

# Demarrage du serveur de developpement
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
