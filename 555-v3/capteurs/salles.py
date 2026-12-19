# Simulateur Python de 3 salles (capteurs + actionneurs) avec authentification MQTT, 
# JSON et retour a la normale.
# Bibliotheques : JSON, variables d'environnement, hasard, temps, MQTT
import json
import os
import random
import time
from datetime import datetime, timezone
import paho.mqtt.client as mqtt

# Reglages lus dans docker-compose.yml / .env
MQTT_HOST = os.getenv("MQTT_HOST", "broker")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
INTERVAL = int(os.getenv("PUBLISH_INTERVAL", "5"))

# Profil des 3 salles 
# Valeurs de depart de chaque salle
INITIAL_SALLES = {
    "salle1": {
        "device_id": "capteur-salle1",
        "nom": "Salle 1",
        "occupation": 42,
        "exposition": "Sud",
        "temperature": 23.5,
        "humidite": 52.0,
        "co2": 620.0,
        "ventilation": "OFF",
    },
    "salle2": {
        "device_id": "capteur-salle2",
        "nom": "Salle 2",
        "occupation": 6,
        "exposition": "Nord",
        "temperature": 21.2,
        "humidite": 48.0,
        "co2": 480.0,
        "ventilation": "OFF",
    },
    "salle3": {
        "device_id": "capteur-salle3",
        "nom": "Salle 3",
        "occupation": 18,
        "exposition": "Est",
        "temperature": 25.0,
        "humidite": 44.0,
        "co2": 750.0,
        "ventilation": "OFF",
    },
}

# Copie de travail modifiee pendant la simulation (PAUSED = pause)
SALLES = {k: dict(v) for k, v in INITIAL_SALLES.items()}
PAUSED = False


# Appelee a chaque connexion au broker : abonnements et statut "online"
def publier_etat(client, room_id):
    """Confirme à Node-RED l'état réel du ventilateur (message retenu)."""
    etat = {
        "device_id": SALLES[room_id]["device_id"],
        "room_id": room_id,
        "ventilation": SALLES[room_id]["ventilation"],
        "horodatage": datetime.now(timezone.utc).isoformat(),
    }
    client.publish(f"env/{room_id}/actuator/state", json.dumps(etat), qos=1, retain=True)


def on_connect(client, userdata, flags, reason_code, properties=None):
    print(f"[MQTT] Connecté au broker ({reason_code})")
    # Souscription aux commandes bidirectionnelles pour chaque salle + contrôle global
    client.subscribe("env/+/cmd/ventilation", qos=1)
    client.subscribe("env/+/simulate/spike", qos=1)
    client.subscribe("env/gateway/control", qos=1)
    client.publish("env/gateway/status", "online", qos=1, retain=True)
    for room_id in SALLES:
        client.publish(f"env/{room_id}/status", "online", qos=1, retain=True)
        publier_etat(client, room_id)


# Appelee a chaque message recu (ordre venant de Node-RED)
def on_message(client, userdata, msg):
    """Réception des commandes d'actionneur, dégradation ou contrôle global avec gestion d'erreur."""
    global SALLES, PAUSED
    try:
        # Exemple de topic : env/salle1/cmd/ventilation -> parts[1] = salle
        parts = msg.topic.split("/")
        payload_raw = msg.payload.decode("utf-8").strip()

        # Controle global : pause, reprise, reinitialisation
        if msg.topic == "env/gateway/control":
            ctrl = json.loads(payload_raw) if payload_raw.startswith("{") else {"action": payload_raw}
            action = str(ctrl.get("action", "")).lower()
            if action == "pause":
                PAUSED = True
                print("[CTRL] Simulation mise en pause")
            elif action == "resume":
                PAUSED = False
                print("[CTRL] Simulation reprise")
            elif action == "reset":
                PAUSED = False
                SALLES = {k: dict(v) for k, v in INITIAL_SALLES.items()}
                for rid, s in SALLES.items():
                    publier_etat(client, rid)
                print("[CTRL] Simulation réinitialisée")
            return

        if len(parts) < 4:
            return
        room_id = parts[1]
        if room_id not in SALLES:
            return

        # Ordre de ventilation ON / OFF
        if parts[2] == "cmd" and parts[3] == "ventilation":
            # Accepte soit un JSON {"state": "ON"} soit une chaine "ON"/"OFF"
            if payload_raw.startswith("{"):
                data = json.loads(payload_raw)
                cmd = str(data.get("state", "OFF")).upper()
            else:
                cmd = payload_raw.upper()

            if cmd in ("ON", "OFF"):
                SALLES[room_id]["ventilation"] = cmd
                publier_etat(client, room_id)
                print(f"[CMD] {room_id} ventilation -> {cmd}")

        # Demonstration : force des valeurs critiques
        elif parts[2] == "simulate" and parts[3] == "spike":
            SALLES[room_id]["co2"] = 1650.0
            SALLES[room_id]["temperature"] = 31.8
            SALLES[room_id]["humidite"] = 76.0
            print(f"[DEMO] Dégradation simulée injectée sur {room_id}")

    # Un message incorrect est signale sans arreter le programme
    except Exception as exc:
        # Exigence minimale : gestion d'erreur sans arret du systeme
        print(f"[ERREUR] Message ignoré sur {msg.topic} : {exc}")


# Creation du client MQTT et authentification
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="smartenv-objects-sim")
if MQTT_USER:
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)

# Last Will Testament global en cas de coupure brutale du simulateur
# Testament (LWT) : publie par le broker si le simulateur disparait
client.will_set("env/gateway/status", "offline", qos=1, retain=True)
client.on_connect = on_connect
client.on_message = on_message

# Connexion resiliente avec boucle de reconnexion
# Reessaie tant que le broker n'est pas disponible
while True:
    try:
        client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
        break
    except Exception as err:
        print(f"[ATTENTE] Broker indisponible ({err}), nouvelle tentative dans 3s...")
        time.sleep(3)

# Reception des messages en arriere-plan
client.loop_start()

try:
    while True:
        # Boucle principale : calcule puis publie les mesures
        if not PAUSED:
            for room_id, s in SALLES.items():
                # Simulation physique : la ventilation ON ramene CO2 et temperature vers la normale
                # Ventilation allumee : CO2, temperature et humidite diminuent
                if s["ventilation"] == "ON":
                    s["co2"] = max(min(430.0, s["co2"]), s["co2"] - random.uniform(90, 150))
                    s["temperature"] = max(min(21.0, s["temperature"]), s["temperature"] - random.uniform(0.5, 1.0))
                    s["humidite"] = max(min(45.0, s["humidite"]), s["humidite"] - random.uniform(1.0, 2.5))
                else:
                    # Derive naturelle selon l'occupation de la salle
                    # Ventilation éteinte : le CO2 monte selon le nombre de personnes
                    drift_co2 = (s["occupation"] * 0.8) + random.uniform(-10, 18)
                    s["co2"] = min(2200.0, max(400.0, s["co2"] + drift_co2))
                    s["temperature"] = min(35.0, max(18.0, s["temperature"] + random.uniform(-0.2, 0.35)))
                    s["humidite"] = min(85.0, max(30.0, s["humidite"] + random.uniform(-0.8, 1.0)))

                # Message JSON envoye sur env/<salle>/telemetry (QoS 1 = recu au moins une fois)
                payload = {
                    "device_id": s["device_id"],
                    "room_id": room_id,
                    "nom": s["nom"],
                    "occupation": s["occupation"],
                    "exposition": s["exposition"],
                    "temperature": round(s["temperature"], 1),
                    "humidite": round(s["humidite"], 1),
                    "co2": round(s["co2"]),
                    "ventilation": s["ventilation"],
                    "horodatage": datetime.now(timezone.utc).isoformat(),
                }
                client.publish(f"env/{room_id}/telemetry", json.dumps(payload), qos=1)
        time.sleep(INTERVAL)
finally:
    client.loop_stop()
    client.disconnect()
