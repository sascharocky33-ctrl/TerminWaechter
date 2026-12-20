import os
import sqlite3
import smtplib
from email.message import EmailMessage
from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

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
        print(f"E-Mail erfolgreich gesendet an: {empfaenger}")
        return True
    except Exception as fehler:
        print(f"Fehler beim E-Mail-Versand: {fehler}")
        return False

def taegliche_pruefung():
    print("Starte tägliche Termin-Prüfung...")
    heute = date.today()
    verbindung = sqlite3.connect("termine.db")
    zeiger = verbindung.cursor()

    zeiger.execute(
        "SELECT id, titel, datum, notiz, email, vorlauf_tage FROM termine WHERE erinnert = 0"
    )
    offene_termine = zeiger.fetchall()

    gesendet_anzahl = 0

    for termin in offene_termine:
        termin_id, titel, datum_text, notiz, email, vorlauf_tage = termin
        faellig_am = date.fromisoformat(datum_text)
        erinnerung_ab = faellig_am - timedelta(days=vorlauf_tage)

        if heute >= erinnerung_ab:
            betreff = f"TerminWächter Erinnerung: {titel} (fällig am {datum_text})"
            text = (
                f"Hallo,\n\n"
                f"dies ist Ihre automatische Erinnerung vom TerminWächter:\n\n"
                f"Frist / Termin: {titel}\n"
                f"Fälligkeitsdatum: {datum_text}\n"
                f"Eingestellte Vorlaufzeit: {vorlauf_tage} Tage\n"
            )
            if notiz:
                text += f"Notiz: {notiz}\n"
            text += "\nViele Grüße\nIhr TerminWächter-Team"

            erfolgreich = email_senden(email, betreff, text)
            if erfolgreich:
                zeiger.execute("UPDATE termine SET erinnert = 1 WHERE id = ?", (termin_id,))
                gesendet_anzahl += 1

    verbindung.commit()
    verbindung.close()
    print(f"Prüfung beendet. Versendete Erinnerungen: {gesendet_anzahl}")

if __name__ == "__main__":
    taegliche_pruefung()
