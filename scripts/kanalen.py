"""Bots van de andere kanalen: elk kanaal heeft zijn eigen bot in de groep.

  python scripts/kanalen.py <seconden>

Elke dag om 11:00 stuurt elke bot de post van die dag, met knoppen. Na een klik plant hij de post in via Buffer.
De posts, namen en instellingen staan NIET in deze openbare repository, maar in een privéopslag. Het GitHub-secret KANALEN bevat:
  {"opslag": "git@github.com:...", "sleutel": "<ssh-sleutel>", "chat": -100..., "eigenaar": 1,
   "kanalen": {"<sleutel>": {"token": "...", "naam": "...", "onderwerp": 5, "instagram": "<buffer-id>", "tiktok": "<buffer-id>",
               "buffer": "<eigen Buffer-sleutel, alleen als het kanaal een ander Buffer-account heeft dan BUFFER_API_KEY>"}}}
Tak `posts` (geschreven door de Mac): <kanaal>/<id>/post.json met de bestanden. Tak `staat` (geschreven door deze bot): <kanaal>.json.
Print nooit namen, titels of foutteksten: de logs van deze repository zijn openbaar.
"""
import base64, datetime as dt, html, json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

API, UPLOAD = "https://api.buffer.com", "https://uploads.buffer.com/uploads"
TZ = ZoneInfo("Europe/Brussels")
MUTATION = """mutation CreatePost($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id status dueAt } } ... on MutationError { message } } }"""


class Onzeker(Exception):
    """Buffer kreeg de opdracht misschien wel: niet opnieuw proberen zonder te kijken."""


def _key(eigen=None):
    k = eigen or os.environ.get("BUFFER_API_KEY", "").strip()
    if not k:
        raise RuntimeError("het GitHub-secret BUFFER_API_KEY ontbreekt nog")
    return k


def _gql(query, variables=None, key=None):
    r = requests.post(API, json={"query": query, "variables": variables or {}},
                      headers={"Authorization": f"Bearer {_key(key)}"}, timeout=45)
    r.raise_for_status()
    d = r.json()
    if d.get("errors"):
        raise RuntimeError(f"Buffer: {d['errors'][0].get('message', 'onbekende fout')}")
    return d["data"]


def _upload(org, name, data, key=None):
    mime = "video/mp4" if name.endswith(".mp4") else "image/png" if name.endswith(".png") else "image/jpeg"
    b = lambda s: base64.b64encode(s.encode()).decode()
    h = {"Authorization": f"Bearer {_key(key)}", "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream"}
    r = requests.post(UPLOAD, data=data, timeout=180, headers={**h, "Upload-Length": str(len(data)),
                      "Upload-Metadata": f"filename {b(name)},name {b(name)},filetype {b(mime)},organizationId {b(org)}"})
    r.raise_for_status()
    off, loc = int(r.headers.get("Upload-Offset") or 0), r.headers.get("Location", "")
    if off < len(data) and loc:
        r = requests.patch(loc if loc.startswith("http") else "https://uploads.buffer.com" + loc,
                           data=data[off:], timeout=180, headers={**h, "Upload-Offset": str(off)})
        r.raise_for_status()
    aid = r.headers.get("asset-id")
    if not aid and r.text.strip():
        j = r.json()
        aid = j.get("id") or (j.get("asset") or {}).get("id")
    if not aid:
        raise RuntimeError("Buffer gaf geen nummer terug voor het bestand")
    return aid


def _plan(channel, org, tekst, files, due, ai=False, key=None):
    info = _gql("query($o: OrganizationId!) { channels(input: { organizationId: $o }) { id service } }", {"o": org}, key)
    service = next((c["service"].lower() for c in info["channels"] if c["id"] == channel), None)
    if not service:
        raise RuntimeError("dit kanaal is niet (meer) gekoppeld in Buffer")
    video = files[0][0].endswith(".mp4")
    inp = {"channelId": channel, "text": tekst, "mode": "customScheduled" if due else "shareNow",
           "schedulingType": "automatic", "needsApproval": False,
           "assets": [{"video" if video else "image": {"id": _upload(org, n, d, key)}} for n, d in files]}
    if due:
        inp["dueAt"] = dt.datetime.fromtimestamp(due, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    if service == "instagram":
        inp["metadata"] = {"instagram": {"type": "reel" if video else "post", "shouldShareToFeed": True}}
    elif service == "tiktok":
        inp["metadata"] = {"tiktok": {"isAiGenerated": ai}}
    try:
        res = _gql(MUTATION, {"input": inp}, key).get("createPost") or {}
    except (requests.RequestException, ValueError) as e:
        raise Onzeker(type(e).__name__) from None
    if not res.get("post"):
        raise RuntimeError(f"Buffer weigert de post: {res.get('message', 'geen reden gegeven')}")
    return service


class Opslag:
    """Privéopslag in git. Eén slot voor alle bots, want ze delen dezelfde map."""

    def __init__(self, url, sleutel):
        self.map, self.slot = Path(tempfile.mkdtemp()), threading.RLock()
        self.env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        if sleutel:
            f = self.map / "sleutel"
            f.touch(0o600)
            f.write_text(sleutel.strip() + "\n")
            self.env["GIT_SSH_COMMAND"] = f"ssh -i {f} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
        for tak in ("posts", "staat"):
            self._git(self.map, "clone", "-q", "--depth", "1", "--single-branch", "-b", tak, url, tak)

    def _git(self, waar, *a):
        r = subprocess.run(["git", *a], cwd=waar, env=self.env, capture_output=True, text=True, timeout=300)
        if r.returncode:
            raise RuntimeError("de opslag is even niet bereikbaar")

    def ververs(self):
        with self.slot:
            for tak in ("posts", "staat"):  # de Mac vervangt de tak posts telkens volledig
                self._git(self.map / tak, "fetch", "-q", "--depth", "1", "origin", tak)
                self._git(self.map / tak, "reset", "-q", "--hard", "FETCH_HEAD")

    def posts(self, kanaal):
        uit = []
        for f in sorted((self.map / "posts" / kanaal).glob("*/post.json")):
            uit.append({**json.loads(f.read_text()), "map": f.parent})
        return sorted(uit, key=lambda p: p["wanneer"])

    def staat(self, kanaal):
        f = self.map / "staat" / f"{kanaal}.json"
        return json.loads(f.read_text()) if f.exists() else {}

    def zet(self, kanaal, pid, **velden):
        with self.slot:
            m = self.map / "staat"
            st = self.staat(kanaal)
            st.setdefault(pid, {}).update(velden)
            (m / f"{kanaal}.json").write_text(json.dumps(st, indent=1))
            self._git(m, "add", "-A")
            self._git(m, "-c", "user.name=bot", "-c", "user.email=bot@users.noreply.github.com", "commit", "-qm", "staat", "--allow-empty")
            self._git(m, "push", "-q", "origin", "HEAD:staat")


class Bot:
    UUR, HULP = 11, ("/vandaag: de post van vandaag\n/week: wat er de komende 7 dagen klaarstaat\n/status: wat is ingepland of overgeslagen\n\n"
                     "Elke dag om 11:00 stuur ik de post van die dag. Zonder jouw tik gaat er niets online.")

    def __init__(self, sleutel, k, cfg, opslag):
        self.sleutel, self.k, self.cfg, self.opslag = sleutel, k, cfg, opslag
        self.waar = {"chat_id": cfg["chat"], **({"message_thread_id": k["onderwerp"]} if k.get("onderwerp") else {})}
        self.offset = 0

    def call(self, methode, data=None, files=None, wacht=180):
        for _ in range(3):
            try:
                r = requests.post(f"https://api.telegram.org/bot{self.k['token']}/{methode}", data=data or {}, files=files, timeout=wacht).json()
            except (requests.RequestException, ValueError) as e:
                raise RuntimeError(f"Telegram is niet bereikbaar ({type(e).__name__})") from None  # de fout zelf bevat de token
            if r.get("ok"):
                return r["result"]
            rust = r.get("parameters", {}).get("retry_after")
            if not rust:
                break
            time.sleep(rust + 1)
        raise RuntimeError(f"Telegram weigert dit: {r.get('description')}")

    def zeg(self, tekst, **extra):
        return self.call("sendMessage", {**self.waar, "text": tekst[:4096], "link_preview_options": json.dumps({"is_disabled": True}), **extra})

    def toetsen(self, pid, telaat=False):
        d = lambda actie: f"k:{actie}:{pid}"
        nu = "nu" if telaat else ""
        if self.k.get("tiktok"):
            rijen = [[("🎵 Instagram via Buffer, TikTok zelf", d("ig" + nu))], [("✅ Allebei via Buffer", d("alle" + nu))]]
        else:
            rijen = [[("✅ Goedkeuren", d("ig" + nu))]]
        if telaat:
            rijen = [[("Nu posten: " + t, c) for t, c in rij] for rij in rijen]
        return json.dumps({"inline_keyboard": [[{"text": t, "callback_data": c} for t, c in rij] for rij in [*rijen, [("⏭️ Overslaan", d("weg"))]]]})

    def label(self, msg, tekst):
        self.call("editMessageReplyMarkup", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"],
                  "reply_markup": json.dumps({"inline_keyboard": [[{"text": tekst, "callback_data": "k:klaar:-"}]]})})

    def toon(self, p):
        """Stuur de post ter goedkeuring."""
        w = dt.datetime.fromisoformat(p["wanneer"])
        kop = f"{p['id']}, gepland op {w:%d/%m om %H:%M}\n\n{p['bijschrift'][:900]}"
        extra = {**self.waar, "caption": kop, "reply_markup": self.toetsen(p["id"], w.timestamp() < time.time() + 120)}
        if p.get("video"):
            with open(p["map"] / p["video"], "rb") as f:
                self.call("sendVideo", {**extra, "supports_streaming": "true"}, {"video": f})
        else:
            self.album(p["map"], p["slides"])
            self.call("sendMessage", {**self.waar, "text": kop, "reply_markup": extra["reply_markup"]})

    def album(self, map_, namen):
        b = {f"f{i}": (Path(n).name, (map_ / n).read_bytes()) for i, n in enumerate(namen)}
        self.call("sendMediaGroup", {**self.waar, "media": json.dumps([{"type": "photo", "media": f"attach://{n}"} for n in b])}, b)

    def tiktokpakket(self, p):
        """Alles om de post zelf in de TikTok-app te zetten."""
        t = p.get("tiktok") or {}
        if t.get("video"):
            with open(p["map"] / t["video"], "rb") as f:
                self.call("sendVideo", {**self.waar, "caption": ("Voor TikTok, zonder muziek.\n\n" + t.get("uitleg", ""))[:1024]}, {"video": f})
        elif t.get("slides"):
            self.album(p["map"], t["slides"])
            if t.get("uitleg"):
                self.zeg(t["uitleg"])
        self.zeg(f"Tik op de tekst om hem te kopiëren:\n\n<code>{html.escape((t.get('bijschrift') or p['bijschrift'])[:3500])}</code>", parse_mode="HTML")

    def klik(self, cq):
        msg = cq["message"]
        _, actie, pid = cq["data"].split(":", 2)
        if actie == "klaar":
            return
        self.opslag.ververs()
        p = next((x for x in self.opslag.posts(self.sleutel) if x["id"] == pid), None)
        st = self.opslag.staat(self.sleutel).get(pid, {})
        gedaan = st.get("gedaan", [])
        if st.get("status") in ("ingepland", "bezig", "onzeker"):
            self.label(msg, {"ingepland": "✅ Stond al ingepland"}.get(st["status"], "⚠️ Kijk eerst in Buffer"))
            return
        if actie == "weg":
            self.opslag.zet(self.sleutel, pid, status="overgeslagen")
            self.label(msg, "⏭️ Overgeslagen")
            return
        if not p:
            self.zeg(f"{pid} staat niet meer in de opslag. Ik heb niets gepost.")
            return
        nu, wat = actie.endswith("nu"), actie.removesuffix("nu")
        due = dt.datetime.fromisoformat(p["wanneer"]).timestamp()
        if not nu and due < time.time() + 120:  # te laat goedgekeurd: nooit ongevraagd meteen posten
            self.call("editMessageReplyMarkup", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"], "reply_markup": self.toetsen(pid, True)})
            self.zeg("Het geplande uur is voorbij. Kies Nu posten als hij toch nog online mag.")
            return
        self.opslag.zet(self.sleutel, pid, status="bezig")  # eerst vastleggen, dan pas posten: zo komt er nooit een dubbele
        self.label(msg, "⏳ Bezig...")
        doelen = [d for d in (["instagram", "tiktok"] if wat == "alle" else ["instagram"]) if d not in gedaan]
        try:
            org = _gql("{ account { organizations { id } } }", key=self.k.get("buffer"))["account"]["organizations"][0]["id"]
            for d in doelen:
                t = (p.get("tiktok") or {}) if d == "tiktok" else {}
                namen = [p["video"]] if p.get("video") else (t.get("slides") or p["slides"])
                files = [(Path(n).name, (p["map"] / n).read_bytes()) for n in namen]
                _plan(self.k[d], org, t.get("bijschrift") or p["bijschrift"], files, None if nu else due, bool(p.get("ai")), self.k.get("buffer"))
                gedaan.append(d)
        except Onzeker:
            self.opslag.zet(self.sleutel, pid, status="onzeker", gedaan=gedaan)
            self.label(msg, "⚠️ Kijk eerst in Buffer")
            self.zeg("Buffer antwoordde niet. Kijk in Buffer of de post er staat. Ik probeer niet opnieuw, om een dubbele post te vermijden.")
            return
        except Exception as e:  # noqa: BLE001
            self.opslag.zet(self.sleutel, pid, status="mislukt", gedaan=gedaan)
            self.call("editMessageReplyMarkup", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"], "reply_markup": self.toetsen(pid, nu)})
            self.zeg((f"Wel gelukt: {', '.join(gedaan)}. " if gedaan else "") + f"Niet gelukt: {e if isinstance(e, RuntimeError) else type(e).__name__}. Je kunt opnieuw tikken.")
            return
        self.opslag.zet(self.sleutel, pid, status="ingepland", gedaan=gedaan)
        self.label(msg, "🚀 Doorgestuurd om nu te posten" if nu else f"✅ Ingepland op {dt.datetime.fromtimestamp(due, TZ):%d/%m om %H:%M}")
        if wat == "ig" and self.k.get("tiktok"):
            self.tiktokpakket(p)

    def open_posts(self, dag=None):
        st = self.opslag.staat(self.sleutel)
        return [p for p in self.opslag.posts(self.sleutel) if (dag is None or p["wanneer"][:10] == dag)
                and st.get(p["id"], {}).get("status") not in ("ingepland", "bezig", "onzeker", "overgeslagen")]

    def opdracht(self, tekst):
        self.opslag.ververs()
        vandaag = dt.datetime.now(TZ).date()
        if tekst == "/vandaag":
            for p in self.open_posts(vandaag.isoformat()) or [None]:
                self.toon(p) if p else self.zeg("Voor vandaag staat er niets meer open.")
        elif tekst == "/week":
            st, tot = self.opslag.staat(self.sleutel), (vandaag + dt.timedelta(days=7)).isoformat()
            rijen = [f"{dt.datetime.fromisoformat(p['wanneer']):%d/%m %H:%M}  {p['id']}  {st.get(p['id'], {}).get('status', 'open')}"
                     for p in self.opslag.posts(self.sleutel) if vandaag.isoformat() <= p["wanneer"][:10] <= tot]
            self.zeg("\n".join(rijen) or "Er staat niets klaar voor de komende 7 dagen. Zet je Mac even aan om nieuwe posts klaar te zetten.")
        elif tekst == "/status":
            rijen = [f"{i}: {s['status']}" for i, s in sorted(self.opslag.staat(self.sleutel).items()) if s.get("status")][-10:]
            self.zeg("\n".join(rijen) or "Nog niets ingepland of overgeslagen.")
        elif tekst in ("/start", "/help"):
            self.zeg(self.HULP)

    def dagelijks(self, nu):
        """Om 11:00 de post van vandaag, één keer. Op zondag ook het overzicht van de week."""
        if nu.hour < self.UUR:
            return
        dag = nu.date().isoformat()
        if self.opslag.staat(self.sleutel).get("_dag", {}).get("laatst") == dag:
            return
        self.opslag.ververs()
        if self.opslag.staat(self.sleutel).get("_dag", {}).get("laatst") == dag:
            return
        self.opslag.zet(self.sleutel, "_dag", laatst=dag)
        for p in self.open_posts(dag):
            try:
                self.toon(p)
            except RuntimeError as e:
                self.zeg(f"De post van vandaag tonen lukte niet: {e}. Probeer /vandaag.")
        if nu.weekday() == 6:
            self.opdracht("/week")

    def ronde(self, wacht=50):
        for u in self.call("getUpdates", {"offset": self.offset, "timeout": wacht, "allowed_updates": json.dumps(["callback_query", "message"])}, wacht=wacht + 20):
            self.offset = u["update_id"] + 1
            cq, m = u.get("callback_query"), u.get("message") or {}
            wie = (cq or m).get("from", {}).get("id")
            if wie != self.cfg["eigenaar"]:
                continue
            try:
                if cq and cq.get("data", "").startswith("k:") and cq.get("message"):
                    try:
                        self.call("answerCallbackQuery", {"callback_query_id": cq["id"], "text": "Even bezig..."})
                    except RuntimeError:
                        pass  # een oude klik kan niet meer beantwoord worden, maar telt wel
                    self.klik(cq)
                elif m.get("text", "").startswith("/") and m["chat"]["id"] == self.cfg["chat"] and m.get("message_thread_id") == self.k.get("onderwerp"):
                    self.opdracht(m["text"].split()[0].split("@")[0])
            except Exception as e:  # noqa: BLE001
                print("fout:", type(e).__name__, flush=True)
                try:
                    self.zeg(f"Dat lukte niet: {e if isinstance(e, RuntimeError) else type(e).__name__}.")
                except RuntimeError:
                    pass

    def draai(self, tot):
        try:
            self.call("setMyCommands", {"commands": json.dumps([{"command": c, "description": t} for c, t in
                      (("vandaag", "De post van vandaag"), ("week", "Wat klaarstaat voor 7 dagen"), ("status", "Ingepland of overgeslagen"))])})
        except RuntimeError:
            pass
        while time.time() < tot:
            try:
                self.dagelijks(dt.datetime.now(TZ))
                self.ronde()
            except Exception as e:  # noqa: BLE001
                print("fout:", type(e).__name__, flush=True)
                time.sleep(15)


def main():
    ruw = os.environ.get("KANALEN", "").strip()
    if not ruw:
        return print("Geen andere kanalen ingesteld.")
    cfg = json.loads(ruw)
    for k in cfg["kanalen"].values():
        for geheim in filter(None, (k["token"], k.get("buffer"))):
            print(f"::add-mask::{geheim}", flush=True)
    opslag, tot = Opslag(cfg["opslag"], cfg.get("sleutel")), time.time() + float(sys.argv[1])
    draden = [threading.Thread(target=Bot(s, k, cfg, opslag).draai, args=(tot,)) for s, k in cfg["kanalen"].items()]
    for d in draden:
        d.start()
    for d in draden:
        d.join()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print("andere kanalen gestopt:", type(e).__name__)
