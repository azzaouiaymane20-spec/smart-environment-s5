# Image du broker MQTT
# Image officielle Mosquitto (version 2.0)
FROM eclipse-mosquitto:2.0
# Copie de la configuration dans le conteneur
COPY mosquitto.conf /mosquitto/config/mosquitto.conf
# Au démarrage :
#   1. mosquitto_passwd crée le fichier des mots de passe (chiffrés) depuis .env
#   2. chown donne ce fichier à l'utilisateur mosquitto
#   3. exec lance le broker
CMD ["sh", "-c", "mosquitto_passwd -b -c /mosquitto/data/passwd \"$MQTT_USER\" \"$MQTT_PASSWORD\" && chown mosquitto:mosquitto /mosquitto/data/passwd && exec mosquitto -c /mosquitto/config/mosquitto.conf"]
