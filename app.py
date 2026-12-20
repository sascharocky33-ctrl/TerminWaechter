import os
import sqlite3
import smtplib
from email.message import EmailMessage
from datetime import date, timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "terminwaechter-lokaler-test-schluessel")

@app.template_filter("deutsches_datum")
def deutsches_datum_filter(datum_text):
    try:
        jahr, monat, tag = datum_text.split("-")
        return f"{tag}.{monat}.{jahr}"
    except Exception:
        return datum_text

def datenbank_vorbereiten():
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()
    zeiger.execute("""
        CREATE TABLE IF NOT EXISTS firmen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            firmenname TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            passwort_hash TEXT NOT NULL
        )
    """)
    zeiger.execute("""
        CREATE TABLE IF NOT EXISTS termine (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            firma_id INTEGER NOT NULL,
            titel TEXT NOT NULL,
            datum TEXT NOT NULL,
            notiz TEXT,
            email TEXT NOT NULL,
            vorlauf_tage INTEGER DEFAULT 7,
            erinnert INTEGER DEFAULT 0
        )
    """)
    verbindung.commit()
    verbindung.close()

def email_senden(empfaenger, betreff, inhalt):
    absender = os.getenv("GMAIL_ABSENDER")
    passwort = os.getenv("GMAIL_PASSWORT")

    if not absender or not passwort:
        print("FEHLER: GMAIL_ABSENDER oder GMAIL_PASSWORT fehlt in der .env-Datei!")
        return False

    nachricht = EmailMessage()
    nachricht["Subject"] = betreff
    nachricht["From"] = f"TerminWächter <{absender}>"
    nachricht["To"] = empfaenger
    nachricht.set_content(inhalt)

    try:
        server_adresse = "smtp" + ".gmail.com"
        with smtplib.SMTP_SSL(server_adresse, 465) as server:
            server.login(absender, passwort)
            server.send_message(nachricht)
        print(f"Echte E-Mail erfolgreich gesendet an: {empfaenger}")
        return True
    except Exception as fehler:
        print(f"Fehler beim E-Mail-Versand: {fehler}")
        return False

def erinnerungen_pruefen():
    heute = date.today()
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()

    zeiger.execute(
        "SELECT id, titel, datum, notiz, email, vorlauf_tage FROM termine WHERE erinnert = 0"
    )
    offene_termine = zeiger.fetchall()

    for termin in offene_termine:
        termin_id, titel, datum_text, notiz, email, vorlauf_tage = termin
        faellig_am = date.fromisoformat(datum_text)
        erinnerung_ab = faellig_am - timedelta(days=vorlauf_tage)

        if heute >= erinnerung_ab:
            datum_de = deutsches_datum_filter(datum_text)
            betreff = f"TerminWächter Erinnerung: {titel} (fällig am {datum_de})"
            text = (
                f"Hallo,\n\n"
                f"dies ist Ihre automatische Erinnerung vom TerminWächter:\n\n"
                f"Frist / Termin: {titel}\n"
                f"Fälligkeitsdatum: {datum_de}\n"
                f"Eingestellte Vorlaufzeit: {vorlauf_tage} Tage\n"
            )
            if notiz:
                text += f"Notiz: {notiz}\n"
            text += "\nViele Grüße\nIhr TerminWächter-Team"

            erfolgreich = email_senden(email, betreff, text)
            if erfolgreich:
                zeiger.execute("UPDATE termine SET erinnert = 1 WHERE id = ?", (termin_id,))

    verbindung.commit()
    verbindung.close()

@app.route("/impressum")
def impressum():
    return render_template("impressum.html")

@app.route("/datenschutz")
def datenschutz():
    return render_template("datenschutz.html")

@app.route("/registrieren", methods=["GET", "POST"])
def registrieren():
    if request.method == "POST":
        firmenname = request.form["firmenname"]
        email = request.form["email"].strip().lower()
        passwort = request.form["passwort"]
        passwort_hash = generate_password_hash(passwort)

        verbindung = sqlite3.connect("termine.db")
        zeiger = verbindung.cursor()
        try:
            zeiger.execute(
                "INSERT INTO firmen (firmenname, email, passwort_hash) VALUES (?, ?, ?)",
                (firmenname, email, passwort_hash)
            )
            verbindung.commit()
            firma_id = zeiger.lastrowid
            verbindung.close()

            session["firma_id"] = firma_id
            session["firmenname"] = firmenname
            session["firmen_email"] = email
            return redirect("/")
        except sqlite3.IntegrityError:
            verbindung.close()
            return render_template("registrieren.html", fehler="Diese E-Mail-Adresse ist bereits registriert.")

    return render_template("registrieren.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        passwort = request.form["passwort"]

        verbindung = sqlite3.connect("termine.db")
        zeiger = verbindung.cursor()
        zeiger.execute("SELECT id, firmenname, passwort_hash FROM firmen WHERE email = ?", (email,))
        firma = zeiger.fetchone()
        verbindung.close()

        if firma and check_password_hash(firma[2], passwort):
            session["firma_id"] = firma[0]
            session["firmenname"] = firma[1]
            session["firmen_email"] = email
            return redirect("/")
        else:
            return render_template("login.html", fehler="E-Mail-Adresse oder Passwort ist falsch.")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/", methods=["GET", "POST"])
def startseite():
    if "firma_id" not in session:
        return render_template("willkommen.html")

    firma_id = session["firma_id"]
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()

    if request.method == "POST":
        titel = request.form["titel"]
        datum = request.form["datum"]
        notiz = request.form["notiz"]
        email = request.form["email"]
        vorlauf_tage = int(request.form["vorlauf_tage"])
        zeiger.execute(
            "INSERT INTO termine (firma_id, titel, datum, notiz, email, vorlauf_tage, erinnert) VALUES (?, ?, ?, ?, ?, ?, 0)",
            (firma_id, titel, datum, notiz, email, vorlauf_tage)
        )
        verbindung.commit()
        verbindung.close()
        erinnerungen_pruefen()
        return redirect("/")

    erinnerungen_pruefen()

    zeiger.execute(
        "SELECT id, titel, datum, notiz, email, vorlauf_tage, erinnert FROM termine WHERE firma_id = ? ORDER BY datum ASC",
        (firma_id,)
    )
    alle_termine = zeiger.fetchall()
    verbindung.close()

    heute = date.today().isoformat()
    ueberfaellige_termine = []
    anstehende_termine = []

    for termin in alle_termine:
        if termin[2] < heute:
            ueberfaellige_termine.append(termin)
        else:
            anstehende_termine.append(termin)

    return render_template(
        "index.html",
        firmenname=session["firmenname"],
        firmen_email=session.get("firmen_email", ""),
        ueberfaellig=ueberfaellige_termine,
        anstehend=anstehende_termine
    )

@app.route("/bearbeiten/<int:termin_id>", methods=["GET", "POST"])
def termin_bearbeiten(termin_id):
    if "firma_id" not in session:
        return redirect("/login")

    firma_id = session["firma_id"]
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()

    if request.method == "POST":
        titel = request.form["titel"]
        datum = request.form["datum"]
        notiz = request.form["notiz"]
        email = request.form["email"]
        vorlauf_tage = int(request.form["vorlauf_tage"])
        zeiger.execute(
            "UPDATE termine SET titel = ?, datum = ?, notiz = ?, email = ?, vorlauf_tage = ?, erinnert = 0 WHERE id = ? AND firma_id = ?",
            (titel, datum, notiz, email, vorlauf_tage, termin_id, firma_id)
        )
        verbindung.commit()
        verbindung.close()
        return redirect("/")

    zeiger.execute(
        "SELECT id, titel, datum, notiz, email, vorlauf_tage FROM termine WHERE id = ? AND firma_id = ?",
        (termin_id, firma_id)
    )
    ein_termin = zeiger.fetchone()
    verbindung.close()

    if not ein_termin:
        return redirect("/")

    return render_template("bearbeiten.html", termin=ein_termin)

@app.route("/loeschen/<int:termin_id>", methods=["POST"])
def termin_loeschen(termin_id):
    if "firma_id" not in session:
        return redirect("/login")

    firma_id = session["firma_id"]
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()
    zeiger.execute("DELETE FROM termine WHERE id = ? AND firma_id = ?", (termin_id, firma_id))
    verbindung.commit()
    verbindung.close()
    return redirect("/")

datenbank_vorbereiten()

if __name__ == "__main__":
    app.run(debug=True)
