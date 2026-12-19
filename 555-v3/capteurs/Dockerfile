# Image du simulateur de capteurs
# Python leger
FROM python:3.12-slim
# Dossier de travail dans le conteneur
WORKDIR /app
# Bibliotheque MQTT pour Python
RUN pip install --no-cache-dir paho-mqtt==2.1.0
# Copie du programme
COPY salles.py .
# Lancement ; -u affiche les journaux immediatement
CMD ["python", "-u", "salles.py"]
