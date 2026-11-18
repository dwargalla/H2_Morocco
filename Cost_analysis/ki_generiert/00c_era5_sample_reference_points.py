"""Liest die ERA5-Stundenwerte an den 50 Referenzpunkten der Kostenanalyse aus.

**KI-generiert:** erstellt mit Claude (Claude Code) am 18.11.2026, Übersicht in
``ki_generiert/README.md``.

Die Kostenanalyse rechnet mit 50 Referenzpunkten (Blatt ``PV_Punkte``, dieselben Orte
und dieselbe Reihenfolge wie die renewables.ninja-Profile 0–49). Dieses Skript holt für
jeden dieser Punkte alle ERA5-Variablen für jede Stunde aus der zusammengefügten
ERA5-Datei. Es wird nur ausgelesen, nicht in Strom umgerechnet.

Vorgehen:
    1. Koordinaten der 50 Punkte aus der Excel-Datei lesen.
    2. Für jeden Punkt die vier umliegenden ERA5-Gitterpunkte (Abstand 0,25°) nach
       Entfernung gewichten (bilineare Interpolation) und so den Wert am Punkt bilden.
    3. Ergebnis mit Punkt-ID und Koordinaten speichern.

Eingaben:
    data/interim/era5/era5_morocco.nc            aus 00b_era5_merge_months.py
    data/raw/renewables/PV_WIND_50_Punkte.xlsx   Blatt PV_Punkte (ID, Latitude, Longitude)

Ausgaben:
    data/interim/re_profiles/era5_reference_points.nc
        Dimensionen: valid_time (Stunden) × point (0–49)
        Variablen wie in ERA5: ssrd, fdir, tisr, ssr [J/m² je Stunde], u100, v100, u10, v10 [m/s],
        fsr [m], t2m [K]; dazu je Punkt point_id, latitude, longitude

Hinweise:
    - Die Reihenfolge der Punkte entspricht Zeile 0–49 im Blatt PV_Punkte und damit den
      Profilen electricity_PV_0 … _49 bzw. electricity_Wind_0 … _49.
    - Die Umrechnung in PV- und Windleistung (Nabenhöhe, Parkkurve, Kalibrierung auf den
      Global Wind Atlas) folgt in einem eigenen Skript.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten:
      ``python 00c_era5_sample_reference_points.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


from pathlib import Path

import pandas as pd
import xarray as xr

era5_file = Path('../../data/interim/era5/era5_morocco.nc')
points_file = Path('../../data/raw/renewables/PV_WIND_50_Punkte.xlsx')
output_file = Path('../../data/interim/re_profiles/era5_reference_points.nc')

# Schritt 1: Koordinaten der 50 Referenzpunkte
reference_points = pd.read_excel(points_file, sheet_name='PV_Punkte')
print(f'{len(reference_points)} Referenzpunkte gelesen')

# Schritt 2: ERA5 an den Punkten auslesen (bilinear aus den vier umliegenden Gitterpunkten).
# Breiten und Längen als eigene Achse "point", damit xarray je Punkt einen Wert liefert
# und nicht alle Kombinationen aus Breite und Länge.
point_latitudes = xr.DataArray(reference_points['Latitude'].values, dims='point')
point_longitudes = xr.DataArray(reference_points['Longitude'].values, dims='point')

era5 = xr.open_dataset(era5_file)
era5_at_points = era5.interp(latitude=point_latitudes, longitude=point_longitudes, method='linear')

# Kontrolle: liegt jeder Punkt innerhalb des ERA5-Ausschnitts? (sonst wären die Werte leer)
missing_values = era5_at_points['t2m'].isnull().any(dim='valid_time')
if missing_values.any():
    outside = reference_points.loc[missing_values.values, 'ID'].tolist()
    raise SystemExit(f'Punkte außerhalb des ERA5-Ausschnitts: {outside}')

# Schritt 3: Punkt-ID und Koordinaten mitspeichern, damit die Zuordnung eindeutig bleibt
era5_at_points = era5_at_points.assign_coords(
    point=range(len(reference_points)),
    point_id=('point', reference_points['ID'].tolist()),   # als einfache Liste, sonst kann NetCDF den Text nicht speichern
)
era5_at_points = era5_at_points.rename({'latitude': 'point_latitude', 'longitude': 'point_longitude'})

output_file.parent.mkdir(parents=True, exist_ok=True)
era5_at_points.to_netcdf(output_file)
era5.close()

number_of_hours = era5_at_points.sizes['valid_time']
print(f'ERA5 an {len(reference_points)} Punkten ausgelesen: {number_of_hours} Stunden, '
      f'{len(era5_at_points.data_vars)} Variablen')
print(f'Gespeichert: {output_file.resolve()}')
