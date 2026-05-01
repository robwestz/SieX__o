# Underlag för Claude Opus 4.7 → åtgärdsplan för Devin.ai

**Syfte:** Detta dokument är **primär input** till Opus 4.7. Opus ska **inte** implementera kod här — den ska producera en **strukturerad, spårbar åtgärdsplan** som Devin.ai kan köra med sin metodik (små steg, explicita kopplingar, verifieringspunkter mellan steg).

**Repo / produkt:** SIE-X (Semantic Intelligence Engine), post-rescue **v3.0**-dokumentation i rot + kod som delvis fortfarande bär på äldre versionsfragment. **Primär produktkoppling:** motorn som driver **BACOWR** (bulk-backlinkartiklar); beskriv inte repot som “en SEO-app” — SEO-graf/klustring är motorförmåga, inte produktdefinitionen.

**Datum underlag:** 2026-04-25  
**Verifieringskommandon (evidens):** `python -m pytest tests -q` (212 tester vid senaste körning).

---

## 1. Roller i kedjan (läs ordagrant)

| Roll | Ansvar |
|------|--------|
| **Författare av underlag** (denna fil) | Bakgrund, taxonomi, evidenslista, krav på Opus-outputformat, icke-mål. |
| **Claude Opus 4.7** | Tolka underlaget; kartlägga beroenden; prioritera; skriv **Devin-redo plan** med id, beroenden, filpekare, acceptanskriterier, risk. |
| **Devin.ai** | Exekvera planen stegvis; hålla sammanhang mellan PR/steg; köra tester/lint enligt plan. |

**Opus ska uttryckligen:** varje arbetsenhet koppla till **minst en** av: (a) filväg, (b) endpoint, (c) testfall, (d) dokumentationssektion — så inget “flyter” utan ankare.

---

## 2. Sanningshierarki (vad Devin får lita på)

1. **Källkod** i `sie_x/` (exkl. `.archive/`, `inaktuella/`) — högsta tekniska sanning vid konflikt.
2. **`FULL_SYSTEM_ARCHITECTURE.md`** (rot) — struktur, rutter, rescue-sanning, bilaga om graphify-liknande återanvändning.
3. **`SKILL.md`** — agent- och snabbreferens; kan vara **efter** kodändringar uppdaterad men ska **inte** motsäga (1) långsiktigt.
4. **`README.md`** — onboarding; kort.
5. **`inaktuella/`** och **`.archive/`** — historik; **importera inte** in i produktionskod.

Opus-plan ska innehålla en **“drift guard”**-uppgift: efter varje större ändring, kontrollera att (2)–(3) fortfarande stämmer mot (1).

---

## 3. Fil- och modulrollstaxonomi (för sammanhang)

Använd dessa etiketter i Devin-uppgifter så roller inte blandas ihop.

### 3.1 `PLATFORM` — agnostiska / återanvändbara byggstenar

Ska vara **domänospecifika** (ingen BACOWR-, SEO-, juridik-logik här). Exempel:

- `core/models.py`, `core/pipeline.py`, `core/config.py`, `core/contracts.py`, `core/registry.py`
- `core/simple_engine.py`, `core/engine.py` (motor — inte produktcopy)
- `cache/`, `chunking/`, `health/validators.py`, `monitoring/metrics.py` (med försiktighet för dubbelregistrering)
- `transformers/base.py`, `transformers/loader.py` (mekanism — inte innehåll)
- `adapters/base.py`, generiska registry-mönster

**Krav:** tydliga gränssnitt (`Protocol` där det finns); minimal coupling till FastAPI.

### 3.2 `PRODUCT_VERTICAL` — domän- eller kundlogik

Kan vara **bytebar** eller **arkiverad** utan att plattformen kollapsar.

- Idag: i praktiken **`transformers/readability_transformer.py`** (första klass i trädet).
- Tidigare: SEO/medical/legal/financial/creative — finns under **`.archive/2026-04-15-removed/sie_x/transformers/`**.

**Krav:** registreras via `TransformerLoader.register(...)`; ingen hårdkodning i `loader.py` för nya vertikaler.

### 3.3 `INTEGRATION_GLUE` — API, auth, routrar, CLI

Kopplar plattform till omvärlden.

- `api/minimal_server.py`, `api/auth.py`, `api/audit_routes.py`, `api/ab_routes.py`
- `cli.py`
- `docker-compose.yml`, `Dockerfile`

**Krav:** auth- och säkerhetsbeslut ska vara **explicita** (se evidens §8).

### 3.4 `OPS_META` — version, paketmetadata, dokumentation

- `SKILL.md`, `FULL_SYSTEM_ARCHITECTURE.md`, `README.md`, `BACOWR_System_Specification.md` (produktspec — inte motorversion)
- `__init__.py` (`__version__`), eventuell `pyproject.toml` / `setup.cfg` om de tillkommer

**Krav:** en **kanonisk versionskälla** (beslut av Opus/Devin — idag split, se §8).

### 3.5 `ARCHIVE_READ_ONLY`

- `.archive/**`, `inaktuella/**`

**Krav:** referens och ev. **återflytt** av moduler sker medvetet — inte “tyst” copy-paste utan test + doc.

---

## 4. Arkitektoniska kopplingar (mermaid — för Opus planering)

Opus ska bevara dessa beroenden i sin uppgiftsgraf.

```mermaid
flowchart TB
  subgraph PLATFORM
    M[core/models]
    P[core/pipeline]
    C[core/config]
    R[core/registry]
    SE[simple_engine]
    EE[engine GPU path]
  end
  subgraph INTEGRATION_GLUE
    MS[api/minimal_server]
    AU[api/audit_routes]
    AB[api/ab_routes]
    CL[cli.py]
  end
  subgraph PRODUCT_VERTICAL
    RT[readability_transformer]
  end
  MS --> SE
  MS --> AU
  MS --> AB
  CL --> SE
  CL --> P
  P --> SE
  TL[transformers/loader] --> RT
  SE --> M
  EE --> M
```

---

## 5. Evidensbaserad “drift”-lista (Opus ska adressera i plan)

Dessa punkter är **observerade** i repo vid underlagets författande — Devin ska få dem som **konkreta tickets** med fix + test + doc.

| ID | Fenomen | Var | Varför det spelar roll |
|----|---------|-----|-------------------------|
| D1 | Paketversion `1.0.0` | `sie_x/__init__.py` | Stämmer inte mot dokumenterad plattformsversion 3.0. |
| D2 | CLI `VERSION = "2.0.0"` med kommentar “matches SKILL” | `cli.py` | SKILL header säger `version: 3.0.0` — förvirring för operatörer och Devin. |
| D3 | Docstring/exempel importerar `sie_x.core.multilang` | `core/language_detector.py` | Fel väg; bryter copy-paste-exempel och onboarding. |
| D4 | `api/routes.py` inte `include_router` i `minimal_server.py` | API | Dokumentation vs verklighet; risk att utvecklare tror endpoints finns. |
| D5 | Audit- och A-B-rutter **utan** `Depends(get_current_active_user)` | `audit_routes.py`, `ab_routes.py` | Säkerhetsgap om exponerat publikt; måste vara **beslut + fix eller gateway-regel** dokumenterat. |
| D6 | `explainability/` saknar `__init__.py` | paket | Känt anti-pattern i SKILL; importvägar inkonsekventa. |
| D7 | Domän-transformers + BACOWR endast i `.archive/` | helhet | Produktmarknadstext vs kod — måste vara **enhetlig berättelse** (återställa, ersätta, eller tydligt “valfritt tillägg”). |

Opus ska **prioritera** D5 (säkerhet) och D1–D3 (versions- och import-sanity) före större features.

---

## 6. Icke-mål (för att hålla Devin fokuserad)

- **Inte** i första vågen: full Tree-sitter / graphify-produkt (se `FULL_SYSTEM_ARCHITECTURE.md` §11 — det är strategi, inte nuvarande scope).
- **Inte** automatiskt återställa alla arkiverade transformers utan **testmatris + ägare**.
- **Inte** omskriva hela `api/README.md` / `sdk/README.md` ordagrant — endast **synchronisera** mot faktisk `minimal_server` där drift finns.

---

## 7. Leveransformat från Opus 4.7 (obligatoriskt)

Opus ska skriva ut **två** artefakter i samma svar eller som bifogade filer:

### 7.1 `PLAN_DEVIN.md` (mänskligt läsbart)

Struktur:

1. **Mål** (1–3 meningar)
2. **Fasindelning** (max 4 faser)
3. Per fas: **Epic → Tasks** där varje task har:
   - `id` (t.ex. `T-07`)
   - `depends_on` (lista av id, tom om fri)
   - `touches` (filer/mappar)
   - `role_tag` (`PLATFORM` | `PRODUCT_VERTICAL` | `INTEGRATION_GLUE` | `OPS_META`)
   - `acceptance` (testbar mening + ev. kommando)
   - `risk` (kort)

### 7.2 `plan.devin.json` (maskinläsbart minimischema)

```json
{
  "version": 1,
  "repo": "sie_x",
  "tasks": [
    {
      "id": "T-01",
      "title": "Kort titel",
      "depends_on": [],
      "role_tag": "OPS_META",
      "paths": ["sie_x/__init__.py", "cli.py"],
      "acceptance": "En enda kanonisk semver synlig i cli version + __version__ + SKILL frontmatter; pytest grönt.",
      "risk": "Låg"
    }
  ]
}
```

Devin bör kunna importera JSON eller manuellt spegla det till sina egna tickets.

---

## 8. GitHub-strategi (beslut lämnat till dig + Opus)

Underlaget **kräver inte** nytt repo — men Opus ska inkludera en **Branch/Release-rad** i planen:

- **Alt A:** Fortsätt i befintligt repo — branch `chore/coherence-v3` eller liknande, små PR:er per epic.
- **Alt B:** Nytt publikt repo — endast om du vill separera “ren motor” från proprietära skinn; kräver **sanering** (inga hemligheter, rätt LICENSE).

Opus ska lista **konsekvenser** per alt, inte välja åt dig.

---

## 9. Kodgranskning — “när allt är i sin ordning” (målbild)

När Devin är klar enligt plan ska följande vara sant:

| Yta | Målbild |
|-----|---------|
| Version | En källa eller tydlig kedja: t.ex. `__version__` ← single source, CLI och SKILL speglar. |
| Imports | Alla publika exempel i kod/docstring använder **korrekta** modulvägar. |
| API | Antingen monteras `routes.py` **medvetet** med auth — eller dokumenteras som “ej del av standardstack”. |
| Säkerhet | Audit/A-B antingen JWT-skyddade **eller** strikt internt + dokumenterat + ev. feature flag `SIEX_EXPOSE_ADMIN_ROUTES`. |
| Paket | `explainability` importerbar som paket **eller** dokumenterat undantag med ett enda stödda importmönster. |
| Tester | `pytest tests` grönt; ev. + minimal integrationstest för `/health` om CI införs. |
| Dokument | Ingen motsägelse mellan `SKILL.md`, `FULL_SYSTEM_ARCHITECTURE.md` och faktiska rutter. |

---

## 10. Kopiera till Opus — kort promptmall

> Läs `docs/DEVIN_OPUS_UNDERLAG.md` i sin helhet. Du är Opus 4.7. Uppgift: producera `PLAN_DEVIN.md` + `plan.devin.json` enligt §7. Prioritera säkerhet och versions-/import-drift (§5). Varje task ska ha `depends_on`, `paths`, `role_tag`, `acceptance`. Inkludera GitHub-alt A/B (§8). Implementera **inte** kod — endast plan.

---

## 11. Referensfiler (snabb navigation)

- `SKILL.md` — kapabiliteter, anti-patterns  
- `FULL_SYSTEM_ARCHITECTURE.md` — rutter, rescue, graphify-bilaga  
- `README.md` — snabbstart  
- `inaktuella/README.md` — vad som är arkiverat  

---

*Slut på underlag.*
