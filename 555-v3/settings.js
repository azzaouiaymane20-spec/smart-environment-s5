// Configuration Node-RED : import automatique du flux + mots de passe
// Modules : fichiers, chemins, chiffrement des mots de passe
const fs = require("fs");
const path = require("path");
const bcrypt = require("bcryptjs");

const env = process.env;
const userDir = env.SMARTENV_USERDIR || "/data";

// Arrete le demarrage si une variable obligatoire manque dans .env
for (const name of ["MQTT_USER", "MQTT_PASSWORD", "NODERED_ADMIN_USER", "NODERED_ADMIN_PASSWORD", "NODERED_CREDENTIAL_SECRET"]) {
    if (!env[name]) throw new Error("Variable manquante dans .env : " + name);
}

// Copie le flux au premier demarrage, puis a chaque nouvelle version de flows.json
// (les modifications faites dans l'editeur sont gardees dans flows.json.sauvegarde)
const source = path.join(__dirname, "flows.json");
const cible = path.join(userDir, "flows.json");
const marker = path.join(userDir, ".smartenv-installed");
const version = require("crypto").createHash("sha256").update(fs.readFileSync(source)).digest("hex");
if (!fs.existsSync(marker) || fs.readFileSync(marker, "utf8") !== version) {
    if (fs.existsSync(cible)) fs.copyFileSync(cible, cible + ".sauvegarde");
    fs.copyFileSync(source, cible);
    // Identifiants MQTT, chiffres par Node-RED au premier deploiement
    fs.writeFileSync(path.join(userDir, "flows_cred.json"), JSON.stringify({
        cfg_mqtt_broker: { user: env.MQTT_USER, password: env.MQTT_PASSWORD }
    }));
    fs.writeFileSync(marker, version);
}

// Page de connexion du tableau de bord (session par cookie signe, 8 h)
const crypto = require("crypto");
// Duree d'une session, nom du cookie et cle secrete de signature
const DUREE_MS = 8 * 60 * 60 * 1000;
const COOKIE = "smartenv_session";
const key = env.NODERED_CREDENTIAL_SECRET + "|" + env.NODERED_ADMIN_USER + "|" + env.NODERED_ADMIN_PASSWORD;

// sign : signature du cookie (impossible a fabriquer sans la cle)
// same : comparaison qui ne revele rien par son temps de reponse
const sign = value => crypto.createHmac("sha256", key).update(String(value)).digest("hex");
const same = (a, b) => crypto.timingSafeEqual(
    crypto.createHash("sha256").update(String(a)).digest(),
    crypto.createHash("sha256").update(String(b)).digest()
);

// Vrai si le navigateur presente un cookie valide et non expire
function connected(headers) {
    const found = (headers.cookie || "").split(";").map(c => c.trim()).find(c => c.startsWith(COOKIE + "="));
    if (!found) return false;
    const [expire, signature] = found.slice(COOKIE.length + 1).split(".");
    return Number(expire) > Date.now() && same(signature || "", sign(expire));
}

// HttpOnly : illisible par JavaScript ; SameSite : non envoye par d'autres sites
const cookie = (value, maxAge) => COOKIE + "=" + value + "; Path=/; HttpOnly; SameSite=Strict; Max-Age=" + maxAge;

// Code HTML de la page de connexion
const loginPage = error => `<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connexion - Smart Environment</title>
<style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f1f5f9;color:#0f172a;font-family:system-ui,sans-serif}
form{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:28px;width:min(340px,86vw)}
h1{font-size:21px;margin:0 0 4px}p{font-size:13px;color:#64748b;margin:0 0 18px}
label{display:block;font-size:13px;font-weight:600;margin-bottom:14px}
input{display:block;box-sizing:border-box;width:100%;margin-top:6px;padding:10px;border:1px solid #cbd5e1;border-radius:7px;font-size:14px}
button{width:100%;padding:11px;border:0;border-radius:7px;background:#0f172a;color:#fff;font-weight:600;font-size:14px;cursor:pointer}
.err{color:#b91c1c;background:#fee2e2;border-radius:7px;padding:8px 10px}
</style></head><body>
<form method="post" action="/dashboard/login">
<h1>Smart Environment</h1><p>Connectez-vous pour accéder au tableau de bord.</p>
${error ? '<p class="err" role="alert">' + error + "</p>" : ""}
<label>Nom d’utilisateur<input name="username" autocomplete="username" required autofocus></label>
<label>Mot de passe<input name="password" type="password" autocomplete="current-password" required></label>
<button type="submit">Se connecter</button>
</form></body></html>`;

// Envoie une page HTML
function send(res, status, html) {
    res.statusCode = status;
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.setHeader("Cache-Control", "no-store");
    res.end(html);
}

// Enregistre le cookie puis renvoie vers le tableau de bord
function redirect(res, setCookie) {
    res.statusCode = 303;
    res.setHeader("Set-Cookie", setCookie);
    res.setHeader("Location", "/dashboard/salles");
    res.end();
}

// Controle execute avant chaque requete vers /dashboard
function dashboardAuth(req, res, next) {
    const url = req.originalUrl.split("?")[0];

    // Deconnexion : efface le cookie
    if (url === "/dashboard/logout") return redirect(res, cookie("", 0));

    // Traitement du formulaire (attente d'1 s apres un echec)
    if (url === "/dashboard/login" && req.method === "POST") {
        const check = form => {
            const userOk = same(form.username || "", env.NODERED_ADMIN_USER);
            const passOk = same(form.password || "", env.NODERED_ADMIN_PASSWORD);
            if (userOk && passOk) {
                const expire = Date.now() + DUREE_MS;
                return redirect(res, cookie(expire + "." + sign(expire), DUREE_MS / 1000));
            }
            setTimeout(() => send(res, 401, loginPage("Nom d’utilisateur ou mot de passe incorrect.")), 1000);
        };
        // Node-RED a parfois deja decode le formulaire avant ce middleware
        if (req.readableEnded) return check(req.body || {});
        let body = "";
        req.on("data", chunk => {
            body += chunk;
            if (body.length > 2000) req.destroy();
        });
        req.on("end", () => check(Object.fromEntries(new URLSearchParams(body))));
        return;
    }

    // Session valide : acces autorise ; sinon page de connexion
    if (connected(req.headers)) {
        res.setHeader("Cache-Control", "no-store");
        return next();
    }
    send(res, 401, loginPage(""));
}

// Configuration lue par Node-RED
module.exports = {
    // Fichier du flux et port web
    flowFile: "flows.json",
    uiPort: env.PORT || 1880,
    // Cle qui chiffre les identifiants enregistres
    credentialSecret: env.NODERED_CREDENTIAL_SECRET,
    // Connexion a l'editeur Node-RED (mot de passe hache avec bcrypt)
    adminAuth: {
        type: "credentials",
        users: [{
            username: env.NODERED_ADMIN_USER,
            password: bcrypt.hashSync(env.NODERED_ADMIN_PASSWORD, 8),
            permissions: "*"
        }]
    },
    // Protection de la page et de la connexion temps reel du tableau de bord
    dashboard: {
        middleware: dashboardAuth,
        ioMiddleware: (socket, next) => {
            if (connected(socket.handshake.headers)) return next();
            next(new Error("Authentification requise"));
        }
    }
};
