# ki_generiert: von Claude erstellte Skripte der Kostenanalyse

Diese Skripte hat Claude (Claude Code) geschrieben, `01b` und `01c` am 05.11.2026, `00b`, `00c` und `00d` am 18.11.2026. Seit 18.11.2026 rechnet die Kostenanalyse mit den ERA5-Profilen aus `00b`–`00d` statt mit renewables.ninja. Sie laufen wie alle anderen aus ihrem eigenen Ordner und sind in `main.ipynb` eingebunden.

| Skript | Erzeugt | Aus | Prüfung |
|---|---|---|---|
| `00b_era5_merge_months.py` | `data/interim/era5/era5_morocco.nc` | `data/raw/era5/era5_morocco_YYYY_MM.nc` (aus `00_era5_download.py`) | hängt alle Monatsdateien zeitlich aneinander, Werte unverändert. 2019: 8.760 Stunden lückenlos, Juli wertgleich mit der Monatsdatei. |
| `00c_era5_sample_reference_points.py` | `data/interim/re_profiles/era5_reference_points.nc` | `data/interim/era5/era5_morocco.nc`, Koordinaten aus `PV_WIND_50_Punkte.xlsx` (Blatt `PV_Punkte`) | liest alle ERA5-Variablen an den 50 Referenzpunkten aus (bilinear), mit Punkt-ID; Reihenfolge wie die Profile 0–49. Nur Auslesen, noch keine Umrechnung in Strom. |
| `00d_era5_convert_to_pv_and_wind_profiles.py` | `data/interim/re_profiles/era5_pv_wind_electricity.csv` (Format wie `pv_wind_electricity.csv`), `era5_reference_points_summary.csv` | `era5_reference_points.nc`, Wind-Volllaststunden je Zelle `data/interim/layers/Wind_pot_morocco_FLH.shp` | Wind: wie die Turbine IEC III des Global Wind Atlas, also 100 m Nabenhöhe (ERA5 u100/v100 direkt) und 136 m Rotor (V126-Kurve auf 136 m umgerechnet), als Parkkurve geglättet (Staffell & Pfenninger), Windgeschwindigkeit je Punkt so skaliert, dass die Volllaststunden dem Atlaswert der Zelle entsprechen (Faktor 0,94–2,08, Median 1,23). PV: pvlib, 35°/Süd, 10 % Verluste, stimmt mit der Testrechnung vom 18.11.2026 überein. |
| `01b_flh_re.py` | `data/interim/re_profiles/flh_re.csv` | `data/interim/re_profiles/era5_pv_wind_electricity.csv` (seit 18.11.2026; vorher `data/raw/renewables_ninja/pv_wind_electricity.csv`) | Volllaststunden der 50 Referenzpunkte. Der Rechenteil stand vorher in `01_re_data.py`, das jetzt nur noch herunterlädt. |
| `01c_cell_flh_re.py` | `data/interim/re_profiles/cell_flh_re.csv` | PV- und Wind-Kriterium der MCA | ersetzt die QGIS-Datei unbekannter Herkunft, wie im Paper beschrieben. Die zweite Spalte ist jetzt die Wind-Volllaststunde statt `FLH_el`; der mittlere H₂-Preis steigt dadurch um rund 5 €/MWh (siehe `data/README.md`). |

Weitere KI-generierte oder von KI geänderte Dateien listet `README.md` im Hauptordner (Abschnitt „KI-generierte Dateien“).
