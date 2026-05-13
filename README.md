# International PME Lead Scraper

Bot Python/Playwright pour trouver des petites entreprises internationales qui peuvent acheter une prestation de social media, design, IA, support client ou gestion de presence en ligne.

Le bot cible surtout les PME visibles sur Google Maps et Facebook : restaurants, bars, spas, salons, hotels, boutiques, agences locales, coachs, cliniques et salles de sport.

## Ce que le bot fait

- cherche des entreprises par pays, ville, zone et secteur
- extrait les fiches Google Maps avec nom, secteur, ville, note, avis, telephone, site web et URL Maps
- stocke les donnees dans SQLite local
- exporte les resultats en CSV
- garde un historique des recherches, erreurs et actions
- utilise Playwright avec profil navigateur persistant
- supporte proxy Bright Data si configure, ou navigation sans proxy
- reste configurable pour plusieurs marches : France, Belgique, Suisse, Luxembourg, Quebec, UAE, UK, USA, Cote d'Ivoire

## Cas d'usage

Ce projet sert a construire une liste de prospects pour proposer :

- gestion Instagram/Facebook
- visuels Canva
- reponses aux messages clients
- reponses aux avis Google
- calendrier de contenu
- optimisation de page Google Business Profile
- assistance digitale avec IA

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
Copy-Item .env.example .env
```

## Configuration rapide

Le fichier principal est `config.yaml`.

Pour changer de marche, modifie :

```yaml
country: "FR"

google_maps:
  zones:
    - "Paris"
    - "Bruxelles"
    - "Montreal"
  sectors:
    - "restaurant"
    - "spa"
    - "beauty salon"
```

`country` sert a normaliser les numeros locaux. Exemples : `FR`, `BE`, `CH`, `CA`, `AE`, `GB`, `US`, `CI`.

Configs pretes :

- `configs/francophone-international.yaml`
- `configs/cote-divoire.yaml`

## Commandes

Voir l'etat local :

```powershell
.\.venv\Scripts\python.exe -m src.main status --no-proxy
```

Scanner une recherche Google Maps :

```powershell
.\.venv\Scripts\python.exe -m src.main crawl-maps --query "spa Paris" --limit 20 --no-proxy
```

Scanner toutes les zones/secteurs du fichier config :

```powershell
.\.venv\Scripts\python.exe -m src.main crawl-maps-batch --limit 20 --no-proxy
```

Utiliser une config specifique :

```powershell
.\.venv\Scripts\python.exe -m src.main crawl-maps-batch --config configs/francophone-international.yaml --limit 20 --no-proxy
```

Exporter les PME Google Maps :

```powershell
.\.venv\Scripts\python.exe -m src.main export-maps-csv --no-proxy
```

Le CSV sort dans :

```text
data/exports/maps_businesses.csv
```

## Boucle continue

```powershell
.\scripts\run_bot_loop.ps1 -MapLimit 10
```

Un cycle unique :

```powershell
.\scripts\run_bot_loop.ps1 -MapLimit 10 -Once
```

## Proxy

Par defaut, tu peux lancer sans proxy avec `--no-proxy`.

Si tu veux utiliser Bright Data, remplis `.env` :

```env
BRD_HOST=brd.superproxy.io
BRD_PORT=33335
BRD_USER=replace_me
BRD_PASS=replace_me
```

## Donnees locales

Les donnees privees ne sont pas poussees sur GitHub :

- `.env`
- `data/*.sqlite`
- `data/chrome-profile/`
- `data/cookies/`
- `data/exports/`
- `logs/`

## Qualite des leads

Priorise les entreprises avec :

- note correcte et plusieurs avis
- site web ou telephone disponible
- reseaux sociaux faibles ou irreguliers
- activite B2C visible
- besoin probable de contenu, design ou reponse client

Le bot trouve des prospects. Avant d'envoyer un message, verifie manuellement ou avec un second script :

- site web
- Instagram/Facebook
- Google reviews
- email ou formulaire de contact
- pertinence de l'offre

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Structure

```text
src/
  cli.py              commandes terminal
  google_maps.py      collecte Google Maps
  facebook_search.py  recherche de pages Facebook
  facebook_enrich.py  enrichissement Facebook
  parser.py           telephones, domaines, followers, zones
  storage.py          SQLite + exports CSV
  browser.py          Playwright + profil navigateur
  human_behavior.py   rythme, limites, detection risque
tests/
configs/
scripts/
```

## Limites

- Google Maps et Facebook peuvent changer leur interface.
- Certains pays demandent un proxy ou une session navigateur propre.
- Ce bot ne doit pas envoyer de spam. Il sert a preparer une liste propre, puis a contacter avec un message personnalise.
