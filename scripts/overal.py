"""Na de tik in Telegram: de video ook op Instagram, TikTok en Facebook zetten, en nakijken of alles online staat.

  INSTAGRAM_ACCESS_TOKEN  -> Instagram, rechtstreeks via Meta (gratis, sleutel is 60 dagen geldig)
  ZERNIO_API_KEY          -> TikTok en Facebook, via Zernio (gratis tot 2 accounts); de bot zoekt de accounts zelf op

Ontbreekt een sleutel, dan slaat hij dat platform over. De tik onthoudt welke platformen toen gekoppeld waren
("waar" in state/queue.json). Een oude tik, van voor een koppeling, zet dus nooit iets op een nieuw platform.
state/queue.json en de logs zijn openbaar: bewaar of print hier nooit een sleutel of accountnaam.
"""
import datetime as dt, hashlib, html, os, time, uuid
import requests

import kanalen
from kanalen import Onzeker

IG_API = "https://graph.instagram.com"
IG_VERSIE = f"{IG_API}/v27.0"
NAMEN = {"youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok", "facebook": "Facebook", "zernio": "Zernio"}
SOCIAAL = ("instagram", "tiktok", "facebook")
POGINGEN, TE_LAAT, OPGEVEN = 3, 24 * 3600, 6 * 3600
env = lambda n: os.environ.get(n, "").strip()


def schoon(fout):
    """Fouttekst zonder sleutels: hij komt in Telegram en in een openbaar bestand."""
    if not isinstance(fout, RuntimeError):
        return type(fout).__name__
    t = str(fout)
    for n in ("INSTAGRAM_ACCESS_TOKEN", "ZERNIO_API_KEY"):
        if env(n):
            t = t.replace(env(n), "***")
    return t[:300]


def zeg(tekst):
    """Een bericht dat niet aankomt, mag het posten en het bewaren nooit stoppen."""
    import telegram
    try:
        telegram.send(html.escape(tekst, quote=False))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("bericht mislukt:", type(e).__name__)


def gekoppeld(ep):
    """Waar gaat deze video heen als Arno nu tikt? "zernio" wordt bij het posten vervangen door de echte platformen."""
    uit = ["youtube"] if all(env(n) for n in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")) else []
    if ep.get("long"):  # lange liggende video's horen alleen op YouTube
        return uit
    return uit + (["instagram"] if env("INSTAGRAM_ACCESS_TOKEN") else []) + (["zernio"] if env("ZERNIO_API_KEY") else [])


def tik(item, ep, uur):
    """Leg de tik vast: waar en vanaf wanneer. Opnieuw tikken vult aan wat ontbreekt en probeert mislukte platformen opnieuw."""
    nu = time.time()
    item.update(waar=gekoppeld(ep), uur=int(max(nu, uur.timestamp() if uur else 0)))
    for d in [d for d, p in item.get("posts", {}).items() if p.get("mis") == "mislukt"]:
        del item["posts"][d]
    for s in ("pogingen", "na", "klaar", "kijk", "af"):
        item.pop(s, None)


def bijschrift(name, ep):
    from publish import credits, hashtags
    tags = " ".join(h for h in hashtags(ep) if h != "#shorts")
    slot = f"\n\nSource: {ep['source']}\nFollow for a new country battle every day.\n{credits(name, ep)}\n\n{tags}"
    return (ep.get("description") or ep["title"])[:2150 - len(slot)] + slot


# ---------- Instagram, rechtstreeks via Meta ----------
def _ig(methode, pad, **velden):
    r = requests.request(methode, pad if pad.startswith("http") else f"{IG_VERSIE}/{pad}", timeout=60,
                         **{"params" if methode == "GET" else "data": {**velden, "access_token": env("INSTAGRAM_ACCESS_TOKEN")}})
    try:
        d = r.json()
    except ValueError:
        r.raise_for_status()
        raise requests.RequestException("geen JSON") from None
    if "error" in d:
        f = d["error"]
        if f.get("code") == 190:
            raise RuntimeError("de Instagram-sleutel is vervallen: maak een nieuwe en vervang INSTAGRAM_ACCESS_TOKEN op GitHub")
        if r.status_code >= 500:
            raise requests.RequestException("storing")
        raise RuntimeError(f"Instagram weigert: {f.get('error_user_msg') or f.get('message')}")
    return d


def instagram(name, ep, wacht=10):
    from publish import video_url
    tekst = bijschrift(name, ep)
    for m in _ig("GET", "me/media", fields="id,caption,permalink,timestamp", limit=25).get("data", []):
        if (m.get("caption") or "").strip() == tekst.strip() and kanalen._uur(m["timestamp"].replace("+0000", "+00:00")).timestamp() > time.time() - 86400:  # staat er al, bv. na een afgebroken beurt
            return {"id": m["id"], "url": m.get("permalink", "")}
    cid = _ig("POST", "me/media", media_type="REELS", video_url=video_url(name), caption=tekst, share_to_feed="true")["id"]
    for _ in range(36):  # Instagram haalt de video zelf op en verwerkt hem, meestal binnen een minuut
        st = _ig("GET", cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram kan de video niet verwerken: {st.get('status')}")
        time.sleep(wacht)
    else:
        raise RuntimeError("Instagram is te lang bezig met de video")
    try:
        nr = _ig("POST", "me/media_publish", creation_id=cid)["id"]
    except (requests.RequestException, KeyError) as e:
        raise Onzeker(type(e).__name__) from None
    try:
        link = _ig("GET", nr, fields="permalink").get("permalink", "")
    except (requests.RequestException, RuntimeError):
        link = ""
    return {"id": nr, "url": link}


def ig_sleutel(queue):
    """De sleutel van Meta werkt 60 dagen. Na 45 dagen vragen we verlenging; komt er een andere sleutel terug, dan moet Arno hem vervangen."""
    t = env("INSTAGRAM_ACCESS_TOKEN")
    if not t:
        return
    merk, s, nu = hashlib.sha256(t.encode()).hexdigest()[:12], queue.setdefault("_ig", {}), int(time.time())
    if s.get("merk") != merk:
        s.clear()
        s.update(merk=merk, sinds=nu)
    if nu - s["sinds"] < 45 * 86400 or nu - s.get("gemeld", 0) < 3 * 86400:
        return
    s["gemeld"] = nu
    try:
        if _ig("GET", f"{IG_API}/refresh_access_token", grant_type="ig_refresh_token").get("access_token") == t:
            s.update(sinds=nu)
            return
    except (requests.RequestException, RuntimeError):
        pass
    zeg(f"🔑 De Instagram-sleutel vervalt over ongeveer {max(0, 60 - (nu - s['sinds']) // 86400)} dagen. Maak een nieuwe in je Meta-app "
        "(Instagram, API setup with Instagram login, Generate token) en vervang INSTAGRAM_ACCESS_TOKEN bij de Secrets van videobot op GitHub.")


# ---------- TikTok en Facebook, via Zernio ----------
def _zernio_get(pad, **p):
    r = requests.get(kanalen.ZERNIO + pad, params=p, headers={"Authorization": f"Bearer {env('ZERNIO_API_KEY')}"}, timeout=45)
    if r.status_code == 401:
        raise RuntimeError("Zernio kent de sleutel niet: kijk ZERNIO_API_KEY na op GitHub")
    r.raise_for_status()
    return r.json()


def zernio_accounts():
    """{platform: account} van wat er in Zernio gekoppeld is."""
    uit = {}
    for a in _zernio_get("/accounts", limit=100)["data"]:
        if a["platform"] in SOCIAAL:
            uit.setdefault(a["platform"], []).append(a)
    return uit


def zernio(name, ep, soort):
    from publish import bestand
    rij = zernio_accounts().get(soort, [])
    if len(rij) != 1:
        raise RuntimeError(f"in Zernio {'staan meerdere accounts' if rij else 'staat geen account'} voor {NAMEN[soort]}")
    if rij[0].get("status") != "connected" or rij[0].get("needsReconnection"):
        raise RuntimeError(f"{NAMEN[soort]} is losgekoppeld: koppel het opnieuw in Zernio")
    vast = str(uuid.uuid5(uuid.NAMESPACE_URL, f"videobot/{name}/{soort}"))  # zelfde video, zelfde nummer: Zernio maakt hem geen twee keer
    return {"id": kanalen._zernio(env("ZERNIO_API_KEY"), soort, rij[0]["id"], bijschrift(name, ep), ep["title"], f"{name}.mp4", bestand(name).read_bytes(), None, bool(ep.get("ai")), vast)}


def post(name, ep, d):
    return instagram(name, ep) if d == "instagram" and env("INSTAGRAM_ACCESS_TOKEN") else zernio(name, ep, d)


# ---------- wat moet er nu gebeuren? ----------
def _open(item, nu):
    """Platformen waar deze video nu heen moet."""
    if item.get("status") != "approved" or nu < item.get("uur", 0) or "waar" not in item:
        return []
    return [d for d in item["waar"] if d != "youtube" and d not in item.get("posts", {}) and item.get("na", {}).get(d, 0) <= nu]


def _kijken(item, nu):
    """Is het tijd om na te kijken of hij overal online staat?"""
    return item.get("status") == "approved" and bool(item.get("waar")) and not item.get("af") and nu >= max(item.get("uur", 0) + 600, item.get("kijk", 0))


def te_doen(queue, nu=None):
    nu = nu or time.time()
    return any(_open(i, nu) or _kijken(i, nu) for n, i in queue.items() if not n.startswith("_"))


def _mislukt(item, name, titel, d, e, nu):
    n = item.setdefault("pogingen", {})[d] = item.get("pogingen", {}).get(d, 0) + 1
    item.setdefault("na", {})[d] = int(nu + 600 * n)
    if n < POGINGEN:
        return
    item.setdefault("posts", {})[d] = {"mis": "mislukt"}
    zeg(f"⚠️ {titel}: niet gelukt op {NAMEN[d]} na {n} keer. Reden: {schoon(e)}. Opnieuw proberen? Tik nog eens op Posten bij de video.")


def plaats(name, item, ep, bewaar, nu=None):
    nu, posts = nu or time.time(), item.setdefault("posts", {})
    if item.get("bezig"):  # vorige beurt viel stil midden in een post: nooit zomaar opnieuw
        d = item.pop("bezig")
        posts.setdefault(d, {"mis": "onzeker"})
        zeg(f"⚠️ {ep['title']}: ik viel stil tijdens het posten op {NAMEN[d]}. Kijk even of hij er staat. Ik probeer niet opnieuw, zo komt er niets dubbel.")
        bewaar()
    if "zernio" in _open(item, nu):
        try:
            acc = zernio_accounts()
            extra = [d for d in SOCIAAL if d in acc and d not in item["waar"]]
            if not acc:
                zeg(f"⚠️ {ep['title']}: in Zernio is nog geen account gekoppeld, dus hij gaat niet naar TikTok of Facebook.")
            item["waar"] = [d for d in item["waar"] if d != "zernio"] + extra
        except (requests.RequestException, RuntimeError, KeyError, ValueError) as e:
            _mislukt(item, name, ep["title"], "zernio", e, nu)
        bewaar()
    for d in _open(item, nu):
        if d == "zernio":
            continue
        if nu > item["uur"] + TE_LAAT:
            posts[d] = {"mis": "mislukt"}
            zeg(f"⚠️ {ep['title']}: niet op {NAMEN[d]} gezet, want het uur is meer dan een dag voorbij. Toch nog? Tik opnieuw op Posten.")
            bewaar()
            continue
        item["bezig"] = d
        bewaar()
        try:
            posts[d] = {**post(name, ep, d), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        except Onzeker:
            posts[d] = {"mis": "onzeker"}
            zeg(f"⚠️ {ep['title']}: {NAMEN[d]} antwoordde niet. Kijk even of hij er staat. Ik probeer niet opnieuw, zo komt er niets dubbel.")
        except Exception as e:  # noqa: BLE001  één platform mag de andere niet blokkeren
            _mislukt(item, name, ep["title"], d, e, nu)
        item.pop("bezig", None)
        bewaar()


def _stand(d, p):
    """(True, "", url) online, (False, reden, "") mislukt, (None, "", "") nog bezig."""
    if d == "youtube":
        from publish import youtube_token
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "status", "id": p["id"]}, headers={"Authorization": f"Bearer {youtube_token()}"}, timeout=30)
        r.raise_for_status()
        v = r.json().get("items", [])
        if not v:
            return False, "YouTube vindt de video niet meer", ""
        s = v[0]["status"]
        if s.get("uploadStatus") in ("failed", "rejected", "deleted"):
            return False, s.get("failureReason") or s.get("rejectionReason") or "geweigerd", ""
        return (True if s["privacyStatus"] == "public" else None), "", p.get("url", "")
    if d == "instagram" and p.get("url") is not None:
        return True, "", p["url"]
    v = _zernio_get(f"/posts/{p['id']}")
    leg = next((x for x in v.get("platforms", []) if x.get("platform") in (d, None)), {})
    ok = {"published": True, "failed": False, "partial": False, "cancelled": False}.get(leg.get("status") or v.get("status"))
    return ok, (leg.get("error") or {}).get("message", ""), leg.get("platformPostUrl") or ""


def kijk(item, ep, nu=None):
    """Nakijken en één bericht sturen zodra elk platform beslist is."""
    nu, posts, klaar = nu or time.time(), item.setdefault("posts", {}), item.setdefault("klaar", [])
    item["kijk"] = int(nu + 600)
    laat = nu > item["uur"] + OPGEVEN
    for d in item["waar"]:
        p = posts.get(d)
        if d in klaar or not p or p.get("mis"):
            continue
        if d == "youtube" and p.get("privacy") == "private" and not p.get("publish_at"):
            klaar.append(d)  # bewust privé (lange video, of een tik van vroeger): daar kiest Arno zelf
            continue
        try:
            ok, reden, url = _stand(d, p)
        except (requests.RequestException, RuntimeError, KeyError, ValueError):
            ok, reden, url = None, "", ""
        if ok:
            klaar.append(d)
            if url:
                p["url"] = url
        elif ok is False or laat:
            p["mis"] = "mislukt" if ok is False else "onbevestigd"
            zeg(f"⚠️ {ep['title']}: niet online op {NAMEN[d]}. Reden: {schoon(RuntimeError(reden or 'niet gegeven'))}." if ok is False
                else f"⚠️ {ep['title']}: ik kan niet bevestigen dat hij op {NAMEN[d]} staat. Kijk even zelf.")
    vast = lambda d: d in klaar or posts.get(d, {}).get("mis") or (d == "youtube" and d not in posts and (item.get("errors") or laat))
    if not all(vast(d) for d in item["waar"]):
        return
    item["af"] = True
    goed = [d for d in item["waar"] if d in klaar and not (d == "youtube" and posts[d].get("privacy") == "private" and not posts[d].get("publish_at"))]
    fout = [NAMEN[d] for d in item["waar"] if d not in klaar]
    if goed:
        zeg("\n".join([f"✅ Online: {ep['title']}", *(f"{NAMEN[d]}: {posts[d].get('url') or 'staat erop'}" for d in goed)] + ([f"Niet gelukt: {', '.join(fout)}"] if fout else [])))


def cijfers():
    """Views, likes en meer van Instagram (live) en van TikTok en Facebook (Zernio ververst ongeveer elk uur)."""
    rijen, uit, nu = [], "", dt.datetime.now(kanalen.TZ)
    if env("INSTAGRAM_ACCESS_TOKEN"):
        basis = "id,caption,permalink,timestamp,like_count,comments_count"
        try:
            media = _ig("GET", "me/media", fields=basis + ",insights.metric(views,saved,shares)", limit=25)["data"]
        except RuntimeError:  # een post zonder cijfers kan de hele vraag doen weigeren
            media = _ig("GET", "me/media", fields=basis, limit=25)["data"]
        for m in media:
            w = {i["name"]: (i.get("values") or [{}])[0].get("value") for i in (m.get("insights") or {}).get("data", [])}
            rijen.append({"nr": m["id"], "waar": "instagram", "online": m["timestamp"].replace("+0000", "+00:00"), "bij": nu.isoformat(), "tekst": m.get("caption") or "", "link": m.get("permalink"),
                          "views": w.get("views"), "likes": m.get("like_count"), "reacties": m.get("comments_count"), "gedeeld": w.get("shares"), "bewaard": w.get("saved"), "kijktijd": None})
    if env("ZERNIO_API_KEY"):
        acc = {d: {"id": a[0]["id"], "via": "zernio"} for d, a in zernio_accounts().items()}
        if acc:
            rijen += kanalen.cijfers({"zernio": env("ZERNIO_API_KEY"), "extra": acc})
    if rijen:
        uit = kanalen.verslag(sorted(rijen, key=lambda x: kanalen._uur(x["online"]), reverse=True), nu)
    return uit


def verwerk(queue, lees, bewaar):
    """Eén ronde over de wachtrij. lees(naam) geeft de aflevering, bewaar() schrijft de wachtrij weg."""
    ig_sleutel(queue)
    for name, item in queue.items():
        if name.startswith("_"):
            continue
        nu = time.time()
        if _open(item, nu) or item.get("bezig"):
            plaats(name, item, lees(name), bewaar, nu)
        if _kijken(item, time.time()):
            kijk(item, lees(name))
            bewaar()
    bewaar()
