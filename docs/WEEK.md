# De weekbeurt: één keer per week de voorraad vullen

Sinds 29 december 2026 (keuze van Arno: zo weinig mogelijk Claude) doet Python het dagelijkse werk. Claude komt één keer per week, op zaterdag.

| wat | wie | wanneer |
|---|---|---|
| drie video's klaarzetten en de render starten | `scripts/dag.py` via `dag.yml` | elke ochtend, klaar voor 6:30 |
| slotvraag onder nieuwe video's | `scripts/comments.py vraag` via `comments.yml` | kort na elk slot |
| cijfers en lessen (`state/insights.md`) | `stats.yml` | twee keer per dag |
| antwoorden op reacties | Claude, `docs/COMMENTS.md` | twee keer per week |
| nieuwe ideeën en voorraad | Claude, dit bestand | zaterdag |

## Hoe de voorraad werkt

- `series/planning.json`: per dag en per uur één bestand uit `series/`. `dag.py` verplaatst het naar `episodes/`. Torens, remakes en verhalen krijgen dan
  vanzelf het volgende h-nummer; geef ze in de voorraad gewoon een eigen naam (`series/stack/s007.json`, `series/story/t001.json`, `series/remake/r004.json`).
  Zet `id` als eerste veld en vul het juiste `slot` in. Het veld `datum` komt er vanzelf bij.
- Staat er niets gepland, dan kiest Python zelf: 11:30 een vrije wereldbol of remake, 14:30 **een nieuwe toren die het zelf maakt**, 17:30 de volgende uit
  `series/fit/` (zondag eerst `series/story/`). Alleen 14:30 raakt dus nooit leeg.
- `python3 scripts/make_stack.py series/stack/s007.json --toren us --groep europa --afloop wel --zaad 3` maakt een toren met kloppende cijfers. Eigen keuze: `--landen de,fr,gb,...`.

## Werkwijze op zaterdag (kort houden)

1. Lees `state/insights.md`, `series/planning.json` en de uitvoer van `python3 scripts/dag.py --datum <morgen> --controle 9`. Lees uit `docs/BRAIN.md` **alleen** de
   secties van de formats die je deze week maakt. Lees geen oude afleveringen, behalve één voorbeeld per format.
2. Vul alles van morgen tot en met zondag over een week:
   - **14:30**: laat de meeste dagen leeg, Python maakt ze. Schrijf alleen 1 of 2 torens zelf als `insights.md` een duidelijke uitschieter toont (deel 2, andere hoek).
   - **11:30**: remakes van eigen hits en wereldbollen ("De derde video" en "De wereldbol" in BRAIN.md, met de beslisregel na 5 video's).
   - **17:30**: maandag tot zaterdag de reeks `fit`, zondag een verhaal `story3d`. Is de reeks op, beoordeel dan de test (BRAIN.md, "De reeks") en vul de dagen met het
     format dat in `insights.md` het best scoort. Nooit een dag leeg laten.
3. Wat goed werkt krijgt meer dagen, wat onder de helft van de mediaan blijft (minstens 5 video's, ouder dan 48 uur) krijgt er geen meer. Schrijf dat besluit in één regel
   onder "Besluiten" hieronder.
4. Draai de controle van stap 1 opnieuw tot er **geen FOUT** meer staat. Die speelt alle dagen na: cijfers, niet twee keer dezelfde toren binnen 4 dagen, nooit drie
   keer na elkaar dezelfde afloop.
5. Eén commit op main met alleen `series/` en `docs/WEEK.md`. Zet **nooit** zelf iets in `episodes/`: dat start meteen een render.

## Besluiten

- 29 december 2026: start met de voorraad tot en met 6 januari.
