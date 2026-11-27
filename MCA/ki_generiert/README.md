# ki_generiert: von Claude erstellte MCA-Skripte

Diese Skripte hat Claude (Claude Code) am 05.11.2026 geschrieben. Sie ersetzen Arbeitsschritte, die im Masterprojekt von Hand in QGIS gemacht wurden; Quellen wie im Paper angegeben, damit `data/interim/` komplett per Skript entsteht. `water_stress_aqueduct.py` (27.11.2026) ersetzt keinen QGIS-Schritt, sondern die ganze eigene Wasserkette durch den Wasserstress nach WRI Aqueduct 4.0. `flow_accumulation_grid.py` und `irrigation_grid.py` gehörten zu dieser Kette und sind gelöscht (Stand im Git-Tag `stand-vor-aqueduct`). Die übrigen Skripte wurden gegen die alte QGIS-Datei geprüft; die Abweichungen stehen im Kopf des Skripts und in `data/README.md` (Abschnitt „Herkunft und Prüfung“).

Die Skripte laufen wie alle anderen aus ihrem eigenen Ordner (`python water_stress_aqueduct.py`) und sind in `main.ipynb` eingebunden.

| Skript | Erzeugt | Aus | Abweichung zur QGIS-Datei |
|---|---|---|---|
| `water_stress_aqueduct.py` | `data/interim/mca_criteria/results_water_stress{,_2050}.csv` | `data/raw/aqueduct/Aq40_Y2023D07M05.gdb` (WRI Aqueduct 4.0), Küstenlinie | kein QGIS-Vorbild. Gegen den Test vom 23.11.2026 (`results/runs/analyse_wasser/`): Korrelation 0,99. MCA 2025 gegenüber der eigenen Wasserkette: Rangkorrelation 0,78, Top 100 zu 56 % gleich (Lauf `2026-11-27_1001_…_mca`) |
| `pv_yield_polygons.py` | `data/interim/layers/PV_yeald_clear_ma_we.shp` | `data/raw/renewables/gsa/PVOUT_Morocco_Complete_Yearly.tif` | keine |
| `wind_flh_grid.py` | `data/interim/layers/Wind_pot_morocco_FLH.shp` | `data/raw/renewables/gwa/` (Global Wind Atlas, IEC III) | ersetzt den QGIS-Layer unbekannter Herkunft (Quelle jetzt wie im Paper): Mittel 13 % niedriger, Korrelation 0,983 |
| `topography_grid.py` | `data/interim/layers/ToPo_1500.shp` | `data/raw/dem/copernicus_dem_glo90/` | Topografie-Maske in 3 Zellen anders (altes DEM unbekannt) |

Weitere KI-generierte oder von KI geänderte Dateien listet `README.md` im Hauptordner (Abschnitt „KI-generierte Dateien“).
