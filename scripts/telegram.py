"""Telegram-hulpmiddelen voor de videobot.
  python scripts/telegram.py setup            -> zoekt jouw chat-id en bewaart hem in config/telegram.json
  python scripts/telegram.py send "tekst"     -> stuurt een bericht
  python scripts/telegram.py video pad.mp4 "bijschrift"  -> stuurt een video
Token komt uit de omgevingsvariabele TELEGRAM_BOT_TOKEN (GitHub-secret).
"""
import json, os, sys
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config/telegram.json"
import re
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
if not TOKEN:
    raise SystemExit("TELEGRAM_BOT_TOKEN is leeg: het GitHub-secret bestaat niet of heeft een andere naam.")
if not re.fullmatch(r"\d+:[\w-]{30,}", TOKEN):
    raise SystemExit(f"TELEGRAM_BOT_TOKEN heeft niet de vorm 123456:ABC... (lengte {len(TOKEN)}, bevat ':' = {':' in TOKEN}).")
API = f"https://api.telegram.org/bot{TOKEN}"


GROEP = ROOT / "state/telegram_groep.json"  # gemaakt door /koppel in de groep; zonder dit bestand gaat alles naar het privégesprek


def chat_id():
    """Het privégesprek met Arno. Dit is ook zijn gebruikersnummer: alleen zijn klikken en berichten tellen."""
    return json.loads(CFG.read_text())["chat_id"]


def doel():
    """Waar de berichten van deze videobot heen gaan: het onderwerp in de groep, of het privégesprek."""
    if GROEP.exists():
        g = json.loads(GROEP.read_text())
        return {"chat_id": g["chat_id"], "message_thread_id": g["thread_id"]}
    return {"chat_id": chat_id()}


def naar_doel(method, data, **kw):
    """Lukt de groep niet (bot verwijderd, onderwerp weg), dan komt het bericht in het privégesprek."""
    try:
        return call(method, data={**data, **doel()}, **kw)
    except SystemExit:
        if not GROEP.exists():
            raise
        for f in (kw.get("files") or {}).values():
            f.seek(0)
        return call(method, data={**data, "chat_id": chat_id()}, **kw)


def koppel(msg):
    """/koppel in een groep met onderwerpen: maak het onderwerp voor dit kanaal en stuur voortaan alles daarheen."""
    chat = msg["chat"]
    terug = {"chat_id": chat["id"], **({"message_thread_id": msg["message_thread_id"]} if msg.get("is_topic_message") else {})}
    if not chat.get("is_forum"):
        call("sendMessage", data={**terug, "text": "Zet eerst Onderwerpen aan in de instellingen van deze groep en stuur daarna opnieuw /koppel."})
        return
    if GROEP.exists() and json.loads(GROEP.read_text())["chat_id"] == chat["id"]:
        call("sendMessage", data={**terug, "text": f"Deze groep is al gekoppeld. Groepsnummer: {chat['id']}"})
        return
    try:
        t = call("createForumTopic", data={"chat_id": chat["id"], "name": "Money, Mapped"})
    except SystemExit:
        call("sendMessage", data={**terug, "text": "Maak mij beheerder met het recht Onderwerpen beheren en stuur daarna opnieuw /koppel."})
        return
    GROEP.write_text(json.dumps({"chat_id": chat["id"], "thread_id": t["message_thread_id"]}, indent=1))
    call("sendMessage", data={**doel(), "text": f"Gekoppeld. Nieuwe video's komen voortaan hier. Groepsnummer: {chat['id']}"})


def call(method, **kw):
    r = requests.post(f"{API}/{method}", timeout=120, **kw)
    data = r.json()
    if not data.get("ok"):
        raise SystemExit(f"Telegram-fout bij {method}: {data.get('description')}")
    return data["result"]


def setup(wait_s=900):
    import time
    deadline = time.time() + wait_s
    while True:
        updates = call("getUpdates")
        chats = [u["message"]["chat"] for u in updates if "message" in u and u["message"]["chat"]["type"] == "private"]
        if chats or time.time() > deadline:
            break
        time.sleep(10)
    if not chats:
        raise SystemExit("Geen bericht gevonden. Stuur je bot eerst een bericht in Telegram en probeer opnieuw.")
    chat = chats[-1]
    CFG.parent.mkdir(exist_ok=True)
    CFG.write_text(json.dumps({"chat_id": chat["id"], "name": chat.get("first_name", "")}, indent=1))
    print(f"Chat gevonden voor {chat.get('first_name', '')}")


def send(text):
    naar_doel("sendMessage", {"text": text, "parse_mode": "HTML"})


def video(path, caption="", episode=None):
    data = {"caption": caption, "parse_mode": "HTML", "supports_streaming": "true"}
    if episode:  # knoppen om goed te keuren of te weigeren
        data["reply_markup"] = json.dumps({"inline_keyboard": [[
            {"text": "Posten", "callback_data": f"ok:{episode}"},
            {"text": "Weg", "callback_data": f"no:{episode}"},
        ]]})
    with open(path, "rb") as f:
        naar_doel("sendVideo", data, files={"video": f})


def poll(wait=0):
    """Verwerk knopdrukken: zet de status van elke aflevering in state/queue.json.
    wait > 0: wacht tot zoveel seconden op een nieuwe klik (long polling)."""
    q_path = ROOT / "state/queue.json"
    q_path.parent.mkdir(exist_ok=True)
    queue = json.loads(q_path.read_text()) if q_path.exists() else {}
    offset = queue.get("_offset", 0)
    updates = call("getUpdates", data={"offset": offset, "timeout": wait, "allowed_updates": json.dumps(["callback_query", "message"])})
    changed = []
    for u in updates:
        offset = max(offset, u["update_id"] + 1)
        cq = u.get("callback_query")
        m = u.get("message") or {}
        if m.get("text", "").split("@")[0].strip() == "/koppel" and str(m.get("from", {}).get("id")) == str(chat_id()):
            try:
                koppel(m)
                changed.append(("groep", "gekoppeld"))
            except (Exception, SystemExit) as e:  # noqa: BLE001
                print("koppelen mislukt:", type(e).__name__)
            continue
        if not cq or str(cq["from"]["id"]) != str(chat_id()):
            continue
        action, ep = cq["data"].split(":", 1)
        status = "approved" if action == "ok" else "rejected"
        queue.setdefault(ep, {})["status"] = status
        changed.append((ep, status))
        try:  # een oude klik kan niet meer beantwoord worden; de status telt wel
            call("answerCallbackQuery", data={"callback_query_id": cq["id"], "text": "Wordt gepost" if status == "approved" else "Weggegooid"})
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print("antwoord op klik mislukt:", e)
    queue["_offset"] = offset
    q_path.write_text(json.dumps(queue, indent=1))
    for ep, st in changed:
        print(f"{ep}: {st}")
    return changed


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "setup":
        setup()
    elif cmd == "send":
        send(sys.argv[2])
    elif cmd == "video":
        video(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "", sys.argv[4] if len(sys.argv) > 4 else None)
    elif cmd == "poll":
        poll()
    elif cmd == "watch":
        # Blijf luisteren; bij een klik meteen posten en status bewaren.
        # Een netwerkfout stopt de wachter niet: even wachten en opnieuw proberen.
        import subprocess, time, traceback
        end = time.time() + float(sys.argv[2] if len(sys.argv) > 2 else 3300)
        while time.time() < end:
            try:
                changed = poll(wait=50)
            except (Exception, SystemExit):  # noqa: BLE001
                traceback.print_exc()
                time.sleep(15)
                continue
            if changed:
                subprocess.run([sys.executable, str(ROOT / "scripts/publish.py")])
                subprocess.run(["bash", "-c", 'git add state && (git diff --cached --quiet || (git commit -qm "Status bijgewerkt" && git pull -q --rebase && git push -q))'], cwd=ROOT)
