# origin_unknown: Altdaten ohne bekannte Quelle

Diese Dateien stammen aus dem Masterprojekt (Sciebo `H2 Morocco/Masterprojekt/Python/…/Data/`) und wurden damals in QGIS erzeugt. Ausgangsdaten und Rechenweg sind nicht erhalten, und das Paper nennt keine Quelle. Kein Skript im Repo kann sie neu erzeugen. Sie liegen deshalb unter `raw/` und gelten als Eingabedaten.

| Datei | Gelesen von | Was bekannt ist | Fehlerprotokoll |
|---|---|---|---|
| `morocco_coast_line.shp` | `MCA/ki_generiert/water_stress_aqueduct.py` (bis 27.11.2026 auch `water_net.py`, `water_forecast.py`, `04_cost_analysis_h2_morocco.py`) | Küstenlinie Marokko + Westsahara, 2 Linien, EPSG:4326. Zellen mit höchstens 1 m Abstand gelten als Küstenzellen (Entsalzung möglich). **Quelle seit 23.11.2026 geklärt:** Ausschnitt der Landesgrenze `../boundaries/morocco_Morocco_Country_Boundary.shp` = geoBoundaries gbOpen MAR ADM0 (ODbL 1.0). Alle 47.001 Stützpunkte liegen mit 0 m Abstand auf dieser Grenze, die `shapeID` ist gleich. Nicht bekannt ist nur, wie der Ausschnitt in QGIS gemacht wurde (wo die Küste beginnt und endet). | Nr. 69, 111 |

**Früher ebenfalls hier, seit 05.11.2026 nach den Quellen aus dem Paper neu abgeleitet und gelöscht** (Originale weiter in Sciebo):
- `Wind_pot_morocco_FLH.shp` → jetzt `MCA/ki_generiert/wind_flh_grid.py` aus dem Global Wind Atlas
- `cell_flh_re.csv` → jetzt `Cost_analysis/ki_generiert/01c_cell_flh_re.py` aus den MCA-Layern für PV und Wind
