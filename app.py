from datetime import timedelta
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, get_jwt
from ldap3 import Server, Connection, ALL, SIMPLE, SUBTREE
import database

app = Flask(__name__)
CORS(app, supports_credentials=True)

# JWT 
app.config["JWT_SECRET_KEY"] = "f9xK3!lPq8zR2$uV7wY0tN4bC6dE1gH"
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=8)
jwt = JWTManager(app)

# Dominio
LDAP_SERVER = "sanita.local"
DOMAIN_DN = "DC=sanita,DC=local"

# Gruppi AD 
GRUPPI = {
    "Cardiologia_Admin": "CAPOSALA",
    "Cardiologia_Inf": "INFERMIERE",
}

# Cache password temporanea
user_credentials = {}

# Cache dei DN dei gruppi 
_group_dn_cache = {}



# Inizializzazione DB
database.inizializza_database()



# LDAP config
def _ldap_bind(username, password):
    server = Server(LDAP_SERVER, port=389, get_info=ALL)
    user_upn = f"{username}@sanita.local"

    conn = Connection(
        server,
        user=user_upn,
        password=password,
        authentication=SIMPLE,
        auto_bind=True,
        raise_exceptions=True,
    )
    return conn

# Cerca il DN completo del gruppo
def _find_group_dn(conn, group_cn):

    if group_cn in _group_dn_cache:
        return _group_dn_cache[group_cn]

    conn.search(
        search_base=DOMAIN_DN,
        search_filter=f"(&(objectClass=group)(cn={group_cn}))",
        search_scope=SUBTREE,
        attributes=["distinguishedName"],
        size_limit=1,
    )

    if not conn.entries:
        _group_dn_cache[group_cn] = None
        return None

    dn = str(conn.entries[0].entry_dn)
    _group_dn_cache[group_cn] = dn
    return dn

# Determina il ruolo dell'utente dai gruppi AD di appartenenza
def _role_from_memberof(member_of_values):
    
    if not member_of_values:
        return None

    for dn in member_of_values:
        dn = str(dn)
        if dn.startswith("CN="):
            cn = dn.split(",")[0].replace("CN=", "")
            if cn in GRUPPI:
                return GRUPPI[cn]

    return None

# Autenticazione LDAP
def autentica_ldap(username, password):
    
    conn = _ldap_bind(username, password)

    conn.search(
        search_base=DOMAIN_DN,
        search_filter=f"(&(objectCategory=person)(objectClass=user)(sAMAccountName={username}))",
        search_scope=SUBTREE,
        attributes=["displayName", "memberOf"],
        size_limit=1,
    )

    if not conn.entries:
        conn.unbind()
        return None

    entry = conn.entries[0]
    display_name = str(entry.displayName) if entry.displayName else username

    member_of = entry.memberOf.values if entry.memberOf else []
    ruolo = _role_from_memberof(member_of)

    # blocca l'accesso se l'utente non appartiene a nessun gruppo autorizzato
    if ruolo is None:
        conn.unbind()
        return None

    conn.unbind()
    return {"username": username, "nome": display_name, "ruolo": ruolo}


# Recupera gli utenti membri del gruppo da Active Directory
def ottieni_utenti_da_ad(username, password):
    conn = _ldap_bind(username, password)
    utenti = {}

    for group_cn in GRUPPI.keys():
        group_dn = _find_group_dn(conn, group_cn)
        if not group_dn:
            continue

        conn.search(
            search_base=DOMAIN_DN,
            search_filter=f"(&(objectClass=user)(memberOf={group_dn}))",
            search_scope=SUBTREE,
            attributes=["sAMAccountName", "displayName"]
        )

        for e in conn.entries:
            u = str(e.sAMAccountName)
            nome = str(e.displayName) if e.displayName else u
            utenti[u] = {"nome": nome}

    conn.unbind()
    lista = [{"nome": v["nome"]} for v in utenti.values()]
    lista.sort(key=lambda x: x["nome"])
    return lista

# Al primo login l'utente viene inserito nel database locale
def sincronizza_utente(username, nome_completo, ruolo):
    utente = database.ottieni_utente(username)
    if not utente:
        database.aggiungi_utente(username, nome_completo, ruolo)


# Rotte

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"ok": False, "msg": "Inserire username e password"}), 400

    try:
        info = autentica_ldap(username, password)
        if not info:
            return jsonify({"ok": False, "msg": "Credenziali non valide"}), 401

        # Cache password per query /api/utenti
        user_credentials[username] = password

        # Sincronizzazione nel DB locale
        sincronizza_utente(username, info["nome"], info["ruolo"])

        token = create_access_token(
            identity=username,
            additional_claims={"ruolo": info["ruolo"], "nome": info["nome"]},
        )

        return jsonify({"ok": True, "token": token, "ruolo": info["ruolo"], "nome": info["nome"]})

    except Exception:
        return jsonify({"ok": False, "msg": "Credenziali non valide"}), 401


@app.route("/api/utenti", methods=["GET"])
@jwt_required()
def get_utenti_ad():
    if get_jwt().get("ruolo") != "CAPOSALA":
        return jsonify({"ok": False, "msg": "Non autorizzato"}), 403

    username = get_jwt_identity()
    password = user_credentials.get(username)

    if not password:
        return jsonify({"ok": False, "utenti": [], "msg": "Sessione AD non disponibile"}), 401

    try:
        utenti = ottieni_utenti_da_ad(username, password)
        return jsonify({"ok": True, "utenti": utenti})
    except Exception:
        # se AD non è raggiungibile, usa il database locale
        utenti_db = database.ottieni_lista_utenti()
        utenti = [{"nome": u["nome_completo"]} for u in utenti_db]
        return jsonify({"ok": True, "utenti": utenti})


@app.route("/api/turni", methods=["GET", "POST"])
@jwt_required()
def gestione_turni():
    if request.method == "GET":
        turni_db = database.ottieni_tutti_turni()

        # Converte i dati dal formato database al formato per il frontend
        turni_frontend = [
            {"id": t["id"], "data": t["data"], "turno": t["turno"], "utente": t["nome_completo"]}
            for t in turni_db
        ]
        return jsonify({"ok": True, "turni": turni_frontend})

    # POST per CAPOSALA
    if get_jwt().get("ruolo") != "CAPOSALA":
        return jsonify({"ok": False, "msg": "Non autorizzato"}), 403

    data = request.get_json() or {}
    nome_utente = data.get("utente")
    data_turno = data.get("data")
    tipo_turno = data.get("turno")

    if not nome_utente or not data_turno or not tipo_turno:
        return jsonify({"ok": False, "msg": "Dati mancanti"}), 400

    utente_db = database.ottieni_utente_per_nome(nome_utente)
    if not utente_db:
        return jsonify({"ok": False, "msg": "Utente non trovato nel database"}), 404

    if database.verifica_turno_esistente(data_turno, utente_db["id"]):
        return jsonify({"ok": False, "msg": f"{nome_utente} ha già un turno assegnato in questa data"}), 409

    id_turno = database.aggiungi_turno(data=data_turno, id_utente=utente_db["id"], turno=tipo_turno)
    if not id_turno:
        return jsonify({"ok": False, "msg": "Errore nel salvataggio"}), 500

    return jsonify({
        "ok": True,
        "turno": {"id": id_turno, "data": data_turno, "turno": tipo_turno, "utente": nome_utente},
    })


@app.route("/api/turni/<int:tid>", methods=["DELETE"])
@jwt_required()
def elimina_turno(tid):
    if get_jwt().get("ruolo") != "CAPOSALA":
        return jsonify({"ok": False, "msg": "Non autorizzato"}), 403

    successo = database.elimina_turno(tid)
    return jsonify({"ok": successo})


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)