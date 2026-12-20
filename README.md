![Lys- & Scene-Override logo](assets/logo.png)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://hacs.xyz/)
[![CI](https://img.shields.io/github/actions/workflow/status/MRDonnii/lys_override/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/MRDonnii/lys_override/actions/workflows/ci.yml)
[![GitHub Release](https://img.shields.io/github/v/release/MRDonnii/lys_override?include_prereleases&style=for-the-badge)](https://github.com/MRDonnii/lys_override/releases)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Integration-18BCF2.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)

# Lys- & Scene-Override

**Lys- & Scene-Override** er en rum-baseret Home Assistant-integration (HACS), der løser den klassiske frustration ved automatisk lys: når du selv dæmper lyset eller vælger en hyggescene, holder automatikken automatisk pause i det rum.

---

## Hvad gør den & hvad bruges den til?

Der findes næsten intet mere irriterende i et smart home end at sætte en hyggelig aftenbelysning — og 30 sekunder senere blænder bevægelsessensoren op på 100 % koldt arbejdslys igen.

- **Respekterer dine manuelle valg:** Opdager automatisk når du ændrer lys via kontakt, app eller stemme, og sætter rummets lysautomatik på pause i en valgfri periode (eller til rummet har været tomt).
- **Døgnrytme og dagslys:** Tilpasser lysstyrke og farvetemperatur til tidspunkt på døgnet og udendørs lux, så lyset altid føles naturligt.
- **Fuld kontrol pr. rum:** Slå override til/fra med ét klik eller nulstil et rum direkte fra dashboardet.
- **Hvem er den til?** Alle der bruger bevægelses- eller presence-styret lys og vil have automatik, som hele familien faktisk elsker at bo med.

## Tilhørende dashboard-kort

Integrationen har sit eget skræddersyede Lovelace-kort i kortpakken **[MRDonnii/ha-smart-home-cards](https://github.com/MRDonnii/ha-smart-home-cards)** (installeres nemt via HACS):

- **Dedikeret kort:** `custom:ha-light-automation-card` — viser live-status, nøgletal og hurtige betjeningsknapper i et gennemført, mobilvenligt design.
---

## Funktioner

### 1. Manuel lys- og scene-override pr. rum
- **Automatisk registrering:** Opdager manuelle ændringer (fra app, stemme eller fysisk kontakt/scene) og pauser rummets presence-automation samt Adaptive Lighting (`manual_control: true`).
- **Smart frigivelse:**
  - **Tomrumstimer med dag/nat-forskel:** Frigiver automatisk når rummet har været tomt i fx 60 min om dagen eller 10 min om natten (med debounce, så kort bevægelse ikke annullerer ved fejl).
  - **Maksimal varighed:** Sikkerhedsnet (fx 120 min) så en glemt manuel scene ikke blokerer automatikken hele dagen.
  - **Lås-switch:** Permanent overstyring uden timeout (fx til gæster, fest eller film), indtil låsen slås fra.
  - **Valgfri frigivelse ved sluk:** Kan frigive straks, hvis hele rummets lysgruppe slukkes manuelt.
- **Automatisk genetablering:** Genaktiverer presence-automation og Adaptive Lighting, og gendanner ambient-scene om natten eller slukker lyset om dagen, hvis rummet er tomt.

### 2. Dagslysstyring med værdi- og tids-hysterese
- Beregner dagslys ud fra udendørs lux-/solindstrålingssensor(er) kombineret med solhøjde (`sun.sun`).
- **Dobbelt hysterese:** Separate TIL- og FRA-tærskler samt konfigurerbar forsinkelse (fx 10 min TIL / 2 min FRA), så skyer og gråvejr ikke får lyset til at blinke.
- **Solhøjde-fallback:** Falder automatisk tilbage på solhøjde, hvis sensoren er `unavailable`.
- **Rum-niveau overstyring:** Hvert rum kan bruge en lokal lux-sensor eller arve den globale dagslystilstand.
- **Tændt i hånden om dagen:** Hvis lyset tændes manuelt i dagslys, huskes det indtil rummet har været tomt i den valgte tid — og når dagslyset forsvinder, tændes optagede rum automatisk.

### 3. Ambient-lysprofiler (aften & nat)
- Styrer hygge-/baggrundslys ud fra solnedgang, solopgang, tilstedeværelse og husets tilstand (hjemme, gæster, ferie).
- Understøtter særskilte **aften-** og **nat-scener** pr. rum med konfigurerbart nattidsrum (fx kl. 23–06).
- **Adaptive Lighting-beskyttelse:** Sætter AL i manuel kontrol og genbekræfter ambient-scenen efter 1 sekund, så RGB-farver ikke overskrives af farvetemperatur-opdateringer.
- Slukker kun rummets dedikerede `ambient_lights` ved solopgang eller når ambient slås fra.

---

## Installation via HACS

1. Åbn **HACS** i Home Assistant.
2. Klik på menuen øverst til højre (`⋮`) og vælg **Tilpassede arkiver (Custom repositories)**.
3. Indsæt URL'en: `https://github.com/MRDonnii/lys_override` og vælg kategori **Integration**.
4. Søg efter **Lys- & Scene-Override** og klik **Download**.
5. Genstart Home Assistant.
6. Gå til **Indstillinger → Enheder og tjenester → Tilføj integration** og vælg **Lys- & Scene-Override**.

---

## Opsætning

1. **Global opsætning (ved oprettelse):** Vælg udendørs lux-/solsensor(er), TIL/FRA-grænser, forsinkelser, hjemme-/gæste-/ferie-entiteter og nattidsrum.
2. **Tilføj rum:** Klik på **Konfigurér** på integrationen og vælg **Tilføj rum**. For hvert rum kan du angive:
   - Lysgrupper / lamper og tilstedeværelsessensorer
   - Valgfri lokal lux-sensor og tærskler
   - Adaptive Lighting-switches og presence-automation
   - Ambient-lamper samt aften- og nat-scener
   - Maksimal override-varighed, dag/nat tomrumstid og dagslys-spar

---

## Entiteter

### Globale entiteter
| Platform | Entitet | Beskrivelse |
| --- | --- | --- |
| `binary_sensor` | `binary_sensor.lys_override_dagslys_aktiv` | Dagslys aktivt (med hysterese-attributter) |
| `binary_sensor` | `binary_sensor.lys_override_nogen_overstyret` | Sand hvis mindst ét rum har aktiv override |
| `sensor` | `sensor.lys_override_aktive_overrides` | Antal rum med aktiv override |
| `sensor` | `sensor.lys_override_aktiv_tilstand` | Husets lystilstand (`daylight`, `normal`, `ambient_evening`, `ambient_night`, `away`, `holiday`) |
| `switch` | `switch.lys_override_ambient_aktiv` | Master-kontakt for ambient-lys i hele huset |
| `number` | `number.lys_override_dagslys_graense` | Aktiv grænse for dagslys TIL (5–150 W/m², trin 5) |

### Entiteter pr. rum (`<rum>` = slug af rumnavn)
| Platform | Entitet | Beskrivelse |
| --- | --- | --- |
| `binary_sensor` | `binary_sensor.lys_override_<rum>_override_aktiv` | Aktiv manuel override (med årsag og udløbstid) |
| `binary_sensor` | `binary_sensor.lys_override_<rum>_dagslys_aktiv` | Dagslys aktivt for rummet |
| `binary_sensor` | `binary_sensor.lys_override_<rum>_dagslys_manuel` | Sand når lyset er tændt manuelt i dagslys |
| `sensor` | `sensor.lys_override_<rum>_override_resterende` | Resterende override-tid i minutter |
| `sensor` | `sensor.lys_override_<rum>_aktiv_lysprofil` | Aktiv profil (`auto`, `override`, `locked`, `daylight_paused`, `daylight_manual`, `ambient_evening`, `ambient_night`, `inhibited`, `away`) |
| `switch` | `switch.lys_override_<rum>_las_override` | Lås override permanent (ingen timeout) |
| `switch` | `switch.lys_override_<rum>_ambient_aktiv` | Ambient-lys aktiveret for rummet |
| `switch` | `switch.lys_override_<rum>_dagslys_spar` | Dagslys-spar aktiveret for rummet |
| `button` | `button.lys_override_<rum>_nulstil_override` | Nulstil override og genetablér automatik med det samme |

---

## Tjenester (Services)

### `lys_override.set_override`
Aktiverer manuel override i et rum og pauser automatisk lysstyring.

```yaml
action: lys_override.set_override
data:
  room: living_room
  duration_minutes: 90
  locked: false
  reason: movie_night
```

### `lys_override.clear_override`
Ophæver manuel override i ét rum eller i alle rum (`room` udeladt eller `"all"`).

```yaml
action: lys_override.clear_override
data:
  room: living_room
  restore_lights: true
```

### `lys_override.set_daylight_manual`
Markérer eller nulstiller manuel lystænding under dagslys for et rum.

```yaml
action: lys_override.set_daylight_manual
data:
  room_id: living_room
  active: true
```

---

## Licens

MIT — se [LICENSE](LICENSE).
