-- Salles surveillees (les seuils se reglent dans le tableau de bord)
CREATE TABLE IF NOT EXISTS rooms (
  room_id TEXT PRIMARY KEY,
  nom TEXT NOT NULL,
  occupation INTEGER NOT NULL DEFAULT 0,
  exposition TEXT NOT NULL DEFAULT 'Nord'
);

INSERT INTO rooms (room_id, nom, occupation, exposition) VALUES
  ('salle1', 'Salle 1', 42, 'Sud'),
  ('salle2', 'Salle 2', 6, 'Nord'),
  ('salle3', 'Salle 3', 18, 'Est')
ON CONFLICT (room_id) DO NOTHING;

-- Historique des mesures
CREATE TABLE IF NOT EXISTS telemetry (
  id SERIAL PRIMARY KEY,
  device_id TEXT NOT NULL,
  room_id TEXT NOT NULL REFERENCES rooms(room_id),
  temperature REAL NOT NULL,
  humidite REAL NOT NULL,
  co2 INTEGER NOT NULL,
  etat TEXT NOT NULL CHECK (etat IN ('normal', 'attention', 'critique')),
  ventilation TEXT NOT NULL DEFAULT 'OFF',
  horodatage TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index : accelere la recherche des dernieres mesures d'une salle
CREATE INDEX IF NOT EXISTS idx_telemetry_room_time
  ON telemetry (room_id, horodatage DESC);

-- Alertes : la ligne quand une salle passe en attention ou critique
CREATE TABLE IF NOT EXISTS alerts (
  id SERIAL PRIMARY KEY,
  room_id TEXT NOT NULL REFERENCES rooms(room_id),
  niveau TEXT NOT NULL CHECK (niveau IN ('attention', 'critique')),
  indicateur TEXT NOT NULL,
  valeur REAL NOT NULL,
  message TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Ordres de ventilation envoyes, automatiques ou manuels
CREATE TABLE IF NOT EXISTS commands (
  id SERIAL PRIMARY KEY,
  room_id TEXT NOT NULL REFERENCES rooms(room_id),
  actionneur TEXT NOT NULL DEFAULT 'ventilation',
  ordre TEXT NOT NULL CHECK (ordre IN ('ON', 'OFF')),
  origine TEXT NOT NULL CHECK (origine IN ('auto', 'manuel')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
