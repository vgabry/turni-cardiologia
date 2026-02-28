/* ============ BLOCCO MULTI-TAB ============ */
var heartbeatInterval = null;
var isBlocked = false;

function altroTabAttivo() {
    var ultimoBattito = parseInt(localStorage.getItem("heartbeat") || "0", 10);
    return (Date.now() - ultimoBattito) < 3000;
}

function occupaTab() {
    heartbeatInterval = setInterval(function () {
        localStorage.setItem("heartbeat", Date.now().toString());
    }, 1000);
    localStorage.setItem("heartbeat", Date.now().toString());
}

function bloccaTab() {
    isBlocked = true;
    document.getElementById("tabBlockOverlay").classList.remove("hidden");
    document.getElementById("loginPage").classList.add("hidden");
    document.getElementById("dashboardPage").classList.add("hidden");
}

function tentaSblocco() {
    if (altroTabAttivo()) return;
    isBlocked = false;
    document.getElementById("tabBlockOverlay").classList.add("hidden");
    occupaTab();
    if (localStorage.getItem("token")) {
        avviaDashboard();
    } else {
        document.getElementById("loginPage").classList.remove("hidden");
    }
}

document.addEventListener("DOMContentLoaded", function () {
    if (altroTabAttivo()) {
        bloccaTab();
        setInterval(tentaSblocco, 2000);
    } else {
        occupaTab();
    }
});

window.addEventListener("beforeunload", function () {
    if (!isBlocked) {
        clearInterval(heartbeatInterval);
        localStorage.removeItem("heartbeat");
    }
});
/* ========================================== */


// dati turni
var turniData = [];

// modale bootstrap
var turnoModal = null;

// mesi
var mesi = [
    "Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
    "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"
];

// ordine per visualizzare i turni nella giornata
var ordineTurni = { "Mattina": 1, "Pomeriggio": 2, "Notte": 3, "Reperibilità": 4 };


// ----- LOGIN -----
async function doLogin() {
    var u = document.getElementById("username").value;
    var p = document.getElementById("password").value;

    try {
        var res = await fetch("/api/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: u, password: p })
        });

        var data = await res.json();

        if (data.ok) {
            localStorage.setItem("token", data.token);
            localStorage.setItem("ruolo", data.ruolo);
            localStorage.setItem("nome", data.nome);
            avviaDashboard();
        } else {
            alert(data.msg);
        }
    } catch (e) {
        alert("Errore di connessione");
    }
}


// ----- DASHBOARD -----
function avviaDashboard() {
    document.getElementById("loginPage").classList.add("hidden");
    document.getElementById("dashboardPage").classList.remove("hidden");

    document.getElementById("userDisplay").textContent = localStorage.getItem("nome") || "";

    // mostra pulsanti admin solo caposala
    if (localStorage.getItem("ruolo") !== "CAPOSALA") {
        document.getElementById("adminControls").classList.add("hidden");
    }

    turnoModal = new bootstrap.Modal(document.getElementById("turnoModal"));

    var sel = document.getElementById("selectMese");
    sel.innerHTML = "";
    for (var i = 0; i < mesi.length; i++) {
        sel.add(new Option(mesi[i], i));
    }
    sel.value = new Date().getMonth();

    caricaDati();
}


// ----- CARICAMENTO DATI -----
async function caricaDati() {
    var token = localStorage.getItem("token");

    // carica utenti (solo caposala)
    if (localStorage.getItem("ruolo") === "CAPOSALA") {
        try {
            var rU = await fetch("/api/utenti", {
                headers: { "Authorization": "Bearer " + token }
            });

            if (rU.status === 401) return logout();

            var dU = await rU.json();

            if (dU.ok) {
                var sel = document.getElementById("mUser");
                sel.innerHTML = "";
                for (var j = 0; j < dU.utenti.length; j++) {
                    sel.add(new Option(dU.utenti[j].nome, dU.utenti[j].nome));
                }
            }
        } catch (e) {
            // se fallisce AD, non viene bloccato tutto
        }
    }

    //  carica turni
    var rT = await fetch("/api/turni", {
        headers: { "Authorization": "Bearer " + token }
    });

    if (rT.status === 401) return logout();

    var dT = await rT.json();

    if (dT.ok) {
        turniData = dT.turni || [];
        renderCalendario();
    }
}


// ----- RENDER CALENDARIO -----
function renderCalendario() {
    var grid = document.getElementById("calendarGrid");
    grid.innerHTML = "";

    var meseIdx = parseInt(document.getElementById("selectMese").value, 10);
    var anno = new Date().getFullYear();

    var giorni = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];
    for (var i = 0; i < giorni.length; i++) {
        grid.innerHTML += "<div class='cal-header'>" + giorni[i] + "</div>";
    }

    var primoGiorno = new Date(anno, meseIdx, 1).getDay();
    var offset = (primoGiorno === 0) ? 6 : (primoGiorno - 1);
    var giorniTotali = new Date(anno, meseIdx + 1, 0).getDate();

    // celle vuote
    for (i = 0; i < offset; i++) {
        grid.innerHTML += "<div class='cal-day bg-light'></div>";
    }

    // giorni veri
    for (var d = 1; d <= giorniTotali; d++) {
        var mm = String(meseIdx + 1).padStart(2, "0");
        var dd = String(d).padStart(2, "0");
        var dataISO = anno + "-" + mm + "-" + dd;

        var html = "<div class='cal-day'><div class='day-num'>" + d + "</div>";

        // prendo i turni del giorno e li ordino
        var turniOggi = [];
        for (i = 0; i < turniData.length; i++) {
            if (turniData[i].data === dataISO) turniOggi.push(turniData[i]);
        }

        turniOggi.sort(function (a, b) {
            return (ordineTurni[a.turno] || 99) - (ordineTurni[b.turno] || 99);
        });

        // stampo i badge
        for (i = 0; i < turniOggi.length; i++) {
            var t = turniOggi[i];

            // colori richiesti
            var cls =
                t.turno === "Mattina" ? "bg-success text-white" :
                t.turno === "Pomeriggio" ? "bg-warning text-dark" :
                t.turno === "Notte" ? "bg-dark text-white" :
                t.turno === "Reperibilità" ? "bg-danger text-white" :
                "bg-secondary text-white";

            html +=
                "<div class='shift-badge " + cls + "' onclick='apriEdit(" + t.id + ")'>" +
                t.utente + "<br><small>" + t.turno + "</small></div>";
        }

        grid.innerHTML += html + "</div>";
    }
}


// ----- CRUD -----
function apriModale() {
    document.getElementById("editId").value = "";
    document.getElementById("btnDelete").classList.add("hidden");
    document.getElementById("mDate").valueAsDate = new Date();
    turnoModal.show();
}

function apriEdit(id) {
    if (localStorage.getItem("ruolo") !== "CAPOSALA") return;

    var t = null;
    for (var i = 0; i < turniData.length; i++) {
        if (turniData[i].id === id) {
            t = turniData[i];
            break;
        }
    }
    if (!t) return;

    document.getElementById("editId").value = id;
    document.getElementById("mDate").value = t.data;
    document.getElementById("mUser").value = t.utente;
    document.getElementById("mShift").value = t.turno;

    document.getElementById("btnDelete").classList.remove("hidden");
    turnoModal.show();
}

async function salvaTurno() {
    var id = document.getElementById("editId").value;
    var dataVal = document.getElementById("mDate").value;
    var utenteVal = document.getElementById("mUser").value;
    var turnoVal = document.getElementById("mShift").value;

    if (!dataVal || !utenteVal) {
        alert("Compila data e utente");
        return;
    }

    var token = localStorage.getItem("token");

    // elimina il vecchio turno e crea il nuovo
    if (id) {
        var del = await fetch("/api/turni/" + id, {
            method: "DELETE",
            headers: { "Authorization": "Bearer " + token }
        });

        if (del.status === 401) return logout();
    }

    var res = await fetch("/api/turni", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token
        },
        body: JSON.stringify({ data: dataVal, utente: utenteVal, turno: turnoVal })
    });

    if (res.status === 401) return logout();

    if (res.ok) {
        turnoModal.hide();
        caricaDati();
    } else {
        var errData = await res.json().catch(function() { return {}; });
        alert(errData.msg || "Errore nel salvataggio");
    }
}

async function eliminaTurno() {
    if (!confirm("Eliminare?")) return;

    var id = document.getElementById("editId").value;
    var token = localStorage.getItem("token");

    var res = await fetch("/api/turni/" + id, {
        method: "DELETE",
        headers: { "Authorization": "Bearer " + token }
    });

    if (res.status === 401) return logout();

    // aggiorno subito senza ricaricare tutto
    var nuovi = [];
    for (var i = 0; i < turniData.length; i++) {
        if (turniData[i].id != id) nuovi.push(turniData[i]);
    }
    turniData = nuovi;

    turnoModal.hide();
    renderCalendario();
}


// ----- UTILITY -----
function stampaPDF() {
    window.print();
}

function esportaCSV() {
    // esporta i turni in formato CSV
    var ws = XLSX.utils.json_to_sheet(turniData);
    var wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, "Turni");
    XLSX.writeFile(wb, "Turni_Cardiologia.csv");
}

function logout() {
    localStorage.clear();
    location.reload();
}