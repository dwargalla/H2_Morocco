# ki_generiert: von Claude erstellte MCA-Skripte

Diese Skripte hat Claude (Claude Code) am 05.11.2026 geschrieben. Sie ersetzen Arbeitsschritte, die im Masterprojekt von Hand in QGIS gemacht wurden; Quellen wie im Paper angegeben, damit `data/interim/` komplett per Skript entsteht. `irrigation_grid.py` ersetzt keinen QGIS-Schritt, sondern bringt eine neue Quelle (Bewässerungsflächen) ein. Die übrigen Skripte wurden gegen die alte QGIS-Datei geprüft; die Abweichungen stehen im Kopf des Skripts und in `data/README.md` (Abschnitt „Herkunft und Prüfung“).

Die Skripte laufen wie alle anderen aus ihrem eigenen Ordner (`python flow_accumulation_grid.py`) und sind in `main.ipynb` eingebunden.

| Skript | Erzeugt | Aus | Abweichung zur QGIS-Datei |
|---|---|---|---|
| `flow_accumulation_grid.py` (bis 18.11.2026 `flow_direction_grid.py`) | `data/interim/layers/flow_accumulation_grid.shp` | `data/raw/hydrology/merit_hydro_upa/*_upa.tif` (MERIT Hydro, Fließakkumulation; bis 17.11.2026 `flow_direction_morocco.tif`, Fließrichtung) | mit `dir` geprüft: 3 von 7.219 Zellen um mehr als 1 anders als die QGIS-Datei. Mit `upa`: Rangkorrelation des Oberflächenwassers zu vorher 0,12, MCA 2025 0,84 (Fehlerprotokoll Nr. 110) |
| `pv_yield_polygons.py` | `data/interim/layers/PV_yeald_clear_ma_we.shp` | `data/raw/renewables/gsa/PVOUT_Morocco_Complete_Yearly.tif` | keine |
| `wind_flh_grid.py` | `data/interim/layers/Wind_pot_morocco_FLH.shp` | `data/raw/renewables/gwa/` (Global Wind Atlas, IEC III) | ersetzt den QGIS-Layer unbekannter Herkunft (Quelle jetzt wie im Paper): Mittel 13 % niedriger, Korrelation 0,983 |
| `irrigation_grid.py` | `data/interim/water/irrigated_area_gmia.csv` | `data/raw/aei/AEI_2020_GMIA_base.tif` (Global AEI 2020; bis 17.11.2026 FAO GMIA v5) | kein QGIS-Vorbild; ersetzt die GlobCover-Klassen für das Agrarwasser in `water_consumption.py` (Fehlerprotokoll Nr. 31). MCA 2025 gegenüber GlobCover: Rangkorrelation 0,98, Top 500 zu 95 % gleich, einzelne Zellen bis 9 Punkte. Umstellung GMIA v5 → AEI 2020 (17.11.2026): Rangkorrelation 0,999, Top 100 gleich, Top 500 zu 98 % gleich, einzelne Zellen bis 2 Punkte |
| `topography_grid.py` | `data/interim/layers/ToPo_1500.shp` | `data/raw/dem/copernicus_dem_glo90/` | Topografie-Maske in 3 Zellen anders (altes DEM unbekannt) |

Weitere KI-generierte oder von KI geänderte Dateien listet `README.md` im Hauptordner (Abschnitt „KI-generierte Dateien“).
