"""Berechnet aus den Stundenprofilen die PV- und Wind-Volllaststunden jedes Referenzpunkts.

Schritt 1b der Kostenanalyse: Volllaststunden der Referenzpunkte aus den Profilen.

**KI-generiert:** erstellt mit Claude (Claude Code) am 05.11.2026, Übersicht in
``ki_generiert/README.md``.

Summiert die stündlichen Profile einer 1-kW-Anlage über das Jahr. Das Ergebnis
sind die Volllaststunden je Standort, für PV und Wind getrennt.

Eingaben:
    data/interim/re_profiles/era5_pv_wind_electricity.csv   stündliche Profile aus ERA5
                                                            (00d_era5_convert_to_pv_and_wind_profiles.py),
                                                            Spalten electricity_{PV,Wind}_i

Ausgaben:
    data/interim/re_profiles/flh_re.csv                 FLH_PV, FLH_Wind für die Standorte 0–49

Hinweise:
    - Seit 18.11.2026 aus ERA5 statt aus renewables.ninja
      (``data/raw/renewables_ninja/pv_wind_electricity.csv``). Im Ninja-Altbestand gehören
      Profile und Orte nicht zusammen (Fehlerprotokoll Nr. 41); die ERA5-Profile sind je
      Punkt auf den Global Wind Atlas kalibriert, den auch die Zellen nutzen (Nr. 4).
    - Die 50 Standorte sind die Punkte im Blatt PV_Punkte von ``PV_WIND_50_Punkte.xlsx``.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python 01b_flh_re.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import pandas as pd

N_POINTS = 50   # Anzahl der Standorte, die das Kostenmodell nutzt

df_electricity = pd.read_csv('../../data/interim/re_profiles/era5_pv_wind_electricity.csv', index_col=0)
ds_annual_sum = df_electricity.sum()   # kWh je kW installierter Leistung = Volllaststunden

df_flh = pd.DataFrame({
    'FLH_PV':   [ds_annual_sum[f'electricity_PV_{i}'] for i in range(N_POINTS)],
    'FLH_Wind': [ds_annual_sum[f'electricity_Wind_{i}'] for i in range(N_POINTS)],
})
df_flh.to_csv('../../data/interim/re_profiles/flh_re.csv', index=False)
