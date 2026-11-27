# Annahmen im Modell

Stand: 06.11.2026. Übersicht über alle Zahlen und Festlegungen, die das Ergebnis beeinflussen.
Ziel: nichts Wichtiges steckt nur im Code. Die Spalte **Ablage** zeigt, wo der Wert steht:

- **CSV**: in einer Parameterdatei dieses Ordners, wird von dort gelesen
- **Code**: fest im Skript eingetragen (Kandidat für eine Parameterdatei)
- **Methode**: keine einzelne Zahl, sondern eine Modellentscheidung

Zeilenangaben gelten für den Stand oben. Bei Änderungen bitte diese Liste mitpflegen.
Offene Fragen zu Quellen und Werten stehen im Fehlerprotokoll (Nummer in der letzten Spalte). Kürzel in Klammern sind die Schlüssel in `bibliography.bib` des Papers.

## 1. Raster und Lesart

| Annahme | Wert | Wo | Quelle / Begründung | Ablage | Nr. |
|---|---|---|---|---|---|
| Rastergröße | 10 km × 10 km, 7.219 Zellen, EPSG:32629 | `MCA/Grid_morocco/grid_morocco.py:72` | Festlegung im Projekt | Code | |
| Lesart der Ergebnisse | jede Zelle = Standortpotenzial für **ein** 100-MW-Projekt, keine landesweite Ausbauplanung | gesamtes Kostenmodell | Festlegung im Projekt | Methode | 43 |
| Szenariojahre | 2025 und 2050 | MCA und Kosten | Paper | Methode | |

## 2. MCA: Gewichte

| Annahme | Wert | Wo | Quelle / Begründung | Ablage | Nr. |
|---|---|---|---|---|---|
| Gewichte der neun Hauptkriterien | Wasser 34,06 %, Nicht-Konflikt 16,30 %, Industrie 14,46 %, Wind 12,37 %, Erreichbarkeit 8,25 %, PV 6,19 %, Ländlich 4,96 %, Landwirtschaft 1,94 %, Stadt 1,48 % | `mca_weights.csv` (`group = main`) | AHP, Mittel aus drei Perspektiven | CSV | 76 (Paper Tab. 2 weicht in 4 Werten ab) |
| Gewichte der Straßenklassen innerhalb der Erreichbarkeit | Autobahn 0,25 … Weg Klasse 4 0,01; Bahn 0,18 | `mca_weights.csv` (`group = roads`) | Paper Tabelle 2 | CSV | 76 |
| Skalierung der Kriterien | min-max auf 0–100; Landwirtschaft und Stadt invertiert; Wasser und Konflikt kommen schon als 0–100 | `MCA/mca_maps.py:91–116` | Paper | Methode | 67 (Wirkung der Min-Max-Skalierung) |
| 2050 übernimmt aus 2025 | PV, Wind, Erreichbarkeit, Industrie, Konflikt, No-Go; nur Landnutzung und Wasser ändern sich | `MCA/mca_maps.py` | Festlegung im Projekt | Methode | |

## 3. MCA: Kriterien

| Annahme | Wert | Wo | Quelle / Begründung | Ablage | Nr. |
|---|---|---|---|---|---|
| Wind-Volllaststunden | Kapazitätsfaktor IEC-Klasse III × 8.760 h | `MCA/ki_generiert/wind_flh_grid.py:43` | Global Wind Atlas; IEC III passt zur Referenzturbine V136 | Code | 71 |
| PV-Ertrag | Global Solar Atlas PVOUT, gerundet, Polygone mit 4er-Nachbarschaft | `MCA/ki_generiert/pv_yield_polygons.py:50` | wie früherer QGIS-Schritt | Code | |
| Landwirtschaftsfläche | GlobCover-Klassen 11–16, 20–21, 30–32 | `MCA/agriculture.py:51–52` | GlobCover-Legende | Code | 40 (Datenstand 2005) |
| Stadtfläche | GlobCover-Klasse 190 | `MCA/urban_zone.py:49–50` | GlobCover-Legende | Code | |
| Ländliche Fläche | GlobCover-Klassen 40–185, 200–203, 220, 230 | `MCA/rural_zone.py:50–60` | GlobCover-Legende | Code | 73 (220 Schnee, 230 „No data“ zählen mit) |
| Industriefläche | OSM `fclass = industrial` | `MCA/industrie.py:34` | OpenStreetMap | Code | |
| Erreichbarkeit | Länge je Straßen- und Bahnklasse in der Zelle (12 OSM-Klassen) | `MCA/accesibility.py:47–49` | OpenStreetMap | Code | |
| Konfliktindikator | 100 · (1 − exp(−Abstand/λ)), **λ = 50 km**, Abstand vom Zellmittelpunkt zur Zone östlich des Walls | `MCA/non_conflict.py:43` | Reichweite BM-21 Grad 20–45 km; Einschlagorte Mahbès/Smara ≈ 25–31 km vom Wall (UN S/2024/707) | Code | 68 |

## 4. MCA: Ausschlussgebiete (No-Go)

| Annahme | Wert | Wo | Quelle / Begründung | Ablage | Nr. |
|---|---|---|---|---|---|
| OSM-Schutzflächen | `military`, `nature_reserve`, `recreation_ground` | `MCA/no_go_zones.py:50` | Paper | Code | |
| Flächenschwelle | Zelle ausgeschlossen ab **≥ 50 %** Flächenanteil der OSM-Flächen | `MCA/no_go_zones.py` | Festlegung im Projekt | Code | 37 (Paper: „more than 50 %“) |
| Topografie | Höhenspanne in der Zelle **> 1.500 m** → No-Go | `MCA/ki_generiert/topography_grid.py:44` | Ersatz für Hangneigung | Code | 29 |
| Splitterzellen | Zellen unter **1 km²** (48 Randzellen) sind No-Go | `MCA/no_go_zones.py` (`MIN_CELL_AREA_KM2`) | Festlegung im Projekt (27.11.2026): Flächenanteile und Dichten sind dort nicht aussagekräftig | Code | 75 |
| No-Go auch in den Kosten | No-Go-Zellen sind weder Standort des Elektrolyseurs noch Stromquelle; ihre Ergebniszeilen bleiben leer, in den Karten schwarz | `Cost_analysis/04_…py` | Festlegung im Projekt (27.11.2026) | Methode | 54 |

## 5. Wasser

Seit 27.11.2026 Wasserstress nach WRI Aqueduct 4.0 statt eigener Wasserkette. Die früheren Annahmen (Dargebot und Verbrauch je Einzugsgebiet, Rückgang 2050, 50/50-Score) stehen im Git-Tag `stand-vor-aqueduct`.

| Annahme | Wert | Wo | Quelle / Begründung | Ablage | Nr. |
|---|---|---|---|---|---|
| Was das Kriterium misst | Wasserstress (Entnahme ÷ erneuerbares Dargebot), also Konkurrenz um Wasser, nicht die Wassermenge | `MCA/ki_generiert/water_stress_aqueduct.py` | WRI Aqueduct 4.0 (Kuzma et al. 2023); Festlegung im Projekt (27.11.2026) | Methode | |
| Wasserstress 2025 | Aqueduct `bws_score` (0–5), Basis 1979–2019 | `water_stress_aqueduct.py` | Kuzma et al. 2023 | Daten | |
| Wasserstress 2050 | Aqueduct `bau50_ws_x_s`, Szenario business as usual (SSP3-7.0) | `water_stress_aqueduct.py` | Kuzma et al. 2023; Szenario Festlegung im Projekt (Alternativen `opt50`, `pes50`) | Daten | |
| Wasser-Score | 100 × (5 − Bewertung) / 5; feste Klassen, keine Min-max-Skalierung | `water_stress_aqueduct.py` | Festlegung im Projekt | Methode | |
| Klasse „arid and low water use“ | Bewertung 5 → **0 Punkte** (kein nutzbares lokales Süßwasser) | `water_stress_aqueduct.py` | Festlegung im Projekt (27.11.2026) | Methode | |
| Zuordnung zur Zelle | flächengewichteter Mittelwert über die berührten Teileinzugsgebiete; „No Data“ zählt nicht | `water_stress_aqueduct.py` | Festlegung im Projekt | Methode | |
| Küstenzellen | Wasser-Score pauschal **100** (Entsalzung möglich), Abstand zur Küstenlinie ≤ 1 m | `water_stress_aqueduct.py` | Planungsannahme; genauere Bewertung der Küste geplant | Code | 69, 111 |

## 6. Landnutzung 2050

| Annahme | Wert | Wo | Quelle / Begründung | Ablage | Nr. |
|---|---|---|---|---|---|
| Wachstum der Stadtflächen je Region bis 2050 | Faktor 1,13 (Casablanca-Settat) bis 2,4 (Dakhla) | `MCA/forecast_landuse.py:53–64` | Bounoua et al. 2024 (`Bounoua2024`), Tab. 1 und 2: Wachstum der versiegelten Fläche der Städte je Region über rund 10 Jahre (2003/04–2013/14), einmal auf 2025–2050 angewandt (konservativ) | Code | Nr. 79 |
| Genauigkeit der Flächenanpassung | 1 % | `MCA/forecast_landuse.py:69` | Rechentoleranz | Code | |

## 7. Kostenmodell

Alle Kosten-, Wirkungsgrad- und Lebensdauerwerte stehen in **`model_parameters.csv`** (Ablage CSV, mit Quelle und Umrechnung in EUR 2025). Fest im Code oder als Methode bleiben:

| Annahme | Wert | Wo | Quelle / Begründung | Ablage | Nr. |
|---|---|---|---|---|---|
| Wetterjahr der Profile | 2019 (ERA5; bis 18.11.2026 renewables.ninja) | `data/raw/era5/` | Festlegung im Projekt | Methode | 1, 7, 10, 41 |
| Referenzpunkte | 50 von 100 Standorten | `Cost_analysis/ki_generiert/01b_flh_re.py:36` | Altbestand | Code | 2 |
| Auslegung je Standort | PyPSA mit Gurobi, je Szenariojahr getrennt | `Cost_analysis/02_FLH_el.py:48, 104` | Festlegung im Projekt | Methode | 8 |
| Zuordnung Zelle → Referenzpunkt | nächster Punkt nach (Volllaststunden PV, Volllaststunden Wind) | `Cost_analysis/04_…py:281` | Festlegung im Projekt | Methode | |
| Stromquelle | günstigste Zelle inkl. HGÜ-Kosten; bei eigener Zelle keine Netzkosten | `Cost_analysis/04_…py:318–321` | Danish Energy Agency (2025) | Methode | 45, 48, 63 |
| Netz und Pipeline | Anteil an gemeinsamer Infrastruktur (Konglomerat), Luftlinie | `Cost_analysis/04_…py` | Festlegung im Projekt | Methode | 49, 63 |
| Pipeline-Kompression und Transportverluste | nicht berücksichtigt (vereinfachtes System) | – | Festlegung im Projekt | Methode | 49 |
| Wasserkosten | **nicht enthalten** (seit 27.11.2026); im letzten Lauf mit Wasser im Mittel 0,13 bzw. 0,16 €/MWh_H2, < 0,4 % der LCOH. Die Wasserparameter in `model_parameters.csv` (Preise, 17,5 kg/kg) bleiben für die geplante Bewertung der Entsalzung stehen, werden aber nicht gelesen | `Cost_analysis/04_…py` (Kopf) | Festlegung im Projekt | Methode | |
| Hafen | nächster Industriehafen (Liste 2025 und 2050) | `data/raw/infrastructure/` | Festlegung im Projekt | Methode | |
