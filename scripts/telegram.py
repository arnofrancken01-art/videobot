"""Telegram-hulpmiddelen voor de videobot.
  python scripts/telegram.py setup            -> zoekt jouw chat-id en bewaart hem in config/telegram.json
  python scripts/telegram.py send "tekst"     -> stuurt een bericht
  python scripts/telegram.py video pad.mp4 "bijschrift"  -> stuurt een video
Token komt uit de omgevingsvariabele TELEGRAM_BOT_TOKEN (GitHub-secret).
"""
import json, os, sys, time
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


def probeer(method, data, pogingen=4, **kw):
    """Antwoordt Telegram niet (29 december: 120 s stil bij h012), probeer dan opnieuw. Een keer dubbel is beter dan geen video."""
    for i in range(pogingen):
        for f in (kw.get("files") or {}).values():
            f.seek(0)
        try:
            return call(method, data=data, **kw)
        except requests.RequestException as e:  # alleen de soort fout tonen: in de tekst staat het adres met de sleutel
            print(f"Telegram antwoordt niet bij {method} ({type(e).__name__}), poging {i + 1} van {pogingen}", flush=True)
            if i + 1 < pogingen:
                time.sleep(10 * (i + 1))
    raise SystemExit(f"Telegram bleef stil bij {method}, {pogingen} keer geprobeerd.")


def naar_doel(method, data, **kw):
    """Lukt de groep niet (bot verwijderd, onderwerp weg), dan komt het bericht in het privégesprek."""
    try:
        return probeer(method, {**data, **doel()}, **kw)
    except SystemExit:
        if not GROEP.exists():
            raise
        return probeer(method, {**data, "chat_id": chat_id()}, **kw)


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


def cijfers():
    """Live cijfers, rechtstreeks van YouTube: het kanaal, de vijf laatste en de vijf beste van de laatste 50 video's."""
    from publish import youtube_token
    kop = {"Authorization": f"Bearer {youtube_token()}"}

    def yt(pad, **p):
        r = requests.get(f"https://www.googleapis.com/youtube/v3/{pad}", params=p, headers=kop, timeout=30)
        r.raise_for_status()
        return r.json()["items"]
    ch = yt("channels", part="contentDetails,statistics", mine="true")[0]
    ids = [i["contentDetails"]["videoId"] for i in yt("playlistItems", part="contentDetails", playlistId=ch["contentDetails"]["relatedPlaylists"]["uploads"], maxResults=50)]
    vids = [v for v in yt("videos", part="snippet,status,statistics", id=",".join(ids)) if v["status"]["privacyStatus"] == "public"] if ids else []
    g = lambda v, s: int(v["statistics"].get(s, 0))
    n = lambda x: f"{x:,}".replace(",", ".")
    regel = lambda v: f"{v['snippet']['title'][:55]}\n   {n(g(v, 'viewCount'))} views, {n(g(v, 'likeCount'))} likes, {n(g(v, 'commentCount'))} reacties"
    laatst = sorted(vids, key=lambda v: v["snippet"]["publishedAt"], reverse=True)[:5]
    best = sorted(vids, key=lambda v: g(v, "viewCount"), reverse=True)[:5]
    return "\n".join([f"📊 {n(g(ch, 'subscriberCount'))} abonnees, {n(g(ch, 'viewCount'))} views in totaal", "", "🕐 Laatst gepost", *map(regel, laatst),
                      "", "🏆 Meeste views (laatste 50 video's)", *map(regel, best), "", "Live van YouTube."])


def in_mijn_onderwerp(m):
    """Alleen antwoorden in het eigen onderwerp of in het privégesprek: in de groep luisteren ook andere bots."""
    d = doel()
    return m["chat"]["id"] == chat_id() or (m["chat"]["id"] == d["chat_id"] and m.get("message_thread_id") == d.get("message_thread_id"))


def app():
    """Wat Arno koos in de app Kanalen. kanalen.py haalt het uit de privéopslag en zet het in dit bestand."""
    import kanalen
    try:
        d = json.loads(kanalen.APP_MM.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def keur(queue, ep, status):
    """Leg de keuze van Arno vast. Geeft terug waar de video naartoe gaat, als tekst."""
    item = queue.setdefault(ep, {})
    item["status"] = status
    if status != "approved":
        return ""
    try:
        import overal, publish
        if not publish.ep_path(ep).exists():  # deze video is gemaakt nadat deze luisterbeurt begon: haal hem op
            import subprocess
            subprocess.run(["git", "pull", "-q", "--rebase", "--autostash"], cwd=ROOT, timeout=120)
        w = re.fullmatch(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", str((app().get("uur") or {}).get(ep)))
        if w and "youtube" not in item.get("posts", {}):  # in de app verplaatst; staat hij al op YouTube, dan ligt het uur vast
            item["verplaatst"] = {"datum": w[1], "slot": w[2]}
        e = publish.aflevering(ep, item)
        overal.tik(item, e, publish.slot_uur(e))
        return " op " + ", ".join("TikTok/Facebook" if d == "zernio" else overal.NAMEN[d] for d in item["waar"]) if item["waar"] else ""
    except Exception as fout:  # noqa: BLE001  de tik zelf telt altijd
        print("plaatsen bepalen mislukt:", type(fout).__name__)
        return ""


def app_kliks():
    """Kliks uit de app: goedkeuren, weggooien en pauze. Elke klik telt één keer; het nummer staat in state/queue.json."""
    import kanalen, publish
    q_path, d = ROOT / "state/queue.json", app()
    if not d:
        return []
    queue = json.loads(q_path.read_text()) if q_path.exists() else {}
    klaar, changed = queue.get("_app", []), []
    if bool(d.get("pauze")) != bool(queue.get("_pauze")):  # scripts/dag.py maakt niets nieuws zolang dit aanstaat
        queue["_pauze"] = bool(d.get("pauze"))
        changed.append(("pauze", str(queue["_pauze"])))
    for c in kanalen.nieuwe_kliks(d.get("tik"), klaar):
        klaar = [*klaar, c["nr"]][-300:]
        changed.append((c["post"], "app"))
        if c.get("actie") not in ("alle", "weg") or queue.get(c["post"], {}).get("status") == "approved":
            continue
        if not publish.ep_path(c["post"]).exists():
            import subprocess
            subprocess.run(["git", "pull", "-q", "--rebase", "--autostash"], cwd=ROOT, timeout=120)
        if publish.ep_path(c["post"]).exists():
            keur(queue, c["post"], "approved" if c["actie"] == "alle" else "rejected")
    if changed:
        queue["_app"] = klaar
        q_path.write_text(json.dumps(queue, indent=1))
    return changed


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
        if m.get("text", "").split("@")[0].strip() == "/cijfers" and str(m.get("from", {}).get("id")) == str(chat_id()) and in_mijn_onderwerp(m):
            try:
                tekst = cijfers()
            except (Exception, SystemExit) as e:  # noqa: BLE001
                tekst = f"De cijfers van YouTube zijn even niet bereikbaar ({type(e).__name__})."
            try:
                import overal
                meer = overal.cijfers()
                tekst += f"\n\n📱 Instagram, TikTok en Facebook\n{meer}" if meer else ""
            except Exception as e:  # noqa: BLE001
                tekst += f"\n\nInstagram, TikTok en Facebook zijn even niet bereikbaar ({type(e).__name__})."
            try:
                naar_doel("sendMessage", {"text": tekst[:4096]})
            except (Exception, SystemExit) as e:  # noqa: BLE001
                print("cijfers sturen mislukt:", type(e).__name__)
            continue
        if not cq or str(cq["from"]["id"]) != str(chat_id()):
            continue
        action, ep = cq["data"].split(":", 1)
        status = "approved" if action == "ok" else "rejected"
        waar = keur(queue, ep, status)
        changed.append((ep, status))
        try:  # een oude klik kan niet meer beantwoord worden; de status telt wel
            call("answerCallbackQuery", data={"callback_query_id": cq["id"], "text": f"Wordt gepost{waar}" if status == "approved" else "Weggegooid"})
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
            try:
                changed += app_kliks()
            except (Exception, SystemExit) as e:  # noqa: BLE001
                print("kliks uit de app mislukt:", type(e).__name__)
            try:  # ook zonder klik: is het uur van een goedgekeurde video daar, of moet er iets nagekeken worden?
                import overal
                werk = overal.te_doen(json.loads((ROOT / "state/queue.json").read_text()))
            except Exception as e:  # noqa: BLE001
                print("wachtrij nakijken mislukt:", type(e).__name__)
                werk = False
            if changed or werk:
                subprocess.run([sys.executable, str(ROOT / "scripts/publish.py")])
                subprocess.run(["bash", "-c", 'git add state && (git diff --cached --quiet || (git commit -qm "Status bijgewerkt" && git pull -q --rebase && git push -q))'], cwd=ROOT)
