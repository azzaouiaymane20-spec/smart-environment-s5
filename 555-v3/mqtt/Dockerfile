# Image Node-RED personnalisee
FROM nodered/node-red:4.1
WORKDIR /usr/src/node-red
# Installe les deux modules : tableau de bord et acces PostgreSQL
RUN npm install --no-audit --no-fund --omit=dev @flowfuse/node-red-dashboard@1.39.0 node-red-contrib-postgresql@0.16.2
# Copie la configuration (settings.js) et le flux (flows.json)
COPY settings.js flows.json ./smartenv/

# Le flux par defaut de l'image appartient a root : on le supprime
# et on donne le dossier /data a l'utilisateur node-red (evite l'erreur EACCES)
USER root
RUN rm -f /data/flows.json && chown -R node-red:root /data
# Retour a un utilisateur sans privileges
USER node-red

# Indique a Node-RED quel fichier de configuration utiliser
CMD ["--settings", "/usr/src/node-red/smartenv/settings.js"]

#r
