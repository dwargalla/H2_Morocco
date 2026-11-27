"""Lädt stündliche ERA5-Wetterdaten für Marokko herunter (Grundlage der PV- und Windprofile, 00b–00d).

Schritt 0 der Kostenanalyse (neu): stündliche ERA5-Wetterdaten für Marokko vom Copernicus CDS.

Lädt "ERA5 hourly data on single levels" für das Rechteck um das 10-km-Raster
(plus eine ERA5-Zelle Rand) herunter, alle Gitterpunkte, eine Anfrage je
Halbjahr, gespeichert als eine NetCDF-Datei pro Monat. Geladen werden nur die
4 Variablen, die 00d nutzt: Wind in 100 m (u, v), Globalstrahlung und
Temperatur in 2 m. Bis 23.11.2026 waren es 10 Variablen und eine Anfrage je
Monat; die Dateien für 2019 stammen noch daher.

Eingaben:
    data/interim/grid/grid_morocco_clear.shp   nur für das Rechteck

Ausgaben:
    data/raw/era5/era5_morocco_YYYY_MM.nc     ca. 20 MB pro Monat (0,25 GB pro Jahr),
                                              64 × 69 ERA5-Gitterpunkte, 4 Variablen
                                              (2019: ca. 50 MB, 10 Variablen)

Hinweise:
    - Braucht ``CDS_API_KEY`` in ``H2_Morocco/.env`` (Token von
      https://cds.climate.copernicus.eu/profile) und einmalig akzeptierte Lizenz
      für den Datensatz "ERA5 hourly data on single levels".
    - Fertige Monate werden übersprungen; ein abgebrochener Lauf kann einfach
      neu gestartet werden. Dateien entstehen erst nach vollständigem Download.
    - Dauer hängt vor allem von der CDS-Warteschlange ab (1 Jahr: Stunden,
      10 Jahre: etwa ein Tag). Rechner darf nicht in den Ruhezustand.
    - Anfragen strikt nacheinander, beim ersten Fehler bricht das Skript ab.
      Seit Oktober 2026 verlangt ECMWF sequentielle Anfragen; parallele werden
      abgelehnt („Maximum number queued requests for this dataset has been
      reached“), und wiederholt abgelehnte Anfragen können das Konto sperren
      (https://forum.ecmwf.int/t/15481). Am 23.11.2026 mit 12 parallelen
      Anfragen getestet: 30 Ablehnungen.
    - Ein Halbjahr je Anfrage, weil ein ganzes Jahr die Größengrenze des CDS
      überschreitet. So sind es 2 statt 12 Wartezeiten je Jahr.
    - Das Log zeigt mit Uhrzeit, wann eine Anfrage angenommen, gestartet und
      fertig ist.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten:
          python 00_era5_download.py 2019             ein Jahr
          python 00_era5_download.py 2015-2024        mehrere Jahre
          python 00_era5_download.py 2019 --test      nur 1 Tag, prüft Zugang
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import argparse
import math
import os
import tempfile
import zipfile
from pathlib import Path

import cdsapi
import geopandas as gpd
import xarray as xr
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent.parent
OUT_DIR = BASE / 'data' / 'raw' / 'era5'
GRID = BASE / 'data' / 'interim' / 'grid' / 'grid_morocco_clear.shp'

DATASET = 'reanalysis-era5-single-levels'
# Nur die Variablen, die 00d nutzt. Kleinere Anfragen kommen beim CDS schneller dran.
# Bis 23.11.2026 zusätzlich geladen (ungenutzt, die 2019-Dateien enthalten sie noch):
# 10m_u/v_component_of_wind, forecast_surface_roughness,
# total_sky_direct_solar_radiation_at_surface, toa_incident_solar_radiation,
# surface_net_solar_radiation.
VARIABLES = [
    # Wind
    '100m_u_component_of_wind',
    '100m_v_component_of_wind',
    # PV
    'surface_solar_radiation_downwards',             # GHI
    '2m_temperature',
]
RES = 0.25  # ERA5-Gitterweite in Grad


def bounding_box():
    """[Nord, West, Süd, Ost] um das Raster, auf das ERA5-Gitter gerundet plus eine Zelle Rand."""
    west, south, east, north = gpd.read_file(GRID).to_crs(4326).total_bounds
    return [math.ceil(north / RES) * RES + RES,
            math.floor(west / RES) * RES - RES,
            math.floor(south / RES) * RES - RES,
            math.ceil(east / RES) * RES + RES]


def parse_years(text):
    if '-' in text:
        start, end = text.split('-')
        return list(range(int(start), int(end) + 1))
    return [int(text)]


def month_file(year, month, suffix=''):
    return OUT_DIR / f'era5_morocco_{year}_{month:02d}{suffix}.nc'


def retrieve(client, area, year, months, days=None, suffix=''):
    """Lädt mehrere Monate eines Jahres in einer Anfrage und speichert sie als eine Datei je Monat."""
    request = {
        'product_type': ['reanalysis'],
        'variable': VARIABLES,
        'year': [str(year)],
        'month': [f'{m:02d}' for m in months],
        'day': days or [f'{d:02d}' for d in range(1, 32)],   # CDS lässt nicht vorhandene Tage weg
        'time': [f'{h:02d}:00' for h in range(24)],
        'area': area,
        'data_format': 'netcdf',
        'download_format': 'unarchived',
    }
    download_file = OUT_DIR / f'era5_morocco_{year}_{months[0]:02d}-{months[-1]:02d}{suffix}.part'
    client.retrieve(DATASET, request).download(str(download_file))

    # CDS liefert Momentan- (Wind, Temperatur) und Summenwerte (Strahlung) als
    # zwei NetCDF-Dateien in einem Zip; hier zusammenführen
    with tempfile.TemporaryDirectory() as unpack_dir:
        if zipfile.is_zipfile(download_file):
            with zipfile.ZipFile(download_file) as archive:
                archive.extractall(unpack_dir)
            parts = [xr.open_dataset(p) for p in sorted(Path(unpack_dir).glob('*.nc'))]
        else:
            parts = [xr.open_dataset(download_file)]
        era5 = xr.merge(parts, compat='override', join='exact').load()
        for part in parts:
            part.close()

    # Je Monat eine Datei schreiben; erst unter Zwischennamen, damit nur vollständige Dateien entstehen
    encoding = {v: {'zlib': True, 'complevel': 4} for v in era5.data_vars}
    for month in months:
        one_month = era5.sel(valid_time=era5['valid_time'].dt.month == month)
        target = month_file(year, month, suffix)
        unfinished = target.with_name(target.stem + '_unfertig.nc')
        one_month.to_netcdf(unfinished, encoding=encoding)
        unfinished.rename(target)
        print(f'fertig: {target.name} ({one_month.sizes["valid_time"]} Stunden)')
    # Download erst löschen, wenn alle Monate geschrieben sind (sonst bliebe er zum erneuten Aufteilen)
    download_file.unlink()


def main():
    parser = argparse.ArgumentParser(description='ERA5-Download für Marokko')
    parser.add_argument('years', help='Jahr (2019) oder Bereich (2015-2024)')
    parser.add_argument('--test', action='store_true',
                        help='nur 1. Januar des ersten Jahres, Ausgabe *_test.nc')
    args = parser.parse_args()

    load_dotenv(BASE / '.env')
    key = os.getenv('CDS_API_KEY')
    if not key:
        raise SystemExit('CDS_API_KEY fehlt in H2_Morocco/.env.')
    # Statusmeldungen des CDS (angenommen, läuft, fertig) mit Uhrzeit ins Log, ohne Fortschrittsbalken
    client = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=key,
                           quiet=False, progress=False)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    area = bounding_box()
    years = parse_years(args.years)
    print(f'Rechteck [N, W, S, O]: {area}')

    if args.test:
        retrieve(client, area, years[0], [1], days=['01'], suffix='_test')
        print('Test ok.')
        return

    # Ein Halbjahr je Anfrage: ein ganzes Jahr überschreitet die Größengrenze des CDS
    # (4 Variablen: Monat 17.856, Jahr 210.240, Grenze 121.000; Stand 23.11.2026)
    half_years = [(y, list(range(1, 7))) for y in years] + [(y, list(range(7, 13))) for y in years]
    half_years.sort()
    todo = [(y, months) for y, months in half_years
            if not all(month_file(y, m).exists() for m in months)]
    print(f'{len(todo)} Halbjahre zu laden, nacheinander')

    # Strikt nacheinander (Vorgabe ECMWF seit Oktober 2026). Beim ersten Fehler aufhören:
    # wiederholt abgelehnte Anfragen können zur Sperrung des Kontos führen.
    for year, months in todo:
        try:
            retrieve(client, area, year, months)
        except Exception as err:
            raise SystemExit(f'FEHLER {year}, Monate {months[0]}–{months[-1]}: {err}\n'
                             'Abgebrochen, keine weiteren Anfragen. Ursache prüfen, dann neu starten.')
    print('Alle Monate vorhanden.')


if __name__ == '__main__':
    main()
