"""Bots van de andere kanalen: elk kanaal heeft zijn eigen bot in de groep.

  python scripts/kanalen.py <seconden>

Elke dag om 11:00 stuurt elke bot de post van die dag, met knoppen. Na een klik plant hij de post in via Buffer.
De posts, namen en instellingen staan NIET in deze openbare repository, maar in een privéopslag. Het GitHub-secret KANALEN bevat:
  {"opslag": "git@github.com:...", "sleutel": "<ssh-sleutel>", "chat": -100..., "eigenaar": 1,
   "kanalen": {"<sleutel>": {"token": "...", "naam": "...", "onderwerp": 5, "instagram": "<buffer-id>", "tiktok": "<buffer-id>",
               "buffer": "<eigen Buffer-sleutel, alleen als het kanaal een ander Buffer-account heeft dan BUFFER_API_KEY>",
               "extra": {"facebook": {"id": "<buffer-id>"}, "youtube": {"id": "<buffer-id>", "per_dag": 1}},   (naar keuze)
               "zernio": "<Zernio-sleutel>", met "extra": {"youtube": {"id": "<zernio-id>", "via": "zernio"}}  (naar keuze)
               "youtube": "<refresh-token>", met "extra": {"youtube": {"id": "eigen", "via": "youtube"}}  (naar keuze; client uit YOUTUBE_CLIENT_ID en _SECRET)
               "avond": 19   (naar keuze: toon om 19:00 de posts van morgen, in plaats van om 11:00 die van vandaag)}}}
Tak `posts` (geschreven door de Mac): <kanaal>/<id>/post.json met de bestanden. Tak `staat` (geschreven door deze bot): <kanaal>.json.
Tak `app` (geschreven door de app Kanalen op de Mac van Arno): app.json met zijn kliks. Elke klik heeft een nummer en telt hooguit
één keer en één dag lang: {"kanalen": {"<kanaal>": {"tik": [{"nr": "...", "post": "...", "actie": "alle", "op": 1798541166}]}}}.
Die van Money, Mapped geeft deze bot via het bestand APP_MM door aan telegram.py.
Print nooit namen, titels of foutteksten: de logs van deze repository zijn openbaar.
"""
import base64, datetime as dt, html, json, os, re, subprocess, sys, tempfile, threading, time, uuid
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

ZERNIO = "https://api.zernio.com/v2"
YT_CATEGORIE = "27"  # Education; Buffer weigert een YouTube-post zonder categorie
API, UPLOAD = "https://api.buffer.com", "https://uploads.buffer.com/uploads"
TZ = ZoneInfo("Europe/Brussels")
MUTATION = """mutation CreatePost($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id status dueAt } } ... on MutationError { message } } }"""


class Vol(Exception):
    """Vandaag kan er op dit platform niets meer bij."""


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


ONTHOUD = {}  # organisatie en kanalen per Buffer-sleutel: gratis zijn er maar 1.000 vragen per kanaal per 30 dagen
WACHTRIJ = 9  # Buffer houdt gratis 10 posts per kanaal vast; één plaats blijft vrij voor Arno zelf


def _org(key=None):
    s = ("org", key)
    if s not in ONTHOUD:
        ONTHOUD[s] = _gql("{ account { organizations { id } } }", key=key)["account"]["organizations"][0]["id"]
    return ONTHOUD[s]


def _dienst(channel, org, key=None):
    s = ("kanalen", key)
    if channel not in ONTHOUD.get(s, {}):
        info = _gql("query($o: OrganizationId!) { channels(input: { organizationId: $o }) { id service } }", {"o": org}, key)
        ONTHOUD[s] = {c["id"]: c["service"].lower() for c in info["channels"]}
    return ONTHOUD[s].get(channel)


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


def _plan(channel, org, tekst, files, due, ai=False, key=None, titel=""):
    service = _dienst(channel, org, key)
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
    elif service == "facebook":
        inp["metadata"] = {"facebook": {"type": "reel" if video else "post"}}
    elif service == "youtube":
        inp["metadata"] = {"youtube": {"title": _titel(titel, tekst), "type": "short", "privacy": "public", "categoryId": YT_CATEGORIE, "madeForKids": False, "isAiGenerated": ai}}
    try:
        res = _gql(MUTATION, {"input": inp}, key).get("createPost") or {}
    except (requests.RequestException, ValueError) as e:
        if 400 <= getattr(getattr(e, "response", None), "status_code", 0) < 500:
            raise  # zeker geweigerd, dus opnieuw proberen is veilig
        raise Onzeker(type(e).__name__) from None
    if not res.get("post"):
        raise RuntimeError(f"Buffer weigert de post: {res.get('message', 'geen reden gegeven')}")
    return res["post"]["id"]


def _titel(titel, tekst):
    """YouTube wil een titel van hoogstens 100 tekens, zonder < en >."""
    return ((titel or "").strip() or next((x.strip() for x in tekst.splitlines() if x.strip()), "Video")).replace("<", "").replace(">", "")[:100]


def _zernio(sleutel, soort, account, tekst, titel, naam, data, due, ai=False, vast=None):
    """Eén video via Zernio: uploaden, bevestigen, inplannen. Geeft het nummer van de post terug.
    vast: een nummer dat bij deze post hoort. Komt dezelfde opdracht twee keer, dan maakt Zernio er toch maar één post van."""
    def vraag(pad, body, merk=None):
        r = requests.post(ZERNIO + pad, json=body, headers={"Authorization": f"Bearer {sleutel}", "Idempotency-Key": merk or str(uuid.uuid4())}, timeout=90)
        if 400 <= r.status_code < 500:
            try:
                fout = r.json()["error"]
                reden = fout["message"]
            except (ValueError, KeyError, TypeError):
                fout, reden = {}, f"code {r.status_code}"
            if fout.get("code") == "duplicate_content" and (fout.get("details") or {}).get("existingPostId"):
                return {"id": fout["details"]["existingPostId"]}  # stond er al
            if fout.get("code") in ("idempotency_conflict", "idempotency_key_reused"):
                raise requests.RequestException(fout["code"])  # een vorige opdracht kwam misschien wel aan
            raise RuntimeError(f"Zernio weigert de post: {reden}")
        r.raise_for_status()
        return r.json() if r.text.strip() else {}
    up = vraag("/media/uploads", {"filename": naam, "contentType": "video/mp4", "size": len(data)})
    requests.put(up["uploadUrl"], data=data, headers={"Content-Type": "video/mp4"}, timeout=300).raise_for_status()
    url = vraag(f"/media/uploads/{up['id']}/complete", {}).get("url") or up["url"]
    body = {"content": tekst, "mediaItems": [{"type": "video", "url": url}], "platforms": [{"platform": soort, "accountId": account}]}
    if soort == "youtube":
        body["platforms"][0]["platformOptions"] = {"title": _titel(titel, tekst), "visibility": "public", "categoryId": YT_CATEGORIE, "madeForKids": False, "containsSyntheticMedia": ai}
    if soort == "facebook":
        body["platforms"][0]["platformOptions"] = {"contentType": "reel"}
    if soort == "tiktok" and ai:
        body["platforms"][0]["platformOptions"] = {"videoMadeWithAi": True}
    body.update({"scheduledFor": dt.datetime.fromtimestamp(due, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")} if due else {"publishNow": True})
    for poging in range(2 if vast else 1):  # met een vast nummer mag dezelfde vraag veilig nog eens
        try:
            nr = (vraag("/posts", body, vast).get("id") or "").removeprefix("job_post_")  # bij "nu posten" komt er een taaknummer terug: job_post_<post>
            break
        except (requests.RequestException, ValueError) as e:
            fout = type(e).__name__
            time.sleep(5 if vast and not poging else 0)
    else:
        raise Onzeker(fout)
    if not nr:
        raise Onzeker("geen nummer")
    return nr


def _yt_kop(k):
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={"client_id": os.environ.get("YOUTUBE_CLIENT_ID", "").strip(),
                      "client_secret": os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip(), "refresh_token": k["youtube"], "grant_type": "refresh_token"})
    if r.status_code in (400, 401):
        raise RuntimeError("YouTube is niet meer gekoppeld, koppel het kanaal opnieuw")
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _youtube(k, tekst, titel, data, due, ai=False):
    """Eén Short rechtstreeks naar het eigen YouTube-kanaal. Met een uur zet YouTube hem zelf openbaar."""
    kop = _yt_kop(k)
    status = {"privacyStatus": "private", "publishAt": dt.datetime.fromtimestamp(due, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")} if due and due > time.time() + 300 else {"privacyStatus": "public"}
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", timeout=60,
                      headers={**kop, "Content-Type": "application/json", "X-Upload-Content-Type": "video/mp4"},
                      data=json.dumps({"snippet": {"title": _titel(titel, tekst), "description": tekst.replace("<", "").replace(">", "")[:4900], "categoryId": YT_CATEGORIE},
                                       "status": {**status, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": ai}}))
    if 400 <= r.status_code < 500:
        if any(x in r.text for x in ("uploadLimitExceeded", "quotaExceeded", "rateLimitExceeded")):
            raise Vol("YouTube")
        raise RuntimeError(f"YouTube weigert de video (code {r.status_code})")
    r.raise_for_status()
    try:
        up = requests.put(r.headers["Location"], data=data, headers={"Content-Type": "video/mp4"}, timeout=600)
        up.raise_for_status()
        return up.json()["id"]
    except (requests.RequestException, ValueError, KeyError) as e:
        if "uploadLimitExceeded" in getattr(getattr(e, "response", None), "text", ""):
            raise Vol("YouTube") from None
        raise Onzeker(type(e).__name__) from None


def _yt_videos(k, ids, delen):
    kop, uit = _yt_kop(k), []
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": delen, "id": ",".join(ids[i:i + 50])}, headers=kop, timeout=30)
        r.raise_for_status()
        uit += r.json()["items"]
    return uit


def _stand(via, nrs, k):
    """Staan deze posts online? {nummer: (True, "") of (False, reden)}. Wat nog bezig is, ontbreekt. Eén vraag voor alles samen."""
    if via == "zernio":
        return {nr: s for nr in nrs for s in [_online(nr, k)] if s[0] is not None}
    if via == "youtube":
        uit = {}
        for v in _yt_videos(k, nrs, "status"):
            s = v["status"]
            if s.get("uploadStatus") in ("failed", "rejected", "deleted"):
                uit[v["id"]] = (False, s.get("failureReason") or s.get("rejectionReason") or "")
            elif s["privacyStatus"] == "public":
                uit[v["id"]] = (True, "")
        return uit
    key = k.get("buffer")
    d = _gql("query($i: PostsInput!) { posts(first: 100, input: $i) { edges { node { id status error { message } } } } }",
             {"i": {"organizationId": _org(key), "filter": {"status": ["sent", "error"]}, "sort": [{"field": "dueAt", "direction": "desc"}]}}, key)
    return {n["id"]: (n["status"] == "sent", (n.get("error") or {}).get("message", "")) for n in (e["node"] for e in d["posts"]["edges"] or []) if n["id"] in nrs}


def _online(nr, k):
    """Kijk of een post bij Zernio echt online staat: (True, ""), (False, reden) of (None, "") als het nog bezig is."""
    r = requests.get(f"{ZERNIO}/posts/{nr}", headers={"Authorization": f"Bearer {k['zernio']}"}, timeout=45)
    r.raise_for_status()
    d = r.json()
    reden = next((p["error"].get("message", "") for p in d.get("platforms", []) if p.get("error")), "")
    return {"published": True, "failed": False, "partial": False}.get(d.get("status")), reden


def cijfers(k):
    """De cijfers van de laatste 50 posts per dienst, nieuwste eerst. Alleen lezen. Een waarde is None als het platform ze niet geeft.
    Buffer ververst één keer per dag, Zernio ongeveer elke 90 minuten."""
    uit, extra = [], k.get("extra") or {}
    kan = [k[d] for d in ("instagram", "tiktok") if k.get(d)] + [x["id"] for x in extra.values() if not x.get("via")]
    if kan:
        org = _org(k.get("buffer"))
        d = _gql("query($i: PostsInput!) { posts(first: 50, input: $i) { edges { node { id channelService sentAt text externalLink metricsUpdatedAt metrics { type value } } } } }",
                 {"i": {"organizationId": org, "filter": {"status": ["sent"], "channelIds": kan}, "sort": [{"field": "dueAt", "direction": "desc"}]}}, k.get("buffer"))
        for n in (e["node"] for e in d["posts"]["edges"] or []):
            m = {x["type"]: x["value"] for x in n.get("metrics") or []}
            uit.append({"nr": n["id"], "waar": n["channelService"].lower(), "online": n["sentAt"], "bij": n["metricsUpdatedAt"] if m else None, "tekst": n.get("text") or "", "link": n.get("externalLink"),
                        "views": m.get("views"), "likes": m.get("reactions"), "reacties": m.get("comments"), "gedeeld": m.get("shares"), "bewaard": m.get("saves"), "kijktijd": m.get("averageTimeWatched")})
    if any(x.get("via") == "youtube" for x in extra.values()):
        for v in _yt_videos(k, k.get("yt_ids") or [], "snippet,status,statistics"):
            if v["status"]["privacyStatus"] == "public":
                g = lambda s: int(v["statistics"][s]) if s in v["statistics"] else None
                uit.append({"nr": v["id"], "waar": "youtube", "online": v["snippet"]["publishedAt"], "bij": dt.datetime.now(dt.timezone.utc).isoformat(), "tekst": v["snippet"]["title"],
                            "link": f"https://youtube.com/shorts/{v['id']}", "views": g("viewCount"), "likes": g("likeCount"), "reacties": g("commentCount"), "gedeeld": None, "bewaard": None, "kijktijd": None})
    zern = [x["id"] for x in extra.values() if x.get("via") == "zernio"]
    if zern:
        r = requests.get(f"{ZERNIO}/metrics/posts", params={"accountId": ",".join(zern), "limit": 50, "include": "post"}, headers={"Authorization": f"Bearer {k['zernio']}"}, timeout=45)
        r.raise_for_status()
        for n in r.json()["data"]:
            m = n.get("metrics") or {}
            uit.append({"nr": n.get("postId"), "waar": n["platform"], "online": n["publishedAt"], "bij": n.get("lastSyncedAt"), "tekst": (n.get("post") or {}).get("content") or "", "link": n.get("platformPostUrl"),
                        "views": m.get("views"), "likes": m.get("likes"), "reacties": m.get("comments"), "gedeeld": m.get("shares"), "bewaard": m.get("saves"), "kijktijd": None})
    return sorted((x for x in uit if x["online"]), key=lambda x: x["online"], reverse=True)


def _uur(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)


def verslag(rijen, nu, namen=None):
    """Maak van de cijfers een kort bericht: totaal van 7 dagen per platform, de beste vijf en de laatste vijf."""
    getal = lambda v: "?" if v is None else f"{int(v):,}".replace(",", ".")
    def regel(x):
        naam = (namen or {}).get(x["nr"]) or next((r.strip() for r in x["tekst"].splitlines() if r.strip()), "zonder tekst")[:45]
        if x["bij"] is None:
            return f"{_uur(x['online']):%d/%m} {x['waar']}: {naam}\n   nog geen cijfers"
        rest = [f"{getal(x[s])} {n}" for s, n in (("likes", "likes"), ("reacties", "reacties"), ("gedeeld", "gedeeld"), ("bewaard", "bewaard")) if x[s]]
        return f"{_uur(x['online']):%d/%m} {x['waar']}: {naam}\n   " + ", ".join([f"{getal(x['views'])} views", *rest, *([f"{x['kijktijd']:.1f} s gekeken"] if x["kijktijd"] else [])])
    if not rijen:
        return "Nog geen posts online, dus nog geen cijfers."
    week = [x for x in rijen if _uur(x["online"]) > nu - dt.timedelta(days=7)]
    delen = ["📊 Laatste 7 dagen"]
    for w in sorted({x["waar"] for x in week}):
        van = [x for x in week if x["waar"] == w]
        delen.append(f"{w}: {len(van)} posts, {getal(sum(x['views'] or 0 for x in van))} views, {getal(sum(x['likes'] or 0 for x in van))} likes")
    if not week:
        delen.append("niets gepost")
    met = sorted((x for x in rijen if x["views"]), key=lambda x: x["views"], reverse=True)[:5]
    delen += ["", "🏆 Meeste views", *map(regel, met)] if met else []
    delen += ["", "🕐 Laatst gepost", *map(regel, rijen[:5])]
    bij = [x["bij"] for x in rijen if x["bij"]]
    return "\n".join(delen + ["", f"Laatst ververst: {_uur(max(bij)):%d/%m om %H:%M}." if bij else "Cijfers komen binnen de 24 uur."])


APP_MM = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "app-money-mapped.json"


def nieuwe_kliks(rij, klaar):
    """Kliks uit de app die nog moeten gebeuren: niet eerder gedaan, niet ouder dan een dag en goed ingevuld."""
    return [c for c in rij or [] if isinstance(c, dict) and re.fullmatch(r"[0-9a-f]{12}", str(c.get("nr"))) and c["nr"] not in klaar
            and re.fullmatch(r"[\w-]{1,50}", str(c.get("post"))) and isinstance(c.get("op"), (int, float)) and time.time() - 86400 < c["op"] < time.time() + 600]


class Opslag:
    """Privéopslag in git. Eén slot voor alle bots, want ze delen dezelfde map."""

    def __init__(self, url, sleutel):
        self.map, self.slot = Path(tempfile.mkdtemp()), threading.RLock()
        self.kliks, self.app_na = {}, 0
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

    def app(self, kanaal):
        """Wat Arno in de app koos voor dit kanaal, hooguit 20 seconden oud. Lukt het ophalen niet, dan geldt het vorige."""
        with self.slot:
            if time.time() >= self.app_na:
                self.app_na = time.time() + 20
                try:
                    self._git(self.map / "staat", "fetch", "-q", "--depth", "1", "origin", "app")
                    r = subprocess.run(["git", "show", "FETCH_HEAD:app.json"], cwd=self.map / "staat", capture_output=True, text=True, timeout=60)
                    self.kliks = json.loads(r.stdout)["kanalen"]
                    t = APP_MM.with_suffix(".nieuw")
                    t.write_text(json.dumps(self.kliks.get("money-mapped", {})))
                    t.replace(APP_MM)
                except (RuntimeError, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
                    pass  # de tak bestaat pas na de eerste klik
            return self.kliks.get(kanaal, {})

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


GEDAAN = ("ingepland", "wacht", "bezig", "onzeker", "overgeslagen")  # hier vraagt de bot niet opnieuw naar


class Bot:
    UUR, HULP = 11, ("/vandaag: de posts van vandaag\n/morgen: de posts van morgen\n/week: wat er de komende 7 dagen klaarstaat\n/status: wat is ingepland of overgeslagen\n/cijfers: views, likes en meer\n\n"
                     "Elke dag stuur ik de posts vanzelf. Zonder jouw tik gaat er niets online.")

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
        if self.k.get("extra"):
            rijen = [[("✅ Ja, post maar (overal)", d("alle" + nu))]] + ([[("🎵 Overal, maar TikTok zelf", d("ig" + nu))]] if self.k.get("tiktok") else [])
        elif self.k.get("tiktok"):
            rijen = [[("🎵 Instagram via Buffer, TikTok zelf", d("ig" + nu))], [("✅ Allebei via Buffer", d("alle" + nu))]]
        else:
            rijen = [[("✅ Goedkeuren", d("ig" + nu))]]
        if telaat:
            rijen = [[("Nu posten: " + t, c) for t, c in rij] for rij in rijen]
        return json.dumps({"inline_keyboard": [[{"text": t, "callback_data": c} for t, c in rij] for rij in [*rijen, [("⏭️ Overslaan", d("weg"))]]]})

    def label(self, msg, tekst):
        if not msg:  # een klik uit de app hoort bij geen bericht
            return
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

    def app_kliks(self):
        """Voer uit wat Arno in de app koos. Eerst vastleggen, dan pas doen: zo gebeurt een klik nooit twee keer."""
        goed = []
        klaar = self.opslag.staat(self.sleutel).get("_app", {}).get("klaar", [])
        for c in nieuwe_kliks(self.opslag.app(self.sleutel).get("tik"), klaar):
            klaar = [*klaar, c["nr"]][-300:]
            self.opslag.zet(self.sleutel, "_app", klaar=klaar)
            if c.get("actie") not in ("alle", "allenu", "weg"):
                continue
            al = self.opslag.staat(self.sleutel).get(c["post"], {}).get("status")
            try:
                self.klik({"message": None, "data": f"k:{c['actie']}:{c['post']}"})
            except Exception as e:  # noqa: BLE001  één post mag de andere niet stoppen
                print("fout:", type(e).__name__, flush=True)
                self.zeg(f"⚠️ {c['post']}: dat lukte niet ({e if isinstance(e, RuntimeError) else type(e).__name__}).")
            if al not in ("ingepland", "wacht") and self.opslag.staat(self.sleutel).get(c["post"], {}).get("status") in ("ingepland", "wacht"):
                goed.append(c["post"])
        if goed:
            self.zeg("✅ Goedgekeurd in de app: " + ", ".join(goed))

    def klik(self, cq):
        msg = cq["message"]
        _, actie, pid = cq["data"].split(":", 2)
        if actie == "klaar":
            return
        self.opslag.ververs()
        if actie == "dag":
            self.alles(msg, pid)
            return
        p = next((x for x in self.opslag.posts(self.sleutel) if x["id"] == pid), None)
        st = self.opslag.staat(self.sleutel).get(pid, {})
        gedaan = st.get("gedaan", [])
        if st.get("status") in GEDAAN and st["status"] != "overgeslagen":
            self.label(msg, {"ingepland": "✅ Stond al ingepland", "wacht": "✅ Goedgekeurd, staat in de wachtrij"}.get(st["status"], "⚠️ Kijk eerst in Buffer"))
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
            if msg:
                self.call("editMessageReplyMarkup", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"], "reply_markup": self.toetsen(pid, True)})
            self.zeg("Het geplande uur is voorbij. Kies Nu posten als hij toch nog online mag.")
            return
        self.opslag.zet(self.sleutel, pid, status="bezig")  # eerst vastleggen, dan pas posten: zo komt er nooit een dubbele
        self.label(msg, "⏳ Bezig...")
        status, uitleg, later = self.plaats(p, wat, None if nu else due, gedaan)
        if status == "onzeker":
            self.label(msg, "⚠️ Kijk eerst in Buffer")
            self.zeg(uitleg)
            return
        if status == "mislukt":
            if msg:
                self.call("editMessageReplyMarkup", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"], "reply_markup": self.toetsen(pid, nu)})
            self.zeg(f"{uitleg} Je kunt opnieuw tikken.")
            return
        self.label(msg, "🚀 Doorgestuurd om nu te posten" if nu else f"✅ Ingepland op {dt.datetime.fromtimestamp(due, TZ):%d/%m om %H:%M}")
        if status == "wacht":
            self.label(msg, f"✅ Goedgekeurd voor {dt.datetime.fromtimestamp(due, TZ):%d/%m om %H:%M}" if not nu else "✅ Goedgekeurd, komt zo snel mogelijk")
        if later:
            self.zeg(f"{pid}: niet op {', '.join(later)}, want daar is het aantal voor die dag bereikt.")
        if wat == "ig" and self.k.get("tiktok"):
            self.tiktokpakket(p)

    def doelen(self, p, wat, gedaan):
        """Waar moet deze post nog heen? Geeft (doelen, overgeslagen wegens het maximum per dag)."""
        uit = [d for d in ("instagram", "tiktok") if self.k.get(d) and (d != "tiktok" or wat == "alle")]
        vol, dag = [], p["wanneer"][:10]
        for d, x in (self.k.get("extra") or {}).items():
            if (d == "youtube" or x.get("via")) and not p.get("video"):
                continue  # daar kan alleen een video heen
            al = sum(1 for s in self.opslag.staat(self.sleutel).values() if s.get("dag") == dag and d in s.get("gedaan", []))
            (vol if d not in gedaan and x.get("per_dag") and al >= x["per_dag"] else uit).append(d)
        return [d for d in uit if d not in gedaan], vol

    def plaats(self, p, wat, due, gedaan):
        """Zet één goedgekeurde post op alle gekozen plaatsen. Geeft (status, uitleg, overgeslagen) terug.
        Is de wachtrij van Buffer vol of hapert er iets, dan wordt de status "wacht" en probeert werk() het later opnieuw."""
        pid, dag, gedaan = p["id"], p["wanneer"][:10], list(gedaan)
        nummers, via = dict(self.opslag.staat(self.sleutel).get(pid, {}).get("nummers", {})), "Buffer"
        oud = self.opslag.staat(self.sleutel).get(pid, {})
        overslaan, keer = list(oud.get("niet", [])), oud.get("keer", 0)
        doelen, vol = self.doelen(p, wat, gedaan + overslaan)
        bewaar = lambda status, **m: self.opslag.zet(self.sleutel, pid, status=status, gedaan=gedaan, dag=dag, nummers=nummers, vanaf=due or time.time(), wat=wat, due=due, niet=overslaan, **m)
        wacht = False
        try:
            for d in doelen:
                x = (self.k.get("extra") or {}).get(d) or {"id": self.k.get(d)}
                if due and not x.get("via") and self.in_rij(d) >= WACHTRIJ:
                    wacht = True
                    continue
                t = (p.get("tiktok") or {}) if d == "tiktok" else {}
                namen = [p["video"]] if p.get("video") else (t.get("slides") or p["slides"])
                files = [(Path(n).name, (p["map"] / n).read_bytes()) for n in namen]
                tekst, via = t.get("bijschrift") or p["bijschrift"], {"zernio": "Zernio", "youtube": "YouTube"}.get(x.get("via"), "Buffer")
                if via == "Zernio":
                    nr = _zernio(self.k["zernio"], d, x["id"], tekst, p.get("titel"), *files[0], due, bool(p.get("ai")))
                elif via == "YouTube":
                    try:
                        nr = _youtube(self.k, tekst, p.get("titel"), files[0][1], due, bool(p.get("ai")))
                    except Vol:
                        overslaan.append(d)
                        vol.append(d)
                        continue
                else:
                    nr = _plan(x["id"], _org(self.k.get("buffer")), tekst, files, due, bool(p.get("ai")), self.k.get("buffer"), p.get("titel"))
                gedaan.append(d)
                nummers[d] = [via.lower(), nr]
        except Onzeker:
            bewaar("onzeker")
            rest = [x for x in doelen if x not in gedaan and x != d and x not in vol]
            return "onzeker", f"{via} antwoordde niet voor {d}. Kijk in {via} of {pid} er staat. Ik probeer niet opnieuw, om een dubbele post te vermijden." + (f" Zeker niet geplaatst: {', '.join(rest)}." if rest else ""), vol
        except requests.RequestException as e:  # zeker nog niet geplaatst: straks opnieuw
            if keer < 3:
                bewaar("wacht", keer=keer + 1, na=time.time() + 600 * (keer + 1))
                return "wacht", "", vol
            bewaar("mislukt", keer=0)
            return "mislukt", (f"Wel gelukt: {', '.join(gedaan)}. " if gedaan else "") + f"{via} is niet bereikbaar ({type(e).__name__}).", vol
        except Exception as e:  # noqa: BLE001
            bewaar("mislukt", keer=0)
            return "mislukt", (f"Wel gelukt: {', '.join(gedaan)}. " if gedaan else "") + f"Niet gelukt: {e if isinstance(e, RuntimeError) else type(e).__name__}.", vol
        if wacht:
            bewaar("wacht", keer=0, na=time.time() + 600)
            return "wacht", "", vol
        bewaar("ingepland", keer=0)
        return "ingepland", "", vol

    def in_rij(self, d):
        """Hoeveel posts van ons staan er nog in de wachtrij van Buffer voor deze plaats?"""
        return sum(1 for s in self.opslag.staat(self.sleutel).values() if d in s.get("nummers", {}) and s["nummers"][d][0] == "buffer" and s.get("vanaf", 0) > time.time())

    def werk(self):
        """Goedgekeurde posts die nog moesten wachten. Eerst wat het eerst online moet."""
        for pid, s in sorted(self.opslag.staat(self.sleutel).items(), key=lambda x: x[1].get("vanaf", 0)):
            if s.get("status") != "wacht" or s.get("na", 0) > time.time():
                continue
            self.opslag.ververs()
            p = next((x for x in self.opslag.posts(self.sleutel) if x["id"] == pid), None)
            due = s.get("due")
            if not p or (due and due < time.time() - 3 * 3600):
                self.opslag.zet(self.sleutel, pid, status="mislukt")
                self.zeg(f"⚠️ {pid} is niet overal geplaatst: {'het uur is te lang voorbij' if p else 'de bestanden staan niet meer in de opslag'}. Wel gelukt: {', '.join(s.get('gedaan', [])) or 'niets'}.")
                continue
            self.opslag.zet(self.sleutel, pid, status="bezig")
            status, uitleg, _ = self.plaats(p, s["wat"], due if due and due > time.time() + 120 else None, s.get("gedaan", []))
            if status == "wacht" and due:
                self.opslag.zet(self.sleutel, pid, due=due)
            if uitleg:
                self.zeg(f"⚠️ {pid}: {uitleg}")

    def hersteld(self):
        """Viel de bot stil tijdens het posten, dan weten we niet zeker of het lukte. Nooit zomaar opnieuw doen."""
        for pid, s in self.opslag.staat(self.sleutel).items():
            if s.get("status") == "bezig":
                self.opslag.zet(self.sleutel, pid, status="onzeker")
                self.zeg(f"⚠️ {pid}: ik viel stil tijdens het posten. Kijk op je kanalen en in Buffer of hij er staat. Ik probeer niet opnieuw, om een dubbele post te vermijden.")

    def alles(self, msg, dag):
        """Eén tik voor alle posts van een dag, maar alleen voor posts die Arno ook echt te zien kreeg."""
        getoond = self.opslag.staat(self.sleutel).get("_dag", {}).get("getoond", [])
        self.label(msg, "⏳ Bezig...")
        goed, fout = [], []
        for p in self.open_posts(dag):
            if p["id"] not in getoond:
                continue
            due = dt.datetime.fromisoformat(p["wanneer"]).timestamp()
            if due < time.time() + 120:
                fout.append(f"{p['id']}: het uur is voorbij, tik op de post zelf.")
                continue
            self.opslag.zet(self.sleutel, p["id"], status="bezig")
            status, uitleg, _ = self.plaats(p, "alle", due, self.opslag.staat(self.sleutel)[p["id"]].get("gedaan", []))
            goed.append(p["id"]) if status in ("ingepland", "wacht") else fout.append(f"{p['id']}: {uitleg}")
        if not goed and not fout:
            self.label(msg, "Er staat niets meer open voor deze dag")
            return
        self.label(msg, f"✅ {len(goed)} goedgekeurd" + (f", {len(fout)} niet" if fout else ""))
        if fout:
            self.zeg("Niet ingepland:\n" + "\n".join(fout))

    def controle(self):
        """Een kwartier na het uur kijken of de post echt online staat. Alleen als er iets misging, komt er een bericht."""
        if time.time() < getattr(self, "volgende", 0):
            return
        self.volgende = time.time() + 1200
        nog = {pid: s for pid, s in self.opslag.staat(self.sleutel).items() if s.get("nummers") and time.time() - 2 * 86400 < s.get("vanaf", 0) < time.time() - 900
               and set(s["nummers"]) - set(s.get("nagekeken", []))}
        stand = {}
        for via in {v for s in nog.values() for v, _ in s["nummers"].values()}:
            try:
                stand[via] = _stand(via, [nr for s in nog.values() for d, (v, nr) in s["nummers"].items() if v == via and d not in s.get("nagekeken", [])], self.k)
            except (requests.RequestException, RuntimeError, ValueError, KeyError, TypeError):
                pass  # later opnieuw kijken
        for pid, s in nog.items():
            klaar, mis = list(s.get("nagekeken", [])), list(s.get("mis", []))
            for d, (via, nr) in s["nummers"].items():
                if d in klaar or via not in stand:
                    continue
                ok, reden = stand[via].get(nr, (None, ""))
                if ok is None and s["vanaf"] > time.time() - 6 * 3600:
                    continue
                klaar.append(d)
                if not ok:
                    mis.append(d)
                    self.zeg(f"⚠️ {pid} is niet online gekomen op {d}: {reden or 'geen reden gegeven'}" if ok is False else f"⚠️ {pid}: ik kan niet bevestigen dat hij op {d} staat. Kijk even zelf.")
            if klaar != s.get("nagekeken", []):
                self.opslag.zet(self.sleutel, pid, nagekeken=klaar, mis=mis)

    def avondverslag(self, nu):
        """Om 22:00 één kort bericht: wat staat er vandaag online en wat niet."""
        dag = nu.date().isoformat()
        st = self.opslag.staat(self.sleutel)
        if nu.hour < 22 or st.get("_dag", {}).get("verslag") == dag:
            return
        self.opslag.zet(self.sleutel, "_dag", verslag=dag)
        van = {pid: s for pid, s in st.items() if s.get("dag") == dag and s.get("status")}
        if not van:
            return
        goed = {}
        for s in van.values():
            for d in set(s.get("nagekeken", [])) - set(s.get("mis", [])):
                goed[d] = goed.get(d, 0) + 1
        mis = [f"{pid}: {', '.join(s.get('mis', [])) or s['status']}" for pid, s in van.items() if s.get("mis") or s["status"] in ("wacht", "mislukt", "onzeker")]
        self.zeg("🌙 Vandaag online: " + (", ".join(f"{d} {n}" for d, n in sorted(goed.items())) or "nog niets bevestigd") + ("\nNiet in orde:\n" + "\n".join(mis) if mis else ""))

    def open_posts(self, dag=None):
        st = self.opslag.staat(self.sleutel)
        return [p for p in self.opslag.posts(self.sleutel) if (dag is None or p["wanneer"][:10] == dag)
                and st.get(p["id"], {}).get("status") not in GEDAAN]

    def opdracht(self, tekst):
        self.opslag.ververs()
        vandaag = dt.datetime.now(TZ).date()
        if tekst in ("/vandaag", "/morgen"):
            for p in self.open_posts((vandaag + dt.timedelta(days=tekst == "/morgen")).isoformat()) or [None]:
                self.toon(p) if p else self.zeg(f"Voor {tekst[1:]} staat er niets meer open.")
        elif tekst == "/week":
            st, tot = self.opslag.staat(self.sleutel), (vandaag + dt.timedelta(days=7)).isoformat()
            rijen = [f"{dt.datetime.fromisoformat(p['wanneer']):%d/%m %H:%M}  {p['id']}  {st.get(p['id'], {}).get('status', 'open')}"
                     for p in self.opslag.posts(self.sleutel) if vandaag.isoformat() <= p["wanneer"][:10] <= tot]
            self.zeg("\n".join(rijen) or "Er staat niets klaar voor de komende 7 dagen. Zet je Mac even aan om nieuwe posts klaar te zetten.")
        elif tekst == "/status":
            rijen = [f"{i}: {s['status']}" for i, s in sorted(self.opslag.staat(self.sleutel).items()) if s.get("status")][-10:]
            self.zeg("\n".join(rijen) or "Nog niets ingepland of overgeslagen.")
        elif tekst == "/cijfers":
            namen = {nr: pid for pid, s in self.opslag.staat(self.sleutel).items() for _, nr in s.get("nummers", {}).values()}
            try:
                self.zeg(verslag(cijfers({**self.k, "yt_ids": [n for n, _ in sorted(((s["nummers"]["youtube"][1], s.get("vanaf", 0)) for s in self.opslag.staat(self.sleutel).values() if s.get("nummers", {}).get("youtube", [""])[0] == "youtube"), key=lambda x: -x[1])][:50]}), dt.datetime.now(TZ), namen))
            except (requests.RequestException, KeyError, TypeError, ValueError) as e:
                raise RuntimeError(f"de cijfers zijn even niet bereikbaar ({type(e).__name__})") from None
        elif tekst in ("/start", "/help"):
            self.zeg(self.HULP)

    def dagelijks(self, nu):
        """Om 11:00 de posts van vandaag, één keer (of met "avond" die van morgen). Op zondag ook het overzicht van de week."""
        if nu.hour < (self.k.get("avond") or self.UUR):
            return
        dag = (nu.date() + dt.timedelta(days=1 if self.k.get("avond") else 0)).isoformat()
        if self.opslag.staat(self.sleutel).get("_dag", {}).get("laatst") == dag:
            return
        self.opslag.ververs()
        if self.opslag.staat(self.sleutel).get("_dag", {}).get("laatst") == dag:
            return
        self.opslag.zet(self.sleutel, "_dag", laatst=dag, getoond=[])
        getoond = []
        for p in self.open_posts(dag):
            try:
                self.toon(p)
                getoond.append(p["id"])
            except RuntimeError as e:
                self.zeg(f"De post van {dag[8:]}/{dag[5:7]} tonen lukte niet: {e}. Probeer {'/morgen' if self.k.get('avond') else '/vandaag'}.")
        if len(getoond) > 1:
            self.opslag.zet(self.sleutel, "_dag", getoond=getoond)
            self.zeg(f"Dit zijn alle {len(getoond)} posts van {dag[8:]}/{dag[5:7]}. Wil je er een niet? Tik daar eerst op Overslaan.",
                     reply_markup=json.dumps({"inline_keyboard": [[{"text": f"✅ Ja, post ze alle {len(getoond)}", "callback_data": f"k:dag:{dag}"}]]}))
        if nu.weekday() == 6:
            self.opdracht("/week")
            try:
                self.opdracht("/cijfers")
            except RuntimeError as e:
                self.zeg(f"{e}. Probeer later /cijfers.")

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
                      (("vandaag", "De posts van vandaag"), ("morgen", "De posts van morgen"), ("week", "Wat klaarstaat voor 7 dagen"), ("status", "Ingepland of overgeslagen"), ("cijfers", "Views, likes en meer"))])})
        except RuntimeError:
            pass
        try:
            self.hersteld()
        except Exception as e:  # noqa: BLE001
            print("fout:", type(e).__name__, flush=True)
        while time.time() < tot:
            try:
                self.dagelijks(dt.datetime.now(TZ))
                self.app_kliks()
                self.werk()
                self.controle()
                self.avondverslag(dt.datetime.now(TZ))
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
        for geheim in filter(None, (k["token"], k.get("buffer"), k.get("zernio"), k.get("youtube"))):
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
