import sqlite3

DB_NAME = "turni.db"


# Apre la connessione al file del database
def crea_connessione():
    return sqlite3.connect(DB_NAME)


# Crea le tabelle se non esistono già
def inizializza_database():
    conn = crea_connessione()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS utenti (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            nome_completo TEXT,
            ruolo TEXT NOT NULL,
            attivo INTEGER DEFAULT 1
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS turni (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL,
            id_utente INTEGER NOT NULL,
            turno TEXT NOT NULL,
            FOREIGN KEY (id_utente) REFERENCES utenti(id)
        )
    """)

    conn.commit()
    conn.close()


# Inserisce un nuovo utente nel database
def aggiungi_utente(username, nome_completo, ruolo):
    try:
        conn = crea_connessione()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO utenti (username, nome_completo, ruolo)
            VALUES (?, ?, ?)
        """, (username, nome_completo, ruolo))

        id_utente = cursor.lastrowid
        conn.commit()
        conn.close()

        return id_utente

    except sqlite3.IntegrityError:
        return None


# Cerca un utente per username
def ottieni_utente(username):
    conn = crea_connessione()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, username, nome_completo, ruolo, attivo
        FROM utenti
        WHERE username = ?
    """, (username,))

    r = cursor.fetchone()
    conn.close()

    if not r:
        return None

    return {
        "id": r[0],
        "username": r[1],
        "nome_completo": r[2],
        "ruolo": r[3],
        "attivo": r[4],
    }


# Cerca un utente per nome completo
def ottieni_utente_per_nome(nome_completo):
    conn = crea_connessione()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, username, nome_completo, ruolo, attivo
        FROM utenti
        WHERE nome_completo = ?
    """, (nome_completo,))

    r = cursor.fetchone()
    conn.close()

    if not r:
        return None

    return {
        "id": r[0],
        "username": r[1],
        "nome_completo": r[2],
        "ruolo": r[3],
        "attivo": r[4],
    }


# Restituisce la lista di tutti gli utenti attivi
def ottieni_lista_utenti():
    conn = crea_connessione()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, username, nome_completo, ruolo
        FROM utenti
        WHERE attivo = 1
        ORDER BY nome_completo
    """)

    risultati = cursor.fetchall()
    conn.close()

    return [
        {"id": r[0], "username": r[1], "nome_completo": r[2], "ruolo": r[3]}
        for r in risultati
    ]

# Controlla se un utente ha già un turno in quella data
def verifica_turno_esistente(data, id_utente):
    conn = crea_connessione()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id FROM turni
        WHERE data = ? AND id_utente = ?
    """, (data, id_utente))

    r = cursor.fetchone()
    conn.close()

    return r is not None


# Inserisce un nuovo turno nel database
def aggiungi_turno(data, id_utente, turno):
    try:
        conn = crea_connessione()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO turni
            (data, id_utente, turno)
            VALUES (?, ?, ?)
        """, (data, id_utente, turno))

        id_turno = cursor.lastrowid
        conn.commit()
        conn.close()

        return id_turno

    except Exception:
        return None


# Restituisce tutti i turni con i dati dell'utente associato
def ottieni_tutti_turni():
    conn = crea_connessione()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            t.id, t.data, t.turno,
            u.username, u.nome_completo, u.ruolo, t.id_utente
        FROM turni t
        JOIN utenti u ON t.id_utente = u.id
        ORDER BY t.data
    """)

    risultati = cursor.fetchall()
    conn.close()

    return [
        {
            "id": r[0],
            "data": r[1],
            "turno": r[2],
            "username": r[3],
            "nome_completo": r[4],
            "ruolo": r[5],
            "id_utente": r[6],
        }
        for r in risultati
    ]


# Elimina un turno tramite il suo id
def elimina_turno(id_turno):
    try:
        conn = crea_connessione()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM turni WHERE id = ?", (id_turno,))
        success = cursor.rowcount > 0

        conn.commit()
        conn.close()

        return success

    except Exception:
        return False