import sqlite3
from datetime import date, timedelta
from flask import Flask, render_template, request, redirect

app = Flask(__name__)

def datenbank_vorbereiten():
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()
    zeiger.execute("""
        CREATE TABLE IF NOT EXISTS termine (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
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
            print("\n" + "=" * 50)
            print("AUTOMATISCHE E-MAIL-ERINNERUNG WIRD VERSENDET:")
            print(f"An:      {email}")
            print(f"Betreff: TerminWächter Erinnerung – {titel} (fällig am {datum_text})")
            print(f"Text:    Hallo, die Frist '{titel}' ist am {datum_text} fällig (Vorlaufzeit: {vorlauf_tage} Tage).")
            if notiz:
                print(f"Notiz:   {notiz}")
            print("=" * 50 + "\n")

            zeiger.execute("UPDATE termine SET erinnert = 1 WHERE id = ?", (termin_id,))

    verbindung.commit()
    verbindung.close()

@app.route("/", methods=["GET", "POST"])
def startseite():
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()

    if request.method == "POST":
        titel = request.form["titel"]
        datum = request.form["datum"]
        notiz = request.form["notiz"]
        email = request.form["email"]
        vorlauf_tage = int(request.form["vorlauf_tage"])
        zeiger.execute(
            "INSERT INTO termine (titel, datum, notiz, email, vorlauf_tage, erinnert) VALUES (?, ?, ?, ?, ?, 0)",
            (titel, datum, notiz, email, vorlauf_tage)
        )
        verbindung.commit()
        verbindung.close()
        erinnerungen_pruefen()
        return redirect("/")

    erinnerungen_pruefen()

    zeiger.execute("SELECT id, titel, datum, notiz, email, vorlauf_tage, erinnert FROM termine ORDER BY datum ASC")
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
        ueberfaellig=ueberfaellige_termine,
        anstehend=anstehende_termine
    )

@app.route("/bearbeiten/<int:termin_id>", methods=["GET", "POST"])
def termin_bearbeiten(termin_id):
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()

    if request.method == "POST":
        titel = request.form["titel"]
        datum = request.form["datum"]
        notiz = request.form["notiz"]
        email = request.form["email"]
        vorlauf_tage = int(request.form["vorlauf_tage"])
        zeiger.execute(
            "UPDATE termine SET titel = ?, datum = ?, notiz = ?, email = ?, vorlauf_tage = ?, erinnert = 0 WHERE id = ?",
            (titel, datum, notiz, email, vorlauf_tage, termin_id)
        )
        verbindung.commit()
        verbindung.close()
        return redirect("/")

    zeiger.execute("SELECT id, titel, datum, notiz, email, vorlauf_tage FROM termine WHERE id = ?", (termin_id,))
    ein_termin = zeiger.fetchone()
    verbindung.close()

    return render_template("bearbeiten.html", termin=ein_termin)

@app.route("/loeschen/<int:termin_id>", methods=["POST"])
def termin_loeschen(termin_id):
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()
    zeiger.execute("DELETE FROM termine WHERE id = ?", (termin_id,))
    verbindung.commit()
    verbindung.close()
    return redirect("/")

if __name__ == "__main__":
    datenbank_vorbereiten()
    app.run(debug=True)
