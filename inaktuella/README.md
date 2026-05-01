# Inaktuella artefakter (före / parallellt med SIE-X 3.0)

Här ligger material som **inte längre speglar** den aktuella plattformen i rotmappen, men som kan vara användbart för historik, diffar eller sökning i gamla formuleringar.

**Gällande sanning för motor och API:** [`../SKILL.md`](../SKILL.md), [`../FULL_SYSTEM_ARCHITECTURE.md`](../FULL_SYSTEM_ARCHITECTURE.md) (v3.0 struktur + bilagor), och [`../README.md`](../README.md).

---

## Innehåll

| Fil | Ungefärlig era | Kommentar |
|-----|----------------|-----------|
| `README_v2_sv.md` | 2.0 | Svensk projekt-README; refererar `FULL_SYSTEM_ARCHITECTURE.md` som inte längre finns i rot (arkiverad under `.archive/`). |
| `SIEX_CAPABILITIES.md` | 2.0 | AI-agentguide; samma problem med brutna länkar till arkitektur-md. |
| `PACKAGE_CONTENTS.md` | 2.0 | Filträd och inventering; listar borttagna eller flyttade saker (t.ex. `usecase.py` i rot). |
| `FULL_SYSTEM_ARCHITECTURE_v2.1.txt` | 2.1 | Mycket detaljerad engelsk “master reference”; stor del ersatt av innehållet i `SKILL.md` v3. |
| `arcitechture.txt` | äldre | ASCII-översikt; nämner GraphQL/gRPC m.m. som inte motsvarar nuvarande kodbas. |
| `project_builder.py` | ~1.0 | Skapar zip med mest **platshållartext** och felaktiga startkommandon (`uvicorn sie_x.api.server`); använd **inte** som källa till sanning. |
| `project_packager.py` | ~1.0 | Zip med **stubbinnehåll** (“content from conversation”); historiskt experiment. |

---

## Policy

Lägg **inte** nya handlingskritiska dokument här. Om något i rot uppdateras på riktigt, ska motsvarande inaktuella kopior normalt **inte** redigeras — uppdatera `SKILL.md` / `README.md` istället.
