"""Rechnet die ERA5-Wetterdaten der 50 Referenzpunkte in stündliche PV- und Windprofile um.

**KI-generiert:** erstellt mit Claude (Claude Code) am 18.11.2026, Übersicht in
``ki_generiert/README.md``.

Ergebnis ist je Punkt die Stromerzeugung einer 1-kW-Anlage für jede Stunde des Jahres
(= Kapazitätsfaktor), im selben Spaltenformat wie die renewables.ninja-Datei. Der Wind ist
auf den Global Wind Atlas abgestimmt, den auch die MCA und die Zuordnung in 04 nutzen:
gleiche Nabenhöhe (100 m), gleicher Rotordurchmesser (136 m) wie dessen Turbine der
Klasse IEC III, und dieselben Jahres-Volllaststunden je Zelle.

Vorgehen Wind:
    1. Windgeschwindigkeit in 100 m aus den ERA5-Komponenten u100 und v100. ERA5 liefert
       genau die Nabenhöhe des Windatlas, eine Hochrechnung auf eine andere Höhe entfällt.
    2. Leistungskurve eines Windparks: Kurve der Vestas V126-3,45 MW (windpowerlib),
       auf den Rotor von 136 m umgerechnet, dann geglättet (in einem Park hat nicht jede
       Anlage denselben Wind).
    3. Kalibrierung auf den Global Wind Atlas: Die Windgeschwindigkeit jeder Stunde wird
       mit einem festen Faktor je Punkt multipliziert, so dass die Volllaststunden des
       Jahres dem Atlaswert der Rasterzelle entsprechen, in der der Punkt liegt.
    4. Parkverluste: Der Atlas liefert Bruttowerte einer einzelnen Turbine. Das kalibrierte
       Profil wird mit (1 − wind_park_losses) aus model_parameters.csv multipliziert
       (15 %, Lee & Fields 2021; seit 25.11.2026, Fehlerprotokoll Nr. 117).

Vorgehen PV:
    1. Globalstrahlung aus ERA5 (ssrd) in W/m².
    2. Aufteilung in direkte und diffuse Strahlung und Umrechnung auf ein Modul mit
       35° Neigung nach Süden (pvlib).
    3. Modulleistung mit Temperatureinfluss (Lufttemperatur t2m), minus Systemverluste
       (pv_system_losses aus model_parameters.csv, 10 %).

Eingaben:
    data/interim/re_profiles/era5_reference_points.nc   aus 00c_era5_sample_reference_points.py
    data/interim/layers/Wind_pot_morocco_FLH.shp         Wind-Volllaststunden je Zelle aus dem
                                                         Global Wind Atlas (MCA/ki_generiert/wind_flh_grid.py)

Ausgaben:
    data/interim/re_profiles/era5_pv_wind_electricity.csv
        8760 Zeilen; Spalten electricity_PV_0, electricity_Wind_0, …, electricity_PV_49,
        electricity_Wind_49 wie in pv_wind_electricity.csv (renewables.ninja)
    data/interim/re_profiles/era5_reference_points_summary.csv
        je Punkt: ID, Koordinaten, Volllaststunden PV und Wind (vor und nach Kalibrierung),
        Atlaswert der Zelle, Kalibrierfaktor

Hinweise:
    - Global Wind Atlas v3: Kapazitätsfaktoren für drei Turbinen mit 100 m Nabenhöhe und
      Rotordurchmesser 112 / 126 / 136 m (IEC I / II / III). Das Modell nutzt IEC III.
    - Eine Kurve mit 136 m Rotor und 3,45 MW ist in windpowerlib nicht enthalten. Die V126
      hat dieselbe Nennleistung; ihre Kurve wird mit dem Verhältnis der Rotorflächen
      (136/126)² hochgerechnet und bei 3,45 MW gekappt. Das ist eine Näherung.
    - Glättung der Parkkurve nach Staffell & Pfenninger (2016): Gauß-Verteilung mit
      Standardabweichung 0,6 + 0,2 · Windgeschwindigkeit. Der Windatlas rechnet mit einer
      einzelnen Turbine; die Jahressumme gleicht die Kalibrierung an, die Glättung bestimmt
      nur, wie sich die Leistung über die Stunden verteilt.
    - Die Verluste (PV und Wind) kommen aus model_parameters.csv; die übrigen Einstellungen
      (Nabenhöhe, Turbine, Neigung) stehen als Konstanten oben im Skript.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten:
      ``python 00d_era5_convert_to_pv_and_wind_profiles.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pvlib
import xarray as xr
from windpowerlib import WindTurbine
from windpowerlib.power_curves import smooth_power_curve

from h2morocco.utils import read_model_parameters

points_file = Path('../../data/interim/re_profiles/era5_reference_points.nc')
wind_atlas_file = Path('../../data/interim/layers/Wind_pot_morocco_FLH.shp')
profiles_file = Path('../../data/interim/re_profiles/era5_pv_wind_electricity.csv')
summary_file = Path('../../data/interim/re_profiles/era5_reference_points_summary.csv')

# Wind: wie die Turbine IEC III des Global Wind Atlas; PV: wie früher in 01_re_data.py (renewables.ninja)
HUB_HEIGHT = 100                 # Nabenhöhe [m], wie Global Wind Atlas und ERA5 (u100, v100)
RATED_POWER = 3.45e6             # Nennleistung [W]
ROTOR_DIAMETER = 136             # Rotordurchmesser [m], Turbine IEC III des Global Wind Atlas
REFERENCE_TURBINE = 'V126/3450'  # Kurve aus windpowerlib, gleiche Nennleistung, Rotor 126 m
REFERENCE_ROTOR_DIAMETER = 126   # [m]
PV_TILT = 35                     # Modulneigung [°]
PV_AZIMUTH = 180                 # Ausrichtung [°], 180 = Süden
model_parameters = read_model_parameters()
PV_SYSTEM_LOSSES = model_parameters['pv_system_losses', 2025]    # Systemverluste PV [-]
WIND_PARK_LOSSES = model_parameters['wind_park_losses', 2025]    # Parkverluste Wind [-], Atlas ist brutto
PV_TEMPERATURE_COEFFICIENT = -0.004   # Leistungsverlust je °C über 25 °C [1/°C]
TOLERANCE_FULL_LOAD_HOURS = 0.01      # Kalibrierung endet, sobald die Abweichung zum Atlas kleiner ist [h]

era5 = xr.open_dataset(points_file)
number_of_points = era5.sizes['point']
hours = pd.DatetimeIndex(era5['valid_time'].values)
print(f'ERA5 für {number_of_points} Punkte und {len(hours)} Stunden gelesen')


# ---------------------------------------------------------------------------
# Wind
# ---------------------------------------------------------------------------

# Schritt 1: Windgeschwindigkeit in Nabenhöhe (100 m) aus Ost- und Nordkomponente
wind_speed_hub = np.hypot(era5['u100'].values, era5['v100'].values)      # Matrix Stunden × Punkte [m/s]

# Schritt 2: Leistungskurve des Windparks
reference_curve = WindTurbine(hub_height=HUB_HEIGHT, turbine_type=REFERENCE_TURBINE).power_curve
rotor_area_ratio = (ROTOR_DIAMETER / REFERENCE_ROTOR_DIAMETER) ** 2
single_turbine_power = np.minimum(reference_curve['value'].values * rotor_area_ratio, RATED_POWER)

park_curve = smooth_power_curve(reference_curve['wind_speed'], pd.Series(single_turbine_power),
                                standard_deviation_method='Staffell_Pfenninger')
park_curve_wind_speed = park_curve['wind_speed'].values
park_curve_capacity_factor = park_curve['value'].values / RATED_POWER


def wind_capacity_factor(wind_speed):
    """Kapazitätsfaktor (0–1) für jede Windgeschwindigkeit, abgelesen aus der Parkkurve."""
    return np.interp(wind_speed, park_curve_wind_speed, park_curve_capacity_factor, left=0, right=0)


# Schritt 3: Atlaswert der Zelle, in der jeder Punkt liegt
point_locations = gpd.GeoDataFrame(
    {'point': range(number_of_points)},
    geometry=gpd.points_from_xy(era5['point_longitude'].values, era5['point_latitude'].values),
    crs='EPSG:4326',
)
wind_atlas_cells = gpd.read_file(wind_atlas_file)
point_locations = point_locations.to_crs(wind_atlas_cells.crs)
# nächste Zelle; liegt der Punkt in einer Zelle, ist der Abstand 0
point_in_cell = gpd.sjoin_nearest(point_locations, wind_atlas_cells[['FLH_wind', 'geometry']], how='left')
point_in_cell = point_in_cell.drop_duplicates(subset='point').sort_values('point')
atlas_full_load_hours = point_in_cell['FLH_wind'].values

# Kalibrierfaktor je Punkt suchen
wind_profiles = np.zeros_like(wind_speed_hub)
calibration_factors = np.zeros(number_of_points)
for point in range(number_of_points):
    speed = wind_speed_hub[:, point]
    target = atlas_full_load_hours[point]

    # Mehr Wind bringt nur bis zu einem Punkt mehr Volllaststunden, danach schalten die
    # Anlagen bei Sturm ab. Deshalb zuerst den Faktor mit den meisten Volllaststunden suchen.
    trial_factors = np.arange(0.3, 4.0, 0.01)
    trial_full_load_hours = []
    for factor in trial_factors:
        trial_full_load_hours.append(wind_capacity_factor(speed * factor).sum())
    highest_useful_factor = trial_factors[int(np.argmax(trial_full_load_hours))]

    # Der Atlaswert muss zwischen kleinstem Faktor und bestem Faktor liegen, sonst findet die
    # Suche keinen passenden Wert
    if not trial_full_load_hours[0] <= target <= max(trial_full_load_hours):
        raise SystemExit(f'Punkt {point}: Atlaswert {target:.0f} h ist mit der Parkkurve nicht erreichbar '
                         f'({trial_full_load_hours[0]:.0f}–{max(trial_full_load_hours):.0f} h möglich).')

    # Dann zwischen 0,3 und diesem Faktor den passenden Wert suchen (Intervall halbieren),
    # bis die Volllaststunden höchstens TOLERANCE_FULL_LOAD_HOURS vom Atlaswert abweichen
    lower, upper = 0.3, highest_useful_factor
    middle = (lower + upper) / 2
    full_load_hours = wind_capacity_factor(speed * middle).sum()
    while abs(full_load_hours - target) > TOLERANCE_FULL_LOAD_HOURS:
        if full_load_hours < target:
            lower = middle
        else:
            upper = middle
        middle = (lower + upper) / 2
        full_load_hours = wind_capacity_factor(speed * middle).sum()

    calibration_factors[point] = middle
    wind_profiles[:, point] = wind_capacity_factor(speed * middle)

wind_full_load_hours_uncalibrated = wind_capacity_factor(wind_speed_hub).sum(axis=0)
wind_full_load_hours_gross = wind_profiles.sum(axis=0)    # = Atlaswert, noch ohne Parkverluste

# Schritt 4: Parkverluste. Der Atlas rechnet brutto (eine Turbine, ohne Abschattung, Ausfälle,
# elektrische Verluste); jede Stunde wird deshalb um denselben Anteil gekürzt.
wind_profiles = wind_profiles * (1 - WIND_PARK_LOSSES)


# ---------------------------------------------------------------------------
# PV
# ---------------------------------------------------------------------------

# ERA5-Strahlung ist über die Stunde vor dem Zeitstempel aufsummiert; der Sonnenstand
# wird deshalb für die Mitte dieser Stunde berechnet.
hour_middles = hours - pd.Timedelta(minutes=30)

pv_profiles = np.zeros((len(hours), number_of_points))
for point in range(number_of_points):
    latitude = float(era5['point_latitude'].values[point])
    longitude = float(era5['point_longitude'].values[point])

    global_irradiance = era5['ssrd'].values[:, point] / 3600            # J/m² je Stunde → W/m²
    air_temperature = era5['t2m'].values[:, point] - 273.15             # K → °C

    sun = pvlib.solarposition.get_solarposition(hour_middles, latitude, longitude)
    split = pvlib.irradiance.erbs(global_irradiance, sun['zenith'], hour_middles)
    module_irradiance = pvlib.irradiance.get_total_irradiance(
        PV_TILT, PV_AZIMUTH, sun['apparent_zenith'], sun['azimuth'],
        split['dni'], global_irradiance, split['dhi'],
    )['poa_global'].fillna(0)

    module_temperature = pvlib.temperature.faiman(module_irradiance, air_temperature)
    module_power = pvlib.pvsystem.pvwatts_dc(module_irradiance, module_temperature,
                                             pdc0=1.0, gamma_pdc=PV_TEMPERATURE_COEFFICIENT)
    pv_profiles[:, point] = np.clip(module_power.values * (1 - PV_SYSTEM_LOSSES), 0, 1)


# ---------------------------------------------------------------------------
# Speichern
# ---------------------------------------------------------------------------

# Stundenprofile im selben Format wie pv_wind_electricity.csv (renewables.ninja)
profiles = pd.DataFrame(index=hours)
for point in range(number_of_points):
    profiles[f'electricity_PV_{point}'] = pv_profiles[:, point]
    profiles[f'electricity_Wind_{point}'] = wind_profiles[:, point]
profiles.to_csv(profiles_file)

summary = pd.DataFrame({
    'point': range(number_of_points),
    'point_id': era5['point_id'].values,
    'latitude': era5['point_latitude'].values,
    'longitude': era5['point_longitude'].values,
    'FLH_PV': pv_profiles.sum(axis=0),
    'FLH_Wind_uncalibrated': wind_full_load_hours_uncalibrated,
    'FLH_Wind_atlas_cell': atlas_full_load_hours,
    'FLH_Wind_gross': wind_full_load_hours_gross,
    'FLH_Wind': wind_profiles.sum(axis=0),
    'wind_speed_factor': calibration_factors,
})
summary.to_csv(summary_file, index=False)
era5.close()

largest_gap = np.abs(summary['FLH_Wind_gross'] - summary['FLH_Wind_atlas_cell']).max()
print(f'PV: Volllaststunden {summary["FLH_PV"].min():.0f}–{summary["FLH_PV"].max():.0f} h')
print(f'Wind: Volllaststunden netto {summary["FLH_Wind"].min():.0f}–{summary["FLH_Wind"].max():.0f} h '
      f'(Parkverluste {WIND_PARK_LOSSES:.0%}), größte Abweichung brutto zum Atlas {largest_gap:.0f} h')
print(f'Kalibrierfaktor Windgeschwindigkeit: Median {np.median(calibration_factors):.2f}, '
      f'Spanne {calibration_factors.min():.2f}–{calibration_factors.max():.2f}')
print(f'Gespeichert: {profiles_file.resolve()}')
print(f'Gespeichert: {summary_file.resolve()}')
