"""Fügt die ERA5-Monatsdateien zu einem einzigen Datensatz zusammen (eine Datei, alle Monate und Variablen).

**KI-generiert:** erstellt mit Claude (Claude Code) am 18.11.2026, Übersicht in
``ki_generiert/README.md``.

``00_era5_download.py`` lädt ERA5 monatsweise herunter. Dieses Skript hängt alle
vorhandenen Monate zeitlich aneinander und speichert sie als eine NetCDF-Datei.
An den Werten ändert sich nichts.

Eingaben:
    data/raw/era5/era5_morocco_YYYY_MM.nc     ERA5 hourly data on single levels, je Monat,
                                              64 × 69 Gitterpunkte (0,25°), 10 Variablen

Ausgaben:
    data/interim/era5/era5_morocco.nc          alle Monate in einer Datei, Zeitachse ``valid_time``

Hinweise:
    - Variablen und Einheiten wie im Original: ssrd, fdir, tisr, ssr [J/m² je Stunde],
      u100, v100, u10, v10 [m/s], fsr [m], t2m [K].
    - Es werden alle Dateien im Ordner genommen, auch mehrere Jahre. Fehlende Monate
      werden nicht ergänzt, das Skript gibt aber aus, welcher Zeitraum enthalten ist.
    - Gespeichert wird komprimiert (zlib) wie die Originale, daher etwa so groß wie alle
      Monatsdateien zusammen (2019: rund 0,58 GB). Dauer etwa 25 s, kurzzeitig 2,6 GB RAM.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python 00b_era5_merge_months.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


from pathlib import Path

import xarray as xr

input_folder = Path('../../data/raw/era5')
output_file = Path('../../data/interim/era5/era5_morocco.nc')

# Alle Monatsdateien in zeitlicher Reihenfolge (der Dateiname enthält Jahr und Monat)
month_files = sorted(input_folder.glob('era5_morocco_*.nc'))
if len(month_files) == 0:
    raise SystemExit(f'Keine ERA5-Dateien in {input_folder} gefunden.')

# Jeden Monat öffnen und in einer Liste sammeln
months = []
for month_file in month_files:
    months.append(xr.open_dataset(month_file))

# Alle Monate entlang der Zeitachse aneinanderhängen
era5 = xr.concat(months, dim='valid_time')

# Komprimiert speichern wie die Originaldateien
compression = {}
for variable_name in era5.data_vars:
    compression[variable_name] = {'zlib': True, 'complevel': 4}

output_file.parent.mkdir(parents=True, exist_ok=True)
# engine='netcdf4' ausdrücklich, sonst lange HDF5-Fehlermeldungen (Fehlerprotokoll Nr. 23)
era5.to_netcdf(output_file, encoding=compression, engine='netcdf4')

for month in months:
    month.close()

# Kontrolle: welcher Zeitraum steckt in der Datei?
first_hour = str(era5['valid_time'].values[0])[:16]
last_hour = str(era5['valid_time'].values[-1])[:16]
number_of_hours = era5.sizes['valid_time']
print(f'{len(month_files)} Monatsdateien zusammengefügt: {first_hour} bis {last_hour}, '
      f'{number_of_hours} Stunden, {len(era5.data_vars)} Variablen')
print(f'Gespeichert: {output_file.resolve()}')
