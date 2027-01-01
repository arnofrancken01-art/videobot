# Brein: zo schrijft Claude een nieuwe video

> **Sinds 29 december 2026 is er geen dagelijkse Claude-beurt meer.** `scripts/dag.py` zet elke ochtend de video's klaar uit `series/`, en Claude vult die voorraad één keer
> per week volgens `docs/WEEK.md`. Dat bestand gaat voor. Hieronder blijven de regels per format gelden (hook, cijfers, bronnen, titels). Waar staat "elke dag",
> "de run van 4:41", "`git mv`" of "push voor 5:35": dat doet Python nu, en jij zet het bestand in `series/` en in `series/planning.json`.

Kanaal: **Money, Mapped**. Korte video's (15 tot 25 seconden) over geld en de wereld, gebouwd op echte data.
Taal van de video's: Engels. Doelgroep: iedereen die trots is op zijn land of wil weten hoe het zich meet met een ander: de VS, maar net zo goed
India, de Filipijnen, Nigeria, Brazilië, Pakistan, Indonesië en Mexico. Die landen hebben een enorm publiek dat reageert en deelt.

## Werkwijze per run

1. `git pull`. Lees **eerst `state/insights.md`** (wat bij ons werkt per format, land, hook en uur; automatisch bijgewerkt),
   dan `state/stats.json` (onze eigen cijfers), `state/trends.json` (wat NU viraal gaat in onze niche),
   `data/catalog.json`, `state/queue.json` en de titels in `episodes/`.
2. **Leer eerst** (schrijf voor jezelf 3 regels op):
   - Welke 2 eigen video's scoorden het best (views, `avg_view_pct`) en wat hadden ze gemeen? Welke 2 flopten?
   - Welke 5 titels in `trends.json` (vooral `outliers_small_channels`: kleine kanalen met veel views, daar trekt het
     ONDERWERP) passen bij onze data? Welk patroon zit erin (raadspel, rivaliteit tussen twee landen, vlaggen,
     "this country...", extreem getal)? Neem het patroon over, nooit de video zelf.
3. **Schrijf drie kandidaten** (elk: titel + eerste gesproken zin + eerste beeld + format), over drie verschillende
   onderwerpen. Geef elk een score van 1 tot 10 op deze vier vragen en kies de hoogste som:
   - Stopt een scroller binnen 1 seconde? (herkenbaar land/vlag, vraag aan de kijker, schokkend getal in beeld)
   - Wil de kijker het antwoord weten voor hij verder kan? (open lus, raden)
   - Voelt de kijker zich aangesproken? (zijn land, zijn loon, zijn prijzen, trots of verontwaardiging)
   - Lokt het een reactie uit? (mensen verdedigen hun land, zijn het oneens, geven hun eigen cijfer)
   Is de beste som lager dan 28, bedenk dan drie nieuwe. Een middelmatige video schaadt het kanaal: YouTube toont de
   volgende dan aan minder mensen.
4. Haal de cijfers **alleen** uit de bestanden in `data/` (lees ze met Python). Verzin nooit een getal. Kies het meest
   recente jaar met data voor alle landen in de vergelijking en noem dat jaar.
5. Schrijf de twee 3D-afleveringen `episodes/hNNN.json` (volgende nummers, drie cijfers; zie "Twee 3D-video's per dag") en zet de derde video klaar (zie "De derde video: slot 11:30").
6. Controleer elk bestand: `python3 scripts/validate.py episodes/hNNN.json`. Los elke FOUT op.
7. Commit en push naar `main`. GitHub Actions maakt dan de video en stuurt hem naar Telegram ter goedkeuring.
8. Eindig met: het gekozen onderwerp, de drie scores, en welk trend-patroon je gebruikte.

## De reeks: format `fit` (test 1 van de virale methode, eind december 2026)

**Deze sectie gaat voor op het schema hieronder zolang er bestanden in `series/fit/` staan.**

Waarom: Map Contest (7.890 abonnees) haalt met "How many countries fit in ...?" een mediaan van 188.000 (16 video's), met "Can X hold Y?" 49.000
(11 video's) en met "How many European countries / US states fit ...?" 39.000 (8 video's). Wij nemen de vraag over, met een eigen draai:
niet alleen op oppervlakte, ook op **inwoners** en **economie**.

| slot | wat |
|---|---|
| `"14:30"` | `stack3d` op **inwoners** (`SP.POP.TOTL`): de drie video's op inwoners haalden 7.375, 5.527 en 2.475 views tegen een mediaan van 1.092 |
| `"17:30"` | de volgende aflevering van de reeks; op **zondag** een `story3d` (één sterk conflict per week in plaats van elke dag een verhaal) |

- **Zo zet je de volgende klaar**: neem het laagste nummer in `series/fit/`, verplaats het ongewijzigd met `git mv series/fit/fNNN.json episodes/`, en
  draai `python3 scripts/validate.py episodes/fNNN.json`. Eén per dag. Schrijf zelf niets om: de volgorde is de test.
- **De test**: 5 zonder stem en 5 met Fenrir (`am_fenrir`, Kokoro, keuze van Arno op 27 december 2026), verder gelijk (zelfde duur, muziek per paar, maatstaven gelijk verdeeld).
- **Vaste regels**: vraag, kaart en teller vanaf beeld 1, altijd beweging, 15 seconden, nooit het antwoord in titel, kop of beschrijving.
- **Beslis na 10 video's**: mediaan boven 2.100 views en minstens 60% blijft kijken: de reeks gaat door. Anders stopt ze.
- **Uitschieters** staan in `state/insights.md` (minstens 5 keer de mediaan). Maak daar binnen 48 uur varianten van: zelfde format en vraag, ander land of
  andere maatstaf (`python3 scripts/make_fit.py list` toont elk antwoord), en laat de rest van de reeks even wachten.
- Is `series/fit/` leeg: geen nieuwe afleveringen maken voor er beslist is; meld dat in je slotzin.
- Elke aflevering heeft een eigen verrassing nodig. Alleen de vlag wisselen lijkt op sjabloonwerk en dat betaalt YouTube niet uit.

## De derde video: slot 11:30 (keuze van Arno, 28 december 2026)

De derde video is nooit een los nieuw idee. Hij is altijd een van deze twee:

- **A. Een betere versie van een eigen hit.** Een oude video van ons die ver boven de rest zat, opnieuw gemaakt in de vorm die nu het best werkt (nu: `stack3d`).
  Zelfde onderwerp en hoek, maar met onzekere afloop, laatste klap en verschil dat je je kunt voorstellen. Klaargezet in `series/remake/`.
- **B. Een sterke video uit de niche, stap voor stap nagemaakt.** Hoek, eerste beeld, wendingen, tempo en einde nemen we over; beeld, tekst, cijfers, muziek en
  minstens één twist zijn van ons. Alleen met een ontleed recept uit `docs/NICHE.md`. De wereldbol (`globe`) is recept 1.

| dag | bestand | soort |
|---|---|---|
| 29 december | `series/globe/` g001 | B |
| 30 december | `series/moon/m001.json` (de maan, goedgekeurd door Arno) | B |
| 31 december | g002 | B |
| 1 januari | `series/remake/r001.json` (Indonesië, oppervlakte) | A |
| 2 en 3 januari | g003, g004 | B |
| 4 januari | r002 (Pakistan, oppervlakte) | A |
| 5 januari | g005 | B |
| 6 januari | r003 (India, oppervlakte) | A |

- **De maan**: `git mv series/moon/m001.json episodes/m001.json`, niets aanpassen, validate.py draaien. moon.yml maakt de video en stuurt hem naar Telegram.
  Een tweede maan of een andere planeet komt pas na 48 uur cijfers van m001, en alleen boven 2.100 views. g006 bewaar je voor de eerste vrije B-dag na 6 januari.
- **Zo zet je een remake klaar**: `git mv series/remake/rNNN.json episodes/hNNN.json` met het volgende h-nummer, pas alleen `id` aan en draai validate.py. Schrijf hem
  **voor** de vergelijking van 14:30 (lager nummer), en kies de afloop van 14:30 zo dat er nooit drie dezelfde na elkaar komen.
- Remake en 14:30 hebben op dezelfde dag nooit dezelfde toren, en ook hier geldt: niet twee keer dezelfde toren binnen vier dagen. Botst het, neem dan een wereldbol en
  schuif de remake een dag op.
- **Op zondag geen remake**: dan maakt GitHub al een `stack3d` en een `story3d`, en een derde komt te laat.
- **Vanaf 7 januari** wissel je A en B af. Is `series/remake/` leeg, schrijf dan zelf een remake: neem uit `state/stats.json` de best bekeken video van minstens 14 dagen
  oud die nog geen remake kreeg (veld `remake_of`) en waarvan het idee in `stack3d` past. Is er geen klaar recept voor B, maak dan A.
- Een recept dat een nieuw beeld vraagt, komt pas in de dagelijkse run als Arno één voorbeeld goedkeurde.
- **Beslis per soort na 5 video's** van minstens 48 uur oud: mediaan boven 2.100 views gaat door.

## De wereldbol: format `globe` (derde video per dag, slot 11:30, gevraagd door Arno op 28 december 2026)

Een wereldbol draait van land naar land en elk land komt als gouden toren omhoog, op schaal. De kijker zoekt zijn eigen land. Geen stem.

- **Op de dagen in "De derde video"** (dat schema gaat voor), naast de twee andere. Staat er een bestand in `series/globe/`: verplaats het laagste nummer ongewijzigd met
  `git mv series/globe/gNNN.json episodes/` en draai `python3 scripts/validate.py episodes/gNNN.json`. g001 tot g005 zijn al als video gemaakt
  (branch `globe-klaar`); GitHub stuurt die gewoon door.
- **Is de map leeg en is het een B-dag, schrijf dan zelf de volgende** `episodes/gNNN.json`, met het vorige bestand als voorbeeld:
  1. Kies een cijfer dat iedereen op zijn eigen leven kan plakken (loon, prijzen, lening, zorg, stroom) en dat nog niet in een `g`-bestand zat.
     Bekijk de waarden met `python3 scripts/globe.py list <indicator>` (`--per` = per inwoner).
  2. Nummer 1 moet verrassen en echt nummer 1 van de wereld zijn. Lijkt een waarde onmogelijk (een fout in de data), kies dan iets anders.
  3. `route`: 8 tot 12 landen met veel kijkers (VS, India, Nigeria, Brazilië, VK, Filipijnen, Pakistan, Indonesië). Begin met een hoge of bekende toren,
     wissel hoog en laag af, vlieg zo weinig mogelijk heen en weer en eindig met nummer 1. Ontbreekt een land in `LAND` in `scripts/globe.py`, voeg het toe.
  4. `height`: 1.1 tot 1.25 voor een klein land op 1, 0.75 voor een groot land zoals de VS.
  5. `end`: twee korte regels. `{times}` = hoeveel keer het land in `compare`, `{price}` = wat 1 dollar nu kost bij inflatie, `{of10}` = de hoogste waarde op 10 mensen (bij %).
  6. `label` zegt precies wat het cijfer meet. Telt het cijfer meer mee dan de vraag laat denken (industrie, overheid), zeg dat dan ook.
- De titel bevat YOUR en eindigt op "(in 3D)" met een emoji. Nummer 1 staat nooit in titel, kop of beschrijving.
- **Beslis na 5 video's** (minstens 48 uur oud): is de mediaan hoger dan 2.100 views, dan gaat de reeks door. Anders: meld het in je slotzin en maak geen nieuwe.

## Twee 3D-video's per dag, één run om 4:41 (sinds 2026-12-24, keuze van Arno)

Waarom: gewone Shorts hangen al vijf weken rond 1.000 views, ook al blijven er meer mensen kijken (35% werd 50%). Meer van hetzelfde helpt
niet. Elke dag dus precies **twee** afleveringen, allebei 3D, plus één wereldbol (sectie hierboven), samen in **één** commit. `quiz`, `facts`, `worldsplit`, `truesize`, `bubbles`, `chat` en
`tale` maken we niet meer in de dagelijkse run (de uitleg verderop blijft staan als naslag).

| slot | wat | bestand |
|---|---|---|
| `"14:30"` | een **3D-vergelijking** (`stack3d`): "7 countries vs *America*" | `episodes/hNNN.json` |
| `"17:30"` | een **3D-verhaal** (`story3d`) met de vaste groep | `episodes/hNNN.json` (volgend nummer) |

- **De vaste groep** (`data/cast.json`): India, America, China, Britain, Indonesia en Pakistan, elk met een eigen stem, hoofddeksel en karakter.
  Schrijf hun zinnen in dat karakter (China blijft kalm, Britain is altijd beledigd, America wil alles kopen). Minstens één van de zes speelt mee,
  liefst twee. Geef elk van de zes binnen twee weken minstens twee keer een hoofdrol, en niet twee dagen na elkaar hetzelfde duo.
- **Wissel de soort verhaal af** met het veld `kind`: `funny` (grappige ruzie), `underdog` (van niets naar rijk), `history` (vreemde geschiedenis).
  Kijk naar het vorige `story3d`-bestand en neem de volgende in die volgorde. Op 7 januari vergelijken we ze in `state/insights.md`.
- De twee video's van een dag hebben niet hetzelfde land in de hoofdrol.
- Bedenk per slot drie kandidaten en scoor ze zoals hierboven. Neem de tijd voor het verhaal: dat is de belangrijkste video van de dag.
- Verwijder nooit een video om hem opnieuw te posten: YouTube ziet dat als spam.
- **24 december 2026: h003 en h004 zijn al gemaakt voor die dag. Schrijf dan niets en eindig met één zin.**

### Extra controle voor 3D-video's en nieuwe reeksen (27 december 2026)

Niet voor de 10 klaargezette `fit`-afleveringen: die blijven ongewijzigd, anders is de test met en zonder stem niet eerlijk.
Bron: Arno's overzicht van twee andere kanalen (Body Fact, Oddly Genius), niet nagerekend. Daar hing de hook het duidelijkst samen met views.
Bij ons minder: we zitten rond 45% blijvers en toch op ongeveer 1.000 views. Kijk dus eerst naar **idee, titel en doorsturen**, dan pas naar de hook.

- **Doorsturen**: schrijf voor jezelf in één zin wie dit naar wie stuurt en waarom ("een Pakistaan naar zijn Indiase collega"). Lukt dat niet, neem
  een ander idee.
- **Vraag alleen als de uitslag onzeker is.** Geen vraag waarvan de kijker het antwoord al weet. Titel, `headline` en beschrijving verklappen het nooit.
- **Zin 1**: iets bekends dat iets geks doet, max. 10 woorden voor een kind van 10 (de strengere grens van het format gaat voor). Geen los getal, geen
  vakwoord. **Zin 2** is licht: max. 12 woorden, geen uitleg.
- **Conflict toon je in beeld**, niet als discussie tussen twee stemmen.
- **Eigen verrassing en afloop** per aflevering. Alleen een andere vlag is een sjabloon.
- **Beoordeel een video pas na 48 uur**, en laat minstens 3 uur tussen twee video's (14:30 en 17:30 is precies 3 uur).

### Leren van wat al online staat (27 december 2026, ideeën om te testen)

Bron: tips van andere makers, niet nagekeken. **Niet voor de reeks `fit` zolang die test loopt**: volgorde en inhoud liggen vast en de regels daar gaan voor.

- **Verander alleen het stuk waar kijkers weggaan.** `state/stats.json` heeft geen kijkcurve, dus dit is een ruwe aanwijzing. Vergelijk met andere video's
  van hetzelfde format, en pas als er minstens 5 zijn met `avg_view_pct` (loopt zo'n 3 dagen achter; op 27 december had `stack3d` er 1 en `story3d` 1):

  | wat je ziet | waarschijnlijk | verander in de volgende video |
  |---|---|---|
  | weinig blijft (`engaged_views` / `an_views`) | de opening | `headline`, eerste beeld en zin 1 |
  | genoeg blijft, maar `avg_view_pct` is laag | het midden of het einde | maak de vraag onderweg sterker, en geef het antwoord pas in de laatste scène |

  Midden of einde weet je alleen met de kijkcurve uit YouTube Studio. Heb je die niet, schrijf dan "niet te zien" en gok niet.
- **Herhaal een uitschieter (minstens 5 keer de mediaan) met 2 of 3 nieuwe eerste zinnen.** Houd format, soort vraag en opbouw gelijk, maar neem telkens een
  ander land of een andere maatstaf: dezelfde video met alleen een nieuwe zin lijkt op spam. Kies per variant een andere `hook_type`, en hooguit één
  variant per dag, in het slot van de uitschieter. De laatste zin moet weer aansluiten op de nieuwe eerste zin.
- **Vergelijk op zondag de woorden** in titel en zin 1 van de 5 beste en 5 zwakste video's, binnen hetzelfde format en ouder dan 48 uur. Let op het werkwoord,
  de lengte en waar het land staat. Heeft een format minder dan 10 video's, trek dan geen besluit. Probeer hooguit één verschil per week uit, en noem het in je slotzin.

## 3D-hero: format `stack3d` (sinds 2026-12-22, Arno: "naar een hoger niveau, doel 1 miljoen views")

Blokken met vlaggen vallen in een 3D-wereld op elkaar naast één reusachtige toren, alles op schaal, gemaakt met Blender. Het is de
3D-versie van ons sterkste idee ("bigger than these 7 countries combined"). Voorbeeld: `episodes/h001.json`.
- **Bestand** `episodes/hNNN.json` (eigen nummering h001, h002...; `id` gelijk), elke dag om 14:30.
- **De spanning is dat niemand weet of het lukt.** Kies 5 tot 10 landen die samen 90 tot 99% (**net niet**) of 101 tot 106% (**net wel**) van
  de toren halen, van klein naar groot, met het bekendste land als laatste klap. Zonder dat laatste blok is de stapel altijd lager dan de toren.
  Wissel de afloop af zonder vast patroon: validate.py weigert een derde keer na elkaar dezelfde. Beeld, lijn en confetti volgen vanzelf uit de cijfers. Reken met Python alle combinaties uit; validate.py controleert elk getal met `data/worldbank`.
- **Velden**: `hero` {flag, label, value}, `indicator` en `year` (het CSV-bestand), `value` in miljoenen, `drops` [{flag, label, value, at}]
  in `props`; `at` is het woord waarop het blok landt. `headline` max. 24 tekens met " vs " ("10 countries vs *India*").
- **Tekst** 18 tot 36 woorden: (1) uitdaging van max. 6 woorden die meteen zegt waarover het gaat ("Are seven countries bigger than America?"), (2) namen snel na elkaar, (3) het laatste land apart ("And now, all of
  America!"), (4) `reveal`: de uitslag, (5) een vraag die terugloopt naar zin 1 ("So who could beat it?").
- **Wissel de toren af**: America, India, China, Indonesia, Pakistan, daarna ook Brazil en Nigeria. Nooit twee keer dezelfde toren binnen vier dagen.
- **Wissel de maatstaf af**: inwoners (`SP.POP.TOTL`, 2025) of oppervlakte (`AG.LND.TOTL.K2`, 2024), beide in miljoenen. "Groter dan deze landen
  samen" is ons best bekeken idee (2.078 views). Andere cijfers tel je niet op. Bij oppervlakte vier cijfers na de komma (9.1474).
- **Eerste bewijs (25 december 2026):** `h001` (10 landen tegen India, inwoners) haalde in twee dagen 3.294 views, drie keer de mediaan en het record
  van het kanaal. Maak daarom vóór 31 december een deel 2 met India als toren en andere landen, met "(Part 2)" in de titel.
- **Winnaar (28 december 2026).** Alle vier de eerste video's op inwoners haalden 3.126 tot 8.430 views (India deel 2 na één dag, met een tweede golf na urenlange stilte); de beste van de 117 andere Shorts haalde 2.079. Hetzelfde idee in
  2D bleef op een mediaan van 1.087 en de 3D-verhalen van dezelfde dagen rond 1.050. Het is dus de combinatie: 3D, stapelen en een onzekere afloop. Verander die drie niet.
- **Volgende torens, in deze volgorde** (varianten van de winnaar; de regels hierboven blijven gelden, reken elk getal na met `data/`). Is een regel gemaakt, sla hem dan over:

  | datum | toren | stapel, van klein naar groot | uitslag |
  |---|---|---|---|
  | 29 december | Pakistan | Belgium, Netherlands, France, Britain, Germany | 98,7%, net niet |
  | 30 december | Bangladesh | New Zealand, Australia, Saudi Arabia, Canada, Britain | 103,1%, net wel |
  | 31 december | India, "(Part 3)" | Bangladesh, Brazil, Nigeria, Pakistan, Indonesia, America: de 6 grootste landen na India en China | 103,1%, net wel |

- **Maak het verschil tastbaar** bij `reveal`: zoek met Python een land dat net iets groter is dan het verschil. Net niet: "Short by less than one
  Costa Rica". Net wel: "They did it! By less than one Netherlands." Verklap de afloop niet in titel, `headline` of `description`.
- De render is hero.yml (niet render.yml): ca. 35 minuten voor twee afleveringen tegelijk, daarna vanzelf in Telegram.
- **Meet het**: na 6 hero's moet de mediaan van `stack3d` in `state/insights.md` boven die van `quiz` liggen. Zo niet: pas het idee aan
  (andere toren, ander laatste land), en meld het in de slotzin van de run.

### Test: Fenrir als verteller (gevraagd door Arno op 28 december 2026)

- **Elke toren (`stack3d`, ook de remakes) krijgt vanzelf de stem Fenrir van Google Gemini**, zodra de sleutel `GEMINI_API_KEY` bij de GitHub-secrets staat.
  Je hoeft niets in het bestand te zetten. Zonder sleutel, bij de daglimiet of bij een storing spreekt Aiden de hele video in.
- **Andere video's**: zet bij de `story3d` van zondag om de beurt `"narrator": "fenrir"` in het bestand (3 januari wel, 10 januari niet, enzovoort).
  Personages houden hun eigen stem. De reeks `fit` blijft zoals ze is: die test loopt al.
- `tone` werkt ook bij Fenrir: korte regie in gewoon Engels. Schrijf nooit regie in `text`, want die wordt letterlijk voorgelezen.
- Welke stem een video echt kreeg, staat in Telegram en als `narrator` in `renders/<id>.timeline.json` (branch `renders`).
- **Beslis na 5 torens met Fenrir** (minstens 48 uur oud): vergelijk de mediaan van views en van % dat blijft kijken met de torens met Aiden. Tel remakes
  en gewone torens apart. Zijn beide hoger, stel Arno dan voor om Fenrir overal te gebruiken. Hij beslist; Aiden blijft tot dan de vaste stem.

## 3D-verhaal: format `story3d` (sinds 2026-12-22, Arno: "van de landen personages maken en een verhaaltje vertellen, zodat mensen blijven kijken")

Een waargebeurd verhaal van 20 tot 32 seconden met twee landen als bollen met ogen in een 3D-wereld. Aiden vertelt, de landen praten zelf.
Voorbeeld: `episodes/h002.json` (Maleisië zet Singapore buiten). Waarom: `chat` met personages houdt 44 tot 57% van de kijkers, foto's met een
vertelstem maar 31 tot 35%.
- **Bestand** `episodes/hNNN.json`, zelfde nummering als `stack3d`, elke dag om 17:30.
- **Kies het verhaal streng.** Goed is: een echte gebeurtenis tussen twee landen, met een onrecht of vreemde wending en een omkering
  ("de kleine wint"). Je kan het in één zin navertellen aan een vriend. Geen politiek van vandaag, religie, oorlogsslachtoffers of spot met een volk.
- **Elk feit controleren.** Open zelf minstens twee bronnen met WebFetch (Wikipedia of een officiële site) en zet ze in `sources`. Staat een
  detail er niet letterlijk, dan komt het niet in de tekst. Een grapje van een personage mag, zolang het geen onwaar feit beweert.
- **Opbouw (7 tot 13 shots)**: (1) val midden in de ruzie binnen, max. 6 woorden, een personage roept; (2) wat er gebeurde, met één straf getal;
  (3) het dieptepunt, de underdog praat; (4) het plan; (5) de ommekeer in drie snelle stappen; (6) de vergelijking in geld of cijfers;
  (7) een grap waarin de rollen omgekeerd zijn en die bijna dezelfde woorden gebruikt als shot 1, zodat de lus klopt. Geen slotvraag nodig.
- **Elk shot verandert het beeld.** Nooit twee keer na elkaar hetzelfde `shot`. Geen shot langer dan 4 seconden: staan er twee cijfers of twee
  zinnen in, maak er dan twee shots van met elk een eigen `big` (zie `h004`, "461" en "~2,000"). Zinnen van max. 18 woorden, personages max. 8.
- **Velden per shot** (`props`): `shot` = `duo`, `follow:id`, `tv:id`, `close:id`, `island`, `city`, `wide`, `meet`; `mood` {id: neutral, happy,
  angry, smug, shocked, sad} (blijft gelden tot de volgende); `who` = personage dat praat (krijgt een tekstballon); `big` + `at` = reuzentekst
  op een woord (max. 12 tekens, dan blijft het groot); `place` {id: x} = meteen ergens anders; `do` = acties op een woord (`at`): `kick` (who, target, to), `launch`, `go` (who, to, dur),
  `cry`, `tv`, `shades`, `factories`, `ships`, `towers`, `coins` (stacks; standaard bbp per persoon, of met `indicator`,
  `label`, `scale`, `digits`, `prefix` en `suffix`, bv. `NY.GDP.MKTP.CD`, "GDP", 1e12, 2, "$", "T"; validate.py controleert ze), `grow` (who, to: wordt groter
  of kleiner), `warships`, `prop` (kind, x, y, `lying`, `turn`, `scale`, `shots` = hoeveel shots hij blijft) en `pass` (kind, who, target: vliegt van de een
  naar de ander). Voorwerpen: pig, panda, flag (+ `flag`), tents, gold, moneybag, bottle, teapot, plant, crate, island. Shot `prop:pig` zoomt in op een voorwerp.
- **Decor** (bovenaan de aflevering): `stage` = `isle` (vasteland en klein eiland, voor een `kick`), `land` (samen op één eiland, x van -3 tot 3) of `split` (elk
  een eigen land met zee ertussen, x = -3.6 en 3.6); `ground` = grass, snow, sand; `decor` = town, forest, none. Wissel het decor elke dag.
- **Regie voor de stem**: zet bij elke vertelzin `tone` in `props`, in gewoon Engels en telkens anders ("Deadpan, like a crime documentary.",
  "Whispering, sharing a secret."). Dat maakt Aiden levendig. Personages krijgen hun toon van `mood`.
- **Cast**: precies twee, `[{"id": "gb", "size": 1.8, "at": -3}, {"id": "us", "size": 1.8, "at": 3}]`; vlag, stem en kenmerk komen uit `data/cast.json`. Voor
  een land buiten de groep voeg je zelf `flag`, `name` en `voice` toe (Ryan of Aiden, met -4 tot +6 halve tonen). `size` tussen 0.8 en 2.4 vertelt wie
  machtig is. Bij stage `isle` staat het tweede op de rand (x = -1) en gaat het na een `kick` naar x = 6.2.
- **Voorbeelden**: `h002` (isle, kick, munten) en `h004` (land, voorwerpen, oorlogsschepen, droge humor).
- **Woordkeuze**: "makes ... per person" bij bbp per persoon, nooit "earns" of "salary".
- **Meet het**: 60% blijvers of meer: meer van die soort. Tussen 50 en 60%: alleen shot 1 en 2 anders. Onder 50%: ander soort verhaal.
- **Een verhaal dat minstens 1,3 keer de mediaan haalt** krijgt binnen een week een deel 2 met een van dezelfde landen.

**Verhalen op voorraad** (kern nagekeken op 2026-12-23; open de bron opnieuw voor je schrijft, en zoek zelf nieuwe):
1. underdog, India en Britain: de leerling haalt de meester in. `NY.GDP.MKTP.CD`: 2021 India 3,17 tegen 3,21 biljoen dollar, 2022 India 3,26 tegen 3,19.
   Eerlijke wending: in 2025 staat Britain weer net voor (4,01 tegen 3,91). "This is not over."
2. funny, China en America: pandas te huur ([Panda diplomacy](https://en.wikipedia.org/wiki/Panda_diplomacy)): tot 1 miljoen dollar per jaar, en elk jong blijft van
   China.
3. history, Britain en China: de theespion ([Robert Fortune](https://en.wikipedia.org/wiki/Robert_Fortune)). Verkleed als Chinese koopman haalt hij in 1848
   theeplanten uit China naar India, voor de East India Company.
4. history, Britain en Nederland: een Indonesisch eilandje van 3 kilometer geruild voor Manhattan ([Run](https://en.wikipedia.org/wiki/Run_(island)), 1667).
5. history, Russia en America: Alaska voor 7,2 miljoen dollar, twee cent per acre ([Alaska Purchase](https://en.wikipedia.org/wiki/Alaska_Purchase)).
6. funny, Canada en Denmark: de whiskyoorlog ([Whisky War](https://en.wikipedia.org/wiki/Whisky_War)); alleen als bonus, want niemand uit de vaste groep.

## Shorts als trailer voor de lange video

Lange video's leveren het geld op. Is er een lange video over hetzelfde land of dezelfde rivaal, zet dan in de Short het veld
`"related": "lvNNN"`. Arno krijgt dan in Telegram de link om die video in Studio bij "Gerelateerde video" te kiezen (kijkers zien hem
als knop in de Short). In de week van een nieuwe lange video verwijzen minstens 3 Shorts ernaar. Zeg in de Short zelf nooit
"watch the full video": dat is het sein om weg te vegen.

## Wat de cijfers zeggen (stand 2026-11-16)

- Tot 13 november kreeg een nieuwe video 1 tot 12 views. Sinds de nieuwe look (14 november) is dat omgeslagen:
  - "America vs Japan: who lives better?" 78 en "China's economy was smaller than Spain's" 42: **de nieuwe look alleen is goed voor ca. 5 tot 10 keer meer**.
  - "India vs Pakistan: who is richer? 3 rounds" **410** en "India has more people than these 5 countries combined" **476** binnen
    één dag, met de eerste echte likes (8 en 4) en een kijker die vlaggen in de reacties zet. **India erbij is nog eens 5 tot 10 keer meer.**
- Wat de twee winnaars gemeen hebben, en wat elke video dus moet hebben:
  1. **India staat in de titel, op het eerste beeld en in de eerste gesproken zin.**
  2. Een **tegenstander** die Indiërs iets doet (Pakistan, China, of "vijf landen samen").
  3. Een **maatstaf die een kind snapt**: wie is rijker, wie heeft meer mensen, wie leeft langer.
  4. De titel is een **strijdvraag of een stoere bewering**, geen onderwerp.
  5. Het slot vraagt om een **kant te kiezen**, en kijkers antwoorden met hun vlag.
- Oudere lessen blijven gelden: één extreem getal + "this country" werkte (207 en 101 views), abstracte percentages van de
  economie flopten. Zoekverkeer (63 views) komt op titels met landnamen.
- In de niche gaan bij kleine kanalen viraal: "You Are Rich In This Country", "This Country Has a Very Weak Currency",
  "India vs Pakistan" vergelijkingen, "Which country has more ...?", vlaggen rangschikken, raad-het-land.

## India eerst (naslag; sinds 2026-12-24 geldt de vaste groep van zes)

- **De video van 14:30 heeft India in de hoofdrol**, die van 17:30 is een `story3d` of `chat` met landen als personages, die van 07:30 test een
  ander trots land met een groot publiek (Philippines, Indonesia, Nigeria, Brazil, Mexico, Turkey, Egypt) of de reeks "Your money there".
- Tegenstanders voor India, wissel ze af: Pakistan, China, Bangladesh, USA, UK (de oude kolonisator), Japan, Russia, Germany,
  "all of Europe", "these 5 countries combined". Nooit twee dagen na elkaar dezelfde tegenstander met dezelfde maatstaf.
- Maatstaven, van sterk naar zwak: bevolking, leger (`MS.MIL.TOTL.P1`, `MS.MIL.XPND.CD`), grootte van de economie, inkomen per persoon,
  reserves met goud (`FI.RES.TOTL.CD`), oppervlakte, export, internetgebruikers, levensverwachting, groei. Kijk in `data/catalog.json`
  wat er is; ontbreekt een bestand nog, neem dan een andere maatstaf.
- **Eerlijk blijven.** India mag verliezen op een maatstaf; een duel dat 2-2 of 3-1 eindigt lokt juist reacties uit. Verzin of
  verdraai nooit een cijfer om een land te laten winnen, en geen politiek, religie of oorlog: alleen cijfers.
- **Vervolg op een winnaar.** Heeft een video in `stats.json` minstens drie keer zoveel views als de mediaan van de laatste tien, maak
  dan binnen twee dagen een deel 2 met dezelfde landen en nieuwe maatstaven. Titel eindigt op "(Part 2)", en het slot van elk duel
  mag een volgend deel beloven ("Round five tomorrow.").
- **Herhaal de beste van de week** (sinds 2026-11-26: alles blijft rond 1.000 hangen, dus de 3×-regel slaat nooit aan). Is er een
  video van de laatste 7 dagen met minstens 1,3 keer de mediaan en nog geen vervolg, maak dan in slot 07:30 een nieuwe met
  **hetzelfde format, hetzelfde land en dezelfde soort titel**, maar een nieuwe maatstaf (bv. ep040 "Indonesia 🇮🇩: only 3 countries
  have more people", worldsplit, 1.410 views → "Indonesia 🇮🇩: only X countries are bigger", worldsplit). Zo leert het kanaal wat werkt.
- **Titel**: begint met de landen en bevat hun vlag-emoji: "India 🇮🇳 vs Pakistan 🇵🇰: who is richer?". Max. 60 tekens.
- **Hashtags**: eerst de landen (`india`, `pakistan`), dan `indiavspakistan`-achtige combinatie, dan `geography` of `countrycomparison`.
- **Slot**: laat kiezen en vraag om de vlag: "India or Pakistan? Comment your flag."
- **Vertaling** (veld `localizations`): staat er een land in de hoofdrol waar men een andere taal spreekt, voeg dan titel en
  beschrijving in die taal toe. YouTube toont ze aan kijkers met die taalinstelling. India: `hi`, Pakistan: `ur`, Bangladesh: `bn`,
  Indonesia: `id`, Brazil: `pt`, Mexico en Argentina: `es`, Turkey: `tr`, Philippines: `fil`, Egypt: `ar`. Voorbeeld:
  `"localizations": {"hi": {"title": "भारत 🇮🇳 vs पाकिस्तान 🇵🇰: कौन ज़्यादा अमीर है?", "description": "भारत या पाकिस्तान? असली आंकड़े, तीन राउंड। अपना झंडा कमेंट करें।"}}`.
  Vertaal natuurlijk en kort (max. 60 tekens), dezelfde belofte als de Engelse titel, zelfde cijfers. De video zelf blijft Engels.

## Het eerste beeld (verplicht veld `headline`)

Twee op drie kijkers veegden weg in de eerste seconde. Daarom opent elke video nu met een schermvullend beeld: de vlaggen
van de eerste scene over het hele scherm en de `headline` in reuzenletters. Na een halve seconde schuift die kop naar boven
en blijft hij de hele video staan. Onderaan draait een wereldbol die naar elk land vliegt dat een `flag` heeft.

- `headline`: de vraag of belofte van de video, **maximaal 28 tekens**, met het sterkste woord tussen sterretjes (wordt geel):
  `"Who lives *better*?"`, `"$1 = *89,500* of this?"`, `"Guess the *country*"`, `"India or *Pakistan*?"`.
  Het moet een vraag zijn die de kijker zelf wil beantwoorden. Geen onderwerp ("Inflation 2025"), wel een uitdaging.
- `cover` (optioneel): `{"flags": ["in", "pk"], "vs": true}` kiest zelf de vlaggen van het eerste beeld. Zonder `cover` neemt de
  video de eerste twee vlaggen uit de eerste scene. Bij een raadsel waar het land geheim moet blijven: `{"flags": []}`
  (dan komt er een blauw beeld met alleen de vraag).
- De eerste gesproken zin zegt hetzelfde als de headline, in andere woorden, en begint meteen (geen "Did you know").
- Sinds 2026-11-30 is de headline liever de clou dan een vraag: zie "De hook" hieronder.

## De drie reeksen (hier zetten we op in)

Uit onze cijfers en uit wat bij kleine kanalen viraal gaat. **Vier op vijf video's** horen bij een van deze reeksen; de vijfde
mag een experiment met een ander format zijn. Kijk in `state/stats.json` welke reeks het best scoort en maak daar meer van.

1. **"Your money there"** (format `quiz`, `bubbles` of `choice`; nieuw sinds 2026-11-23, vervangt de countdown "This country...",
   die 8 keer een mediaan van 24 views haalde): wat jouw geld waard is in een ander land. Prijsniveau = `NY.GDP.PCAP.CD` gedeeld
   door `NY.GDP.PCAP.PP.CD` (VS = 1). "$100 in America buys what $26 buys in India." "In Pakistan your $100 feels like $400."
   Het grootste virale format buiten onze niche ("You are rich in this country"). Altijd met bekende landen en het jaar van de data.
   Geen top 5 countdown meer, tenzij `state/insights.md` laat zien dat hij weer werkt.
2. **Land tegen land** (format `battle`, `quiz` of `race`): twee rivalen met een groot, trots publiek en een simpele maatstaf.
   India vs Pakistan, India vs China, USA vs China, Philippines vs Indonesia, Nigeria vs South Africa, Brazil vs Argentina,
   Mexico vs USA, UK vs France, Japan vs South Korea, Turkey vs Greece. De titel begint met de twee landen.
3. **Raad het** (format `quiz`, `choice`, `truefalse`, `clues`): de kijker speelt mee en zet zijn score in de reacties.
   Altijd met een bekend land en een antwoord dat verrast.

Maatstaven die iedereen snapt winnen altijd: bevolking, loon, prijs van iets, wat je munt waard is, hoe lang je leeft.
De titel is maximaal 60 tekens en begint met de landen of het getal.

## Wat de cijfers per format zeggen (stand 2026-11-23, zie `state/insights.md` voor de actuele stand)

- **quiz** (47% blijft kijken, mediaan 1000 views) en **bubbles** (39%, 1053) zijn onze beste formats: neem bij twee van de drie
  video's een van deze twee. **battle** (27%) verliest te veel kijkers in het midden: alleen met maximaal 3 rondes en een
  verrassing in ronde 2. **countdown** (mediaan 24) niet meer.
- Ons grootste probleem is niet het onderwerp maar dat **twee op drie kijkers in de eerste seconden wegvegen** (33% blijft, sterke
  Shorts halen 70 tot 80%). Elke regel hieronder over de hook gaat voor op alle andere.

## Soort opening (verplicht veld `hook_type`)

Kies er één en wissel af (nooit drie keer dezelfde op een dag). Zo leert `state/insights.md` welke opening werkt.
- `claim`: een bewering waar de helft van de kijkers het mee oneens is. "Pakistan beats India in this one."
- `question`: een vraag die de kijker zelf wil beantwoorden. "India or the UK: who is richer now?"
- `number`: één schokkend getal in beeld en in de eerste zin. "One dollar. Eighty-nine thousand of this money."
- `you`: spreekt de portemonnee of het land van de kijker aan. "Your hundred dollars is worth four hundred here."
- `challenge`: daagt uit. "Only one in ten gets all three right." (alleen als het niet verzonnen is: liever "Get all three right?")

## Sticker op het eerste beeld (optioneel `cover.badge`)

Een rode schuine sticker onder de headline, max. 12 tekens, in hoofdletters: `"PART 2"`, `"3 ROUNDS"`, `"REAL DATA"`, `"GUESS IT"`.
Gebruik hem bij een deel 2 altijd, anders alleen als het de belofte sterker maakt.

## Leuke weetjes met echte foto's (sinds 2026-11-25, Arno: "niet zo saaie weetjes")

Arno vindt de datavideo's te droog. Alle video's blijven steken op ongeveer 1.000 views: dat is de testgroep van YouTube, en
omdat maar een derde blijft kijken, gaat de video daarna niet verder. **Daarom is minstens één video per dag een `facts`-video**:
"Sounds fake but true"-weetjes over landen en geld (de reeks "Sounds Fake But True" haalde 15 tot 60 miljoen views per video).

- **Weetjes komen uit `data/facts.json`** (gecontroleerd op Wikipedia, met `wiki` en `check`; `image` is de artikeltitel voor de foto, of `{"flag": ".."}`). Een nieuw weetje mag ook, maar dan
  met `source: {"wiki": "Artikel", "check": ["woord", "getal"]}`: de render zoekt een zin in dat artikel met al die woorden en
  stopt als hij hem niet vindt. Verzin dus nooit een weetje.
- **Elk weetje heeft een echte foto**: `image: {"wiki": "Artikeltitel"}` geeft de hoofdfoto van dat Wikipedia-artikel (vrije
  licentie, de naam van de fotograaf komt vanzelf in de beschrijving). Kies een artikel met een sprekende foto: een plek, een
  gebouw, een biljet, een ding ("Burj Khalifa", "Bugatti Veyron", "Golden Temple"), geen abstract begrip of munt-artikel
  (daar staat vaak een grafiek). Gaat het weetje over een vlag, gebruik dan `image: {"flag": "np"}` (onze eigen vlag).
- **Headline = het eerste weetje** ("Indonesia has *real dragons*"), met `cover.badge: "ALL TRUE"`. Niet "... sounds fake".
- **Opbouw**: het sterkste weetje eerst (dat is de hook), dan nog 2 tot 4, het laatste is het gekste. Per weetje 1 zin van max.
  12 woorden, plus de clou in `big` (max. 34 tekens, één *geel* woord). Geen inleiding, geen "Did you know".
- **Eén land per video, en het land met vlag vooraan in de titel** (verplicht vanaf ep046). De eerste weetjes-video ("Money facts
  that sound fake" met 4 vlaggen, ep043) haalde 82 views in 5 uur, terwijl elke video met India, Pakistan of Indonesia in de
  titel rond 1.000 haalt. Mensen klikken op hun eigen land. Kies alleen weetjes uit `data/facts.json` met dat `country`
  (minstens 3). Max. 4 weetjes (12 tot 18 s): korter betekent dat meer mensen tot het einde kijken en hem opnieuw zien.
- Gebruik een weetje niet twee keer binnen 14 dagen (kijk naar de vorige `facts`-afleveringen).
- Thema's die werken: "Things that are only normal in Japan", "Sounds fake but it's true: money edition", "Countries that broke
  the rules", "Pakistan 🇵🇰 facts that sound fake", "India 🇮🇳 records the world doesn't know". Altijd een land of geld erin.
- Slot: een vraag die mensen laat reageren ("Which one did you know? Comment the number.").

## Landen als personages: format `chat` (naslag, niet meer in het dagelijkse schema)

Countryballs: landen als ballen met hun vlag die ruziën en elkaar aftroeven, op een kaart van hun streek (grote kanalen halen
10 tot 70 mln views met 13 tot 35 s). Velden: `cast` = [{id, flag, name, voice (Kokoro, bv. bm_george, am_puck), speed ~1.27}],
`gap: 0.02`, elk segment `scene: "chat"` met `who`, `mood` (spreker) en `react` (de ander): neutral/happy/angry/smug/shocked/sad.
Max. 12 woorden per beurt (één tekstballon). `big` = het cijfer dat bovenaan inslaat op `at`; `prop` (football, lunch, stadium,
trophy, cricket, coin) vliegt rond bij de clou; één `twist`. Schrijf getallen in `text` uit zoals ze gezegd worden en zet de korte
schrijfwijze in `bubble` ("Cute. My cricket stadium seats 132,000."). Elk cijfer met `source`. Hook = een plagerige uitdaging van
de rivaal ("India, that football you kick? Probably made by me."), slot = "Comment who won." Voorbeelden: `episodes/ep078.json` (India vs China) en `lab/ep_chat_inpk.json`.

Zo schrijf je hem elke dag (slot 17:30):
- **Duo's** die elkaar plagen, afwisselen: India-Pakistan, India-China, India-Bangladesh, Pakistan-Bangladesh, Indonesia-Malaysia,
  Indonesia-Philippines, Brazil-Argentina, Japan-Korea, USA-Canada, UK-France. Max. één keer per week hetzelfde duo. India speelt
  minstens drie keer per week mee. Liggen de landen ver uit elkaar (India-Japan), zet dan `"backdrop": "sky"`, anders wordt de kaart te klein.
- **Opbouw** van 6 tot 8 beurten, 18 tot 25 s: (1) plagerige aanval met een verrassend feit, (2) verbaasde reactie, (3) bevestiging
  met detail, (4) tegenaanval met een groter feit, (5) korte grap of toegeven, (6) `twist`: het grootste feit, (7) laatste woord +
  "Comment who won." Drie echte feiten, elk met `source` en een `check` die je met WebFetch op Wikipedia nakijkt. Zet in `check` alleen korte stukjes (1 of 2 woorden) die letterlijk in één zin van het artikel staan ("most populous", niet "most populous country"): vindt de render ze niet, dan wordt de video niet gemaakt (ep078, 2026-12-07).
- **Een echt gesprek** (Arno 2026-12-07: "geen echt deftig gesprek"): elke beurt reageert op de vorige, zoals mensen praten.
  Begin beurten met een reactie ("Wait, what?", "Okay. But...", "Ugh.", "Oh, and..."), gebruik samentrekkingen (I'm, don't, it's),
  spreek de ander aan ("Hey India."), en vergelijk met iets dat iedereen kent ("taller than the Eiffel Tower"). Geen opsommingen.
- **De slotvraag is een eigen beurt** (laatste segment, max. 10 woorden, met `?` en `comment`): "So who won? India or China? Comment
  below!", met `big: "Who *won*?"`. De beurt ervoor is de laatste grap of het toegeven van de verliezer. validate.py controleert dit.
- Stem: Chatterbox neemt de klankkleur van de Kokoro-stem in `voice` over en speelt de emotie uit `mood`; `speed` doet dan niets.
  Zet `gap` op 0.1 (natuurlijke beurtwissel).
- **Humor** zit in de toon (opscheppen, beledigd zijn, "Cute.", "Okay. That one hurts."), nooit in spot met religie, politiek, oorlog,
  armoede of mensen. Grappig = trots en kinderachtig, niet gemeen.
- **Stemmen** (Kokoro, Engels): mannelijk `am_puck`, `am_michael`, `am_adam`, `am_eric`, `am_liam`, `bm_george`, `bm_lewis`, `bm_daniel`,
  `bm_fable`; vrouwelijk `af_bella`, `af_nicole`, `bf_emma`, `bf_isabella`. Twee personages nooit dezelfde stem; speed 1.25 tot 1.3.
- Titel: "India 🇮🇳 vs Pakistan 🇵🇰: the bragging battle" (wissel: "...: who flexes harder?", "...: the roast"). `hook_type`: `challenge`.

## Verhalen met echte foto's: format `tale` (sinds 2026-12-07 niet meer in het vaste schema; mag om 07:30 als er geen sterk weetje is) (sinds 2026-12-04, Arno: "een goed verhaal en vooral een heel goed begin")

Alles blijft rond 1.000 views hangen. Lijstjes en duels zijn snel uitgekeken; een **verhaal** houdt mensen vast tot het einde,
en een verhaal met een wending wordt gedeeld. De virale geografie-Shorts van nu zijn verhalen over een vreemd land of een
raar feit: "Why is Norway so rich?", "Why does Bangladesh have land inside India?", vervlogen grenzen (FYPNow, Vexub, 2026),
vaak van kanalen met minder dan 25.000 abonnees.

**Opbouw (20 tot 40 s, 5 tot 9 foto's, elke 3 tot 5 s een nieuw beeld):**
1. **Koude opening (0 tot 2 s):** het straffste moment van het verhaal, niet het begin. "This tiny island was once among the
   richest on Earth." Headline = dezelfde clou ("Once the *richest* on Earth"), `cover.badge: "TRUE STORY"`.
2. **De vraag (2 tot 6 s):** waarom of hoe? Eén zin. "Its secret was right under their feet."
3. **Twee tot vier stappen**, elk één korte zin met één beeld en een `big` van 1 tot 4 woorden ("Dig. Sell. *Repeat.*").
4. **De wending** op ongeveer twee derde (`props.twist: true`: aanzwellend geluid en een klap): iets dat niemand verwacht.
   "And the strangest part? Today Nauru has the most overweight people in the world."
5. **Slot dat terugloopt:** de laatste zin loopt over in de eerste ("All because this tiny island…" → "This tiny island was once…"),
   met als `big` een vraag die een kant laat kiezen ("Would *you* have saved it?").

**Regels:**
- `format: "tale"`, `mood: "tense"` (spannende muziek), alle scenes `photo` (eventueel een `outro` op het einde).
- **Elk getal en elke straffe bewering heeft `source`** (minstens 2): de render zoekt de zin op Wikipedia en stopt als hij er niet
  staat. Verzin niets, ook geen kleine details. Zoek eerst in het artikel welke zinnen er echt staan.
- Foto per stap: een Wikipedia-artikel met een sprekende hoofdfoto (plek, gebouw, ding). Dezelfde foto twee keer mag op het einde
  (dat maakt de lus af).
- Geen politiek, religie, oorlog of rampen met doden.
- **Onderwerpen die werken:** opkomst en val (Nauru, Venezuela, Detroit), "hoe kan dit bestaan" (Dubai uit de woestijn, de
  dabbawala's van Mumbai: 200.000 lunches per dag door mensen die vaak niet kunnen lezen), rare grenzen en enclaves, een land dat
  iets kleins slim deed (Singapore, Iceland zonder leger). India- en Indonesië-verhalen eerst: dat is ons publiek.
- Titel: land + vlag + de belofte van het verhaal: "Nauru 🇳🇷: the richest island that ate itself".

## Nagebootst van de allerbeste Shorts (ontleding 2026-11-23)

We haalden de 400 best bekeken Shorts van het laatste jaar op, in onze niche en erbuiten, en bekeken er 35 beeld per beeld
(samen ruim 1,4 miljard views, vaak van kanalen met maar 2.000 tot 60.000 abonnees). Wat ze bijna allemaal doen:

1. **Eén beeld, één feit, heel kort.** "Bangladesh has more people than Russia" (7 s, 3,1 mln views, kanaal van 24k), "Countries
   richer and poorer than India" (7 s, 3,5 mln), "Most World Cups" (11 s, 13 mln bij 7k abonnees), "Cost per tank shot" (10 s,
   3,7 mln bij 2k). Het antwoord staat er bijna meteen; mensen kijken twee keer om alles te lezen, dus meer dan 100% kijktijd.
   **Maak daarom om de andere dag een korte lus** (`worldsplit` of een `truesize` van 8 tot 15 s) in slot 07:30, in plaats van de facts-video. Stand 2026-12-07: ep069 "Pakistan 🇵🇰 is bigger than these 6 countries combined" (truesize) is met 2.041 views ons record; de hookregels van ep058 gaven geen winst (mediaan 967 views, 36% blijvers tegen 1.022 en 42% ervoor).
2. **Kaarten gevuld met vlaggen, op ware grootte.** "How big is Brazil" (Europese landen op Brazilië), "Moon vs countries",
   "Russia compared to Bangladesh": format `truesize`. Kies een groot land met een trots publiek (India, Brazil, Indonesia, Pakistan,
   Nigeria, USA, Australia) en leg er bekende kleinere landen op, van groot naar klein. Controleer met `AG.LND.TOTL.K2` dat wat je
   zegt klopt ("India is bigger than these five combined" alleen als de som van de vijf echt kleiner is).
3. **Escalatie.** Elk volgend item is groter of verrassender: "≈350 ants tall → the Sun → the universe", "$1 → $1 quadrillion",
   "GOOD GDP → GREAT GDP → GODLY GDP". Het laatste item is de klap ("And Italy STILL fits.").
4. **Een vaste kop bovenaan die zegt wat je ziet** ("SABSE SASTA COUNTRY", "COUNTRIES RICHER & POORER THAN INDIA"). Dat is onze
   `headline`: maak hem beschrijvend en kort, niet vaag.
5. **Prijs onthullen.** "How much does one tank shot cost?", "1 kg gold price in different countries", "Kurkure price in other
   countries", "Rs 43,000 jeans": een ding dat iedereen kent + een prijs per land. Past in "Your money there".
6. **Lokale munt en taal.** De grootste India-hits tonen bedragen in ₹ (lakh, crore) en hebben Hindi-tekst. Bij een India-video
   over geld: zeg het bedrag ook in rupees (koers `PA.NUS.FCRF`, schrijf "four lakh rupees", label met prefix "₹" en suffix
   " lakh" of " crore"), en vul altijd `localizations.hi` in.
7. **Rivaliteit + reactie.** India vs Pakistan/China blijft de sterkste motor (24 tot 54 mln views). Eindig met een kant kiezen.

## De vier harde regels

1. **De kijker staat centraal.** Kies iets wat een 18-35-jarige in de VS of Europa zelf voelt: lonen, prijzen, huur,
   werk, reizen, wat je geld waard is, wie rijker is. Geen droge begrotingscijfers ("% of GDP") tenzij je ze vertaalt
   naar iets tastbaars (dollars per persoon, aantal Big Macs, uren werk).
2. **Bekende landen.** Minstens de helft van de landen in beeld komt uit deze lijst, en de VS zit er bijna altijd bij
   als ijkpunt: USA, UK, Canada, Australia, Germany, France, Italy, Spain, Netherlands, Ireland, Switzerland, Sweden,
   Norway, Poland, Japan, South Korea, China, India, Brazil, Mexico, Turkey, Russia, Saudi Arabia, UAE, South Africa,
   Nigeria, Egypt, Argentina, Indonesia, Philippines. Een onbekend land mag alleen als verrassing tussen bekende.
3. **Kort.** 10 tot 25 seconden, dus ca. 30 tot 65 gesproken woorden. Elke zin die geen nieuw beeld oplevert, gaat eruit.
4. **Afwisseling.** Het `format` mag niet hetzelfde zijn als dat van de vorige twee afleveringen (validate.py weigert het).
   Wissel ook de invalshoek: niet drie keer na elkaar "wie is rijker".

## Het einde loopt terug naar het begin (verplicht)

Shorts spelen vanzelf opnieuw af. De `outro` is daarom **één korte vraag (max. 8 woorden) die ook als aanloop naar
de eerste zin werkt**, zodat kijkers een tweede keer kijken zonder het te merken. Voorbeeld: eerste zin
"This country's money is almost worthless.", outro "Would your salary survive there?", en dan start de video opnieuw.
Zeg nooit "Follow for more": dat is het sein om weg te vegen. De vraag dient ook als reactie onder de video.

**Oproep voor het landenspel (gevraagd door Arno, 30 december 2026).** Na de `outro` plakt `scripts/oproep.py` bij elke Short zelf een kaart van
2,9 seconden met de zin "Play the free country game! Link in bio." Schrijf die oproep dus **nooit** in de aflevering: de `outro` blijft de korte vraag.
Niet bij `fit`, want die test moet gelijk blijven, en niet bij lange video's. Aan of uit: `config/oproep.json`.

## De hook (eerste 2 seconden beslissen alles)

**Stand 2026-11-30 (onderzoek + eigen cijfers):** wie blijft, kijkt goed: gemiddeld 75 tot 140% van de video. Maar maar 30 tot 48%
blijft na de eerste seconde ("viewed vs swiped away"), en YouTube toont een Short pas aan meer mensen dan de testgroep van ~1.000
vanaf ongeveer **70% blijvers** (80%+ = viraal; bronnen: 1of10, Joyspace, Paddy Galloway via Virvid). Al onze winst zit dus in de
eerste seconde, niet in de rest van de video. Daarom:

1. **De headline is de clou zelf, geen etiket.** Niet "Indonesia sounds fake" of "3 rounds, real data", wel het straffste feit in
   3 tot 6 woorden met een getal of een schokwoord: "Indonesia has *real dragons*", "India: *132,000* seats", "*$1* = 3,300 rupees".
   Het etiket mag in `cover.badge` ("ALL TRUE", "PART 2").
2. **Beeld, tekst en stem zeggen in de eerste seconde hetzelfde.** De eerste zin herhaalt de headline in max. 8 woorden en
   begint op 0,0 s. Verboden openers: "Did you know", "Here are", "Today", "Let's", "In this video", "Welcome", "Have you ever".
3. **Een echt beeld wint van een vlag.** Een `facts`-video begint met de straffste foto (die staat nu schermvullend op frame 0).
4. **Zin 2 opent een lus**: "And number four is even crazier." / "But round three flips it." Zo blijft wie gebleven is tot het einde.
5. **Simpele woorden**, zodat een kind van 10 het snapt: "richer", "more money", "bigger army", niet "GDP", "PPP" of "per capita"
   in de hook (in de titel mag het erachter).
6. **Schrijf vijf hooks en kies er één** met deze vragen: staat er een getal of schokwoord in? Gaat het over het land van de kijker?
   Is het onder 8 woorden? Zou de helft "no way" zeggen? Zet de vier andere niet in de video.

- Spreek de kijker aan of zet hem voor een keuze: "Japan or Spain. Who is richer?", "Twenty dollars. How many Big Macs?",
  "In 1990, China was smaller than Italy."
- Vanaf frame 1 staat er iets groots in beeld (twee vlaggen, een getal, een icoon). Nooit een inleiding.
- Eerste zin maximaal 10 woorden. Schrijf drie hooks en kies de sterkste.
- Het **antwoord of de clou zit in de eerste 3 seconden in beeld of belofte**: de kijker weet meteen waar hij op wacht
  ("Who wins in 3 rounds?"), en elke 2 tot 3 seconden verandert er iets (nieuw getal, vlag, balk, geluid).
- Sterk contrast werkt het best: een land dat iedereen arm denkt dat wint, een groot land dat verliest, een getal dat 10 keer
  groter is dan je denkt. Alleen met echte cijfers.
- De titel belooft hetzelfde als de hook en noemt een bekend land ("Japan or Spain: who is richer per person?").
  Geen verzonnen beweringen zoals "99% gets this wrong".

## Formats (kies er één per aflevering, veld `format`)

| format | Wat het is | Opbouw |
|---|---|---|
| `quiz` | Raadspel: twee landen, timer, onthulling. 2 of 3 rondes. Kijkers spelen mee en zetten hun score in de reacties. | `quiz` (vraag + `pause`) → `quiz` (`reveal`) → ... → `outro` ("How many did you get?") |
| `race` | Balkenrace door de tijd: landen halen elkaar in terwijl het jaartal oploopt. | `hook` → 2 tot 4 × `race` → evt. `bignumber` → `outro` |
| `story` | Eén verrassend feit, tastbaar gemaakt met pictogrammen, een vergelijking of een lijn. | `grid` of `hook` → `grid` / `versus` / `line` / `bignumber` → `outro` |
| `countdown` | Top 3 (liefst) of top 5 aftelling. Alleen met bekende landen en een nummer 1 dat verrast. | `hook` → `rank` 3, 2, 1 → evt. 1 wending → `outro` |

| `truefalse` | Waar of niet waar: een stelling, timer, stempel TRUE/FALSE met het echte cijfer. 1 tot 3 stellingen. | `truefalse` (stelling + `pause`) → `truefalse` (`reveal`) → ... → `outro` |
| `choice` | Meerkeuzevraag A/B/C met timer ("How much is a Big Mac in Switzerland?"). 1 of 2 vragen. | `choice` (vraag + `pause`) → `choice` (`reveal`) → `outro` |
| `clues` | Raad het land: 3 aanwijzingen slaan in, timer, de vlag draait om. | 3 × `clues` (clue) → `clues` (`reveal`) → `outro` |
| `thennow` | Toen en nu: twee zuilen, de tweede groeit en toont het verschil ("14.5x"). 1 tot 3 paren. | `thennow` → `thennow` (`reveal`) → `outro` |
| `dots` | 100 bolletjes: "als de wereld 100 dollar / 100 mensen was". | 3 tot 5 × `dots` → `outro` |
| `podium` | Brons, zilver, goud stijgen op met vlag en getal. | 3 × `podium` (place 3, 2, 1) → `outro` |
| `battle` | Duel tussen twee bekende landen over 3 of 4 cijfers, met scorebord. | 3 of 4 × `battle` → `outro` |
| `ticker` | Live tellers die echt meelopen: "since you started watching, America earned...". | 2 of 3 × `ticker` → `outro` |
| `receipt` | Kassabon op wit papier: regels worden geprint, eventueel een totaal. | 3 tot 5 × `receipt` → `outro` |
| `bubbles` | Bellen waarvan de oppervlakte het getal is; ze ploppen een voor een op. | 3 of 4 × `bubbles` → `outro` |
| `truesize` | Landen op ware grootte, gevuld met hun vlag, vallen een voor een op een groot land. | 1 × `truesize` met `base`, 2 tot 7 × met `item` → `outro` (8 tot 20 s) |
| `worldsplit` | De hele wereld kleurt in twee kleuren rond één land. Eén beeld, één feit, een lus van 5 tot 12 s. | 1 × `worldsplit` → `outro` |
| `facts` | "Sounds fake but true": 3 tot 5 verrassende, echte weetjes, elk met een echte foto schermvullend en de clou in reuzenletters. | 3 tot 5 × `photo` → `outro` (15 tot 25 s) |

Er zijn dus **14 formats**. Gebruik ze allemaal: kijk in `episodes/` welke formats de laatste 10 afleveringen hadden en kies er een
dat past bij de reeks die je kiest (zie "De drie reeksen"), en nooit hetzelfde als de vorige aflevering.
Bedenk gerust een nieuwe invalshoek binnen een format. Creativiteit mag, zolang elk getal uit `data/` komt.

Regels voor de tekst:
- **Stem:** korte, volledige zinnen die op een punt eindigen. Geen dubbelpunten of komma-opsommingen (de stem gaat dan omhoog).
  Alleen een echte vraag eindigt op "?".
- **Zeg de landnaam letterlijk zoals in `label`**: het beeld slaat in op dat woord. Gewone Engelse namen ("Turkey", niet "Turkiye").
- **Eerlijk:** bij een quiz moet het antwoord ondubbelzinnig uit de data volgen. Is het verschil kleiner dan 1%, zeg dat erbij ("by just twenty-seven dollars").
  Geef waar het kan in vijf woorden de reden ("Big tech books its profits there.").
- **Outro:** één korte vraag die reacties uitlokt (zie hierboven). Ze komt groot in beeld met "Comment your answer". Nooit "Follow for more".
- **Wereldkaart** (`"map": true` in het eerste rank-segment): alleen bij een countdown met landen op verschillende continenten.

## Muziek

Er zijn vier muziekjes (`public/sfx/bed1.mp3` tot `bed4.mp3`); het nummer van de aflevering kiest er vanzelf een, zodat ze afwisselen.
Wil je er zelf een kiezen, zet dan `"music": 1` (rustig, 110 bpm), `2` (vrolijk, 124 bpm), `3` (traag en zwaar, 92 bpm, past bij
raadsels en geldcrashes) of `4` (snel en gespannen, 128 bpm, past bij duels) in de aflevering.

## Uploadtekst (voor zoveel mogelijk bereik)

Vul in elke episode ook in:
- `title`: max. 70 tekens, bekend land of vraag + nieuwsgierigheid, geen leugen.
- `topic`: 2-4 woorden voor de kop bovenaan de video ("Who is richer?").
- `description`: 1-2 zinnen: de vraag aan de kijker + dat het echte data is.
- `hashtags`: 4 stuks, eerst het onderwerp, dan #money, #economy en één specifieke (#quiz, #top3, #dataviz). `#shorts` komt er automatisch bij.
- `tags`: 6-10 zoekwoorden die mensen echt intypen, met de landnamen.

## Wat een goede video is (feedback van Arno)

- **Snel tempo**: korte zinnen (max. ca. 12 woorden), elk segment toont iets nieuws.
- **Nooit een leeg scherm**: elke scene heeft vanaf het begin iets in beeld.
- **Echte inhoud, geen slop**: elk getal uit `data/`, met bron, en een verrassing op het einde.
- **Visueel sterk**: vlaggen bij elk land, één scene-type per idee, niet meer dan 3 verschillende scenes per video.

## Formaat van een episode

```json
{
 "id": "ep002",
 "title": "Korte, klikbare titel (max. 70 tekens)",
 "topic": "Highest inflation 2025",
 "description": "Which country has the fastest rising prices? Number one will surprise you.",
 "tags": ["highest inflation", "cost of living"],
 "source": "World Bank, GDP per capita (2024), data.worldbank.org",
 "voice": "af_heart",
 "hashtags": ["money", "economy", "dataviz"],
 "format": "quiz",
 "slot": "14:30",
 "hook_type": "question",
 "segments": [ { "scene": "...", "text": "Wat de stem zegt.", "props": { } } ]
}
```

Regels voor `text`: getallen voluit schrijven zoals je ze uitspreekt ("nine dollars", "sixty-two percent", "two thirty-eight"); jaartallen mogen als cijfers. Interpunctie bepaalt de captions (een leesteken sluit een caption-blok af).

### Scenes

**quiz** (raadspel): een ronde = een vraag-segment + een reveal-segment. Het eerste segment bevat `format`.
`pause` is de denktijd in seconden (1.2 tot 2.5): de timer tikt af, daarna licht de winnaar groen op en tellen de getallen op.
Winnaar = hoogste `value` (of laagste met `"pick": "lower"`).
```json
{"scene":"quiz","text":"Three rounds. Which country is richer per person? Japan or Spain?","props":{"question":"Who is richer per person?","format":{"prefix":"$"},"options":[{"label":"Japan","flag":"jp","value":35951},{"label":"Spain","flag":"es","value":38627}],"pause":1.6}}
{"scene":"quiz","text":"Spain. By almost three thousand dollars.","props":{"reveal":true}}
{"scene":"quiz","text":"Round two. China or Mexico?","props":{"question":"Who is richer per person?","options":[{"label":"China","flag":"cn","value":13862},{"label":"Mexico","flag":"mx","value":13889}],"pause":1.6}}
{"scene":"quiz","text":"Mexico. By just twenty-seven dollars.","props":{"reveal":true}}
```
Begin het reveal-segment met de naam van de winnaar. Bewaar de grootste verrassing voor de laatste ronde.

**race** (balkenrace): het eerste segment bevat alle data; `years` en per land evenveel `values` (haal ze met Python uit `data/`, alle jaren).
`show` = aantal zichtbare balken (5 of 6), `focus` = het land waar het verhaal om draait (groen). Elk segment kan `to` krijgen:
het jaar waarop de race staat als die zin gedaan is, zodat stem en beeld gelijk lopen. Het laatste segment eindigt op het laatste jaar.
```json
{"scene":"race","text":"Japan is number two. China is not even on the board.","props":{"title":"Biggest economies","format":{"prefix":"$","suffix":"T","decimals":1},"years":[1990,1991],"focus":"China","show":6,"to":1998,"items":[{"label":"United States","flag":"us","values":[5.963,6.158]}]}}
{"scene":"race","text":"In 2010, it passes Japan.","props":{"to":2010}}
```

**grid** (pictogram, "zoveel krijg je voor..."): per segment een rij icoontjes die een voor een inploppen op het woord `at`. 2 tot 4 rijen,
`count` is een geheel getal van 1 tot 36. Iconen: `burger`, `coin`, `house`, `clock`, `globe`.
```json
{"scene":"grid","text":"Twenty dollars. In Switzerland, that buys you two Big Macs.","props":{"title":"What $20 buys in Big Macs","icon":"burger","row":{"label":"Switzerland","flag":"ch","count":2},"at":"two"}}
{"scene":"grid","text":"In America, you get three.","props":{"row":{"label":"United States","flag":"us","count":3},"at":"three"}}
```

**truefalse**: stelling (max. 70 tekens) met `answer` (true/false), `fact` (het echte cijfer, kort) en `pause`; daarna een reveal-segment dat begint met "True." of "False.".
```json
{"scene":"truefalse","text":"True or false? A Big Mac costs more in Mexico than in America.","props":{"statement":"A Big Mac costs more in Mexico than in America","answer":true,"fact":"Mexico $6.27 · USA $6.22","flag":"mx","pause":1.6}}
{"scene":"truefalse","text":"True. By five cents.","props":{"reveal":true}}
```

**choice**: `options` = 3 korte teksten, `answer` = index (0, 1 of 2), optioneel `flag` en `fact`. Lees de drie opties voor in de vraag.
```json
{"scene":"choice","text":"How much does one Big Mac cost in Switzerland? Five, seven or nine dollars?","props":{"question":"One Big Mac in Switzerland?","options":["$5","$7","$9"],"answer":2,"flag":"ch","fact":"$9.04. In the US it's $6.22","pause":1.8}}
{"scene":"choice","text":"Nine dollars. The most expensive Big Mac on Earth.","props":{"reveal":true}}
```

**clues**: elke aanwijzing is een segment met `clue` {label, value als tekst}; de laatste aanwijzing krijgt `pause`. Kies een bekend land en ga van vaag naar duidelijk.
```json
{"scene":"clues","text":"Guess the country. It has a hundred twenty-three million people.","props":{"title":"Guess the country","clue":{"label":"Population","value":"123 million"},"at":"hundred"}}
{"scene":"clues","text":"And a Big Mac costs just three dollars.","props":{"clue":{"label":"Big Mac","value":"$3.08"},"at":"three","pause":1.8}}
{"scene":"clues","text":"It's Japan.","props":{"reveal":true,"label":"Japan","flag":"jp"}}
```

**thennow**: `then` en `now` elk {year, value}; het verschil-etiket wordt zelf berekend. `"good": false` kleurt een stijging rood (bv. prijzen), `true` groen.
```json
{"scene":"thennow","text":"In 2015, one dollar got you under three Turkish lira. Guess what it gets you now.","props":{"label":"$1 in Turkish lira","flag":"tr","then":{"year":2015,"value":2.72},"now":{"year":2025,"value":39.45},"format":{"decimals":1},"good":false}}
{"scene":"thennow","text":"Thirty-nine. The lira lost over ninety percent of its value.","props":{"reveal":true}}
```

**dots**: eerste segment bevat `title` en alle `parts` (counts samen precies 100, reken af met Python en zet de rest in "Everyone else"); elk segment kleurt één `part` in op het woord `at`.
```json
{"scene":"dots","text":"Imagine the whole world economy is one hundred dollars. America holds twenty-six of them.","props":{"title":"The world economy as $100","parts":[{"label":"USA","count":26,"flag":"us"},{"label":"China","count":17,"flag":"cn"},{"label":"Everyone else","count":57}],"part":"USA","at":"twenty"}}
{"scene":"dots","text":"China has seventeen.","props":{"part":"China","at":"seventeen"}}
```

**podium**: drie segmenten met `place` 3, 2, 1; het eerste bevat `title` en `format`. Zeg de landnaam letterlijk.
```json
{"scene":"podium","text":"Where is the most expensive Big Mac on Earth? Bronze goes to Norway. Eight dollars.","props":{"title":"Most expensive Big Mac","format":{"prefix":"$","decimals":2},"place":3,"label":"Norway","flag":"no","value":8.05}}
```

**battle**: eerste segment bevat `a` en `b` (label, flag); elk segment een `stat` {label, a, b, format, optioneel "pick":"lower" als lager wint}. Zeg de winnaar op het woord `at`.
```json
{"scene":"battle","text":"America against China. Four rounds. Size of the economy? America wins.","props":{"a":{"label":"USA","flag":"us"},"b":{"label":"China","flag":"cn"},"stat":{"label":"Economy","a":30.8,"b":19.5,"format":{"prefix":"$","suffix":"T","decimals":1}},"at":"America"}}
```

**ticker**: elke `item` heeft `perSecond` (jaarcijfer gedeeld door 31,557,600); de teller loopt echt mee met de video. Begin de video met deze scene.
```json
{"scene":"ticker","text":"Since this video started, America's economy made this much money.","props":{"title":"Since you started watching","format":{"prefix":"$"},"item":{"label":"America earned","flag":"us","perSecond":975033},"at":"America"}}
```

**receipt**: eerste segment `title` en `format`; elk segment een `line` {label, value, flag} of op het einde een `total` {label, value} (alleen als optellen zin heeft).
```json
{"scene":"receipt","text":"Same burger, four countries. In India it costs two forty-five.","props":{"title":"One Big Mac, please","format":{"prefix":"$","decimals":2},"line":{"label":"India","value":2.45,"flag":"in"},"at":"India"}}
```

**photo** (format `facts`): elk segment is één weetje met een schermvullende foto.
`image` {wiki} of {file}, `big` (de clou), optioneel `kicker` (land of thema, klein bovenaan), `flag`, `num` (rangnummer
bij een aftelling), `at` (woord waarop `big` inslaat) en `source` {wiki, check}.
```json
{"scene":"photo","text":"Zimbabwe printed a one hundred trillion dollar note.","props":{"image":{"wiki":"Zimbabwean dollar"},"kicker":"Zimbabwe","flag":"zw","big":"*100 TRILLION* dollars","at":"hundred","source":{"wiki":"Zimbabwean dollar","check":["100 trillion"]}}}
```

**truesize**: eerste segment `title` en `base` {flag, label} (het grote land); daarna elk segment één `item` {flag, label}
met `at` = het woord waarop het land valt. Leg landen van groot naar klein, 3 tot 6 stuks. De kaart toont ware grootte
(vlakketrouwe projectie), dus beweer alleen wat ook in `AG.LND.TOTL.K2` klopt.
```json
{"scene":"truesize","text":"India is huge. Watch this.","props":{"title":"True size: India","base":{"flag":"in","label":"India"}}},
{"scene":"truesize","text":"France.","props":{"item":{"flag":"fr","label":"France"},"at":"france"}}
```

**worldsplit**: één segment met `title`, `ref` {flag, label}, `legend` {above, below} en de lijsten `above` en `below` uit
`python3 scripts/make_split.py <land> <indicator> [jaar]` (plak de JSON-uitvoer). `at` = het woord waarop de kleuren verschijnen.
Zeg het getal hardop ("Only five countries have a bigger economy than India."). Dan meteen de `outro`.
```json
{"scene":"worldsplit","text":"Only five countries have a bigger economy than India.","props":{"title":"Bigger economy than India?","ref":{"flag":"in","label":"India"},"legend":{"above":"Bigger than India","below":"Smaller than India"},"above":["cn","de","gb","jp","us"],"below":["..."],"at":"five"}}
```

**bubbles**: eerste segment `title` en `format`; elk segment een `item` {label, flag, value}. Begin met de grootste. Werkt het best als de grootste minstens 3 keer de kleinste is.
```json
{"scene":"bubbles","text":"This is America's economy. Thirty-one trillion dollars.","props":{"title":"Size of the economy","format":{"prefix":"$","suffix":"T","decimals":1},"item":{"label":"USA","flag":"us","value":30.8},"at":"America"}}
```

**rank** (de aftelling, 3 of 5 opeenvolgende segmenten): eerste segment bevat `title` en `format`; elk segment `rank`, `label`, `value`, `flag`.
```json
{"scene":"rank","text":"Number three is Germany. Sixty thousand dollars.","props":{"title":"Richest big countries, 2025","format":{"prefix":"$"},"rank":3,"label":"Germany","value":60496,"flag":"de"}}
```

**hook** (opening van race, countdown en vaak story): de claim staat er vanaf frame 1.
```json
{"scene":"hook","text":"Indians working abroad sent home a hundred fifty-one billion dollars. In one year.","props":{"kicker":"Sent home by Indians abroad","big":150.7,"format":{"prefix":"$","suffix":"B","decimals":1},"sub":"in one year","flag":"in"}}
```
`flag` is een landcode van 2 letters (zie `data/flags.json`); zonder land gebruik je `icon`.

**Vlaggen**: geef elk land in `items` (bars) en `item` (versus) een `flag`-code. Vlaggen maken de video veel herkenbaarder.

Opeenvolgende segmenten met dezelfde scene `versus`, `bars` of `line` worden één doorlopende scene.

**versus** (vergelijking van 2 of 3 dingen die na elkaar inslaan): eerste segment met `icon` (`burger`, `globe`, `house`, `clock`, `coin`) of een korte `headline`; elk segment kan een kaart toevoegen die inslaat op het woord in `at`.
```json
{"scene":"versus","text":"This exact burger costs nine dollars in Switzerland.","props":{"icon":"burger","format":{"prefix":"$","decimals":2},"item":{"label":"Switzerland","value":9.04},"at":"nine"}}
```

**bars** (ranglijst, 4 tot 12 balken, gesorteerd): eerste segment bevat de data, volgende segmenten zetten balken in de kijker met `highlight` (labels exact zoals in `items`).
```json
{"scene":"bars","text":"Here's what one Big Mac costs around the world.","props":{"title":"One Big Mac, in US dollars","subtitle":"July 2026","format":{"prefix":"$","decimals":2},"items":[{"label":"Indonesia","value":2.38,"flag":"id"}]}}
{"scene":"bars","text":"Indonesia is the cheapest.","props":{"highlight":["Indonesia"]}}
```

**bignumber**: één groot getal dat inslaat op `at`, met een bijschrift en optioneel twee vergelijkingsbalken.
```json
{"scene":"bignumber","text":"That's almost four times more.","props":{"value":3.8,"format":{"suffix":"x","decimals":1},"caption":"the price, same burger","at":"four","compare":{"format":{"prefix":"$","decimals":2},"items":[{"label":"Indonesia","value":2.38},{"label":"Switzerland","value":9.04}]}}}
```

**line** (verloop in de tijd, minstens 5 punten): `series` is een lijst `[jaar, waarde]`; `badge` is de conclusie.
```json
{"scene":"line","text":"And the price nearly tripled since 2000.","props":{"title":"Big Mac price in the US","subtitle":"2000 to 2026","format":{"prefix":"$","decimals":2},"series":[[2000,2.24],[2026,6.22]],"badge":"2.8x since 2000"}}
```

**outro**: `{"scene":"outro","text":"How many did you get?","props":{}}`

`format` velden: `prefix`, `suffix`, `decimals`. Grote bedragen liever omrekenen naar duizenden of miljarden met een duidelijke suffix (bv. `{"prefix":"$","suffix":"k"}`).

## Onderwerpideeën (herkenbaar, bekende landen)

- Quiz: wie is rijker per persoon / waar is het leven duurder (Big Mac) / waar leven mensen langer / wie heeft meer inwoners
- Quiz "hoger of lager dan Amerika": werkloosheid, inflatie, levensverwachting, internetgebruik
- Story: wat 20 dollar aan Big Macs koopt per land; hoeveel een dollar waard is in lira, yen of peso, toen en nu
- Story: je loon reikt hier dubbel zo ver (GDP per persoon gewoon vs PPP)
- Story: prijzen in jouw land sinds 2000 of 2020 (consumentenprijsindex, lijn)
- Race: grootste economieën, rijkste landen per persoon, grootste bevolking (India haalt China in), meeste toeristen
- Countdown top 3: duurste Big Mac, hoogste jeugdwerkloosheid in Europa, oudste bevolking, minste kinderen per vrouw
- Kijk in `data/catalog.json`: daar staan ook geboortes per vrouw, 65-plussers, toerisme, beurswaarde, rente, moorden, stroomverbruik (zodra opgehaald)

## Skills

De officiële Remotion-skills staan in `.agents/skills/` (gekoppeld in `.claude/skills/`). Lees `remotion-best-practices` voordat je iets aan de scenes in `src/` verandert. Voor een gewone aflevering (alleen `episodes/epNNN.json`) zijn ze niet nodig.
