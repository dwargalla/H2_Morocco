"""Wie water_net.py, aber für 2050: weniger Wasser durch den Klimawandel, mehr Verbrauch.

MCA-Kriterium Wasser 2050: Wasser-Score 0–100 je Zelle unter Klimawandel.

1. Bildet die klimatische Wasserbilanz CWB = Niederschlag − PET 2050 als
   Verschneidung der beiden Projektions-Layer und speichert sie.
2. Senkt das Gesamtdargebot 2050 gegenüber 2025 um 24,6 % (Vierte Nationale
   Mitteilung Marokkos 2021, Mittel aus optimistischem und pessimistischem
   Szenario) und verteilt den Rückgang proportional zu CWB × Fläche auf die Zellen.
3. Berechnet den Score wie water_net.py (50 % Dargebot, 50 % Überschuss nach
   Abzug des Verbrauchs 2050), skaliert mit den 2025-Maxima als Referenz.
   Küstenzellen erhalten 100.
4. Für die Kostenanalyse zusätzlich Grund- und Oberflächenwasser 2050 je Zelle
   getrennt: Gesamtmengen ebenfalls −24,6 % gegenüber 2025, Rückgang
   nach CWB × Fläche verteilt, negative Werte auf 0, danach auf die Gesamtmenge
   zurückskaliert (Block aus Commit 0ff553c wiederhergestellt).

Eingaben:
    data/interim/grid/grid_morocco_clear.shp
    data/raw/climate/Precipitation_morocco_2050_corr.shp   (Spalte Precipitat)
    data/raw/climate/PET_morocco_2050_corr.shp             (Spalte PET)
    data/raw/origin_unknown/morocco_coast_line.shp
    data/interim/water/water_availability_{sw,gw}.csv
    data/interim/water/Water_Consumption_{2025,2050}.csv

Ausgaben:
    data/interim/water/cwb.shp                                   klimatische Wasserbilanz (für MapScripts/water_maps.py)
    data/interim/mca_criteria/results_water_res_availabil_2050.csv   eine Spalte, zeilengleich mit dem Raster
    data/interim/water/water_availability_{gw,sw}_2050.csv       Wasser 2050 je Zelle [Mio. m³] für 04

Hinweise:
    - Bis 23.11.2026 war das Dargebot 2050 absolut gesetzt (8.535 bzw. 1.636 und
      6.899 Mio. m³/a nach Hellegers et al. 2013), auf eine andere Basis bezogen:
      −62 % statt −34 % (Fehlerprotokoll Nr. 116). Jetzt relativ zu 2025.
    - Der Rückgang belastet gerade die trockensten Zellen am stärksten (F-23).
    - Schritt 4 verteilt anders als Schritt 2 (getrennt nach Grund- und
      Oberflächenwasser, ohne negative Werte). MCA und Kostenanalyse rechnen
      2050 also mit unterschiedlichem Wasser (Fehlerprotokoll Nr. 36, 77).
      Gegen die alten Dateien der Kostenanalyse geprüft (05.11.2026):
      Oberflächenwasser exakt, Grundwasser max. 0,0007 Mio. m³ daneben.
    - Doppelte Schleifen ohne räumlichen Index, läuft sehr lange.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python water_forecast.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import geopandas as gpd
import pandas as pd
import numpy as np

gdf_grid = gpd.read_file('../data/interim/grid/grid_morocco_clear.shp')

# Precipitation and PET data
# Source: Gumus et al. 2024, J. Environ. Manage. 367, 122019, Fig. 3 (p. 7):
# panel Near Future 2025-2050, SSP2-4.5; values are class midpoints (see Annahmen.md)
gdf_precipitation   = gpd.read_file('../data/raw/climate/Precipitation_morocco_2050_corr.shp').to_crs('EPSG:32629')
gdf_pet             = gpd.read_file('../data/raw/climate/PET_morocco_2050_corr.shp').to_crs('EPSG:32629')

gdf_coast = gpd.read_file('../data/raw/origin_unknown/morocco_coast_line.shp').to_crs("EPSG:32629")        
df_water_2025_sw    = pd.read_csv('../data/interim/water/water_availability_sw.csv')
df_water_2025_gw    = pd.read_csv('../data/interim/water/water_availability_gw.csv')
df_water_consumption_2025 = pd.read_csv('../data/interim/water/Water_Consumption_2025.csv')
df_water_consumption_2050 = pd.read_csv('../data/interim/water/Water_Consumption_2050.csv')
ds_water_ges_2025        = (+ df_water_2025_gw['water_availability_gw[MCM]']  
                       + df_water_2025_sw['water_availability_sw[MCM]'])

list_geoms  = []
list_values = []
for i in range(len(gdf_precipitation)):
    for j in range(len(gdf_pet)):
        if gdf_precipitation.geometry[i].intersects(gdf_pet.geometry[j]):
            geom    = gdf_precipitation.geometry[i].intersection(gdf_pet.geometry[j])
            value   = gdf_precipitation.at[i,'Precipitat'] - gdf_pet.at[j, 'PET']
            list_values.append(value)
            list_geoms.append(geom)

gdf_cwb = gpd.GeoDataFrame(geometry=list_geoms, data={'CWB':list_values}, crs=gdf_precipitation.crs)
gdf_cwb.to_file('../data/interim/water/cwb.shp', driver='ESRI Shapefile')

# Rückgang bis 2050: Vierte Nationale Mitteilung Marokkos an die UNFCCC (Royaume du Maroc 2021),
# Zahlen des Wasserministeriums (MEME 2020). Oberflächenwasser 1945–2018: 18.157 Mio. m³/a
# (S. 163, Abb. 69), 2050: 14.555 (optimistisch) bzw. 12.811 Mio. m³/a (pessimistisch) (S. 165).
# Genommen wird das Mittel beider Szenarien. Für das Grundwasser gibt es keine offizielle
# Projektion; es bekommt denselben Rückgang (Fehlerprotokoll Nr. 116).
SW_REFERENCE_MCM        = 18157
SW_2050_OPTIMISTIC_MCM  = 14555
SW_2050_PESSIMISTIC_MCM = 12811
FACTOR_2050 = (SW_2050_OPTIMISTIC_MCM + SW_2050_PESSIMISTIC_MCM) / 2 / SW_REFERENCE_MCM   # 0,754 = −24,6 %

water_supply_2025   = ds_water_ges_2025.sum()                   #MCM
water_supply_2050   = water_supply_2025 * FACTOR_2050          #MCM
water_loss_2050     = water_supply_2025 - water_supply_2050 #MCM, is positiv but loss --> x MCM water of loss > 1 --> water withdrawl

list_cwb_cell       = [] 
for i in range(len(gdf_grid)):
    cwb_cell = 0
    for j in range(len(gdf_cwb)):
        if gdf_grid.geometry[i].intersects(gdf_cwb.geometry[j]):
            area_cell_in_gdf_cwb    = (gdf_grid.geometry[i].intersection(gdf_cwb.geometry[j])).area
            cwb_cell                += gdf_cwb.at[j,'CWB'] * area_cell_in_gdf_cwb   #Is always negativ mm*m^2
        if j == len(gdf_cwb)-1:
            list_cwb_cell.append(cwb_cell)

df_cwb_cell = pd.DataFrame(data={'CWP_zell':list_cwb_cell}) #CWB for each cell 

# Wasser 2050 für die Kostenanalyse, getrennt nach Grund- und Oberflächenwasser
# Rückgang wie oben (FACTOR_2050), getrennt für beide Wasserarten
gw_2025 = df_water_2025_gw['water_availability_gw[MCM]']
sw_2025 = df_water_2025_sw['water_availability_sw[MCM]']

gw_in_2050 = gw_2025.sum() * FACTOR_2050   # MCM
cwb_gw = df_cwb_cell['CWP_zell'].where(gw_2025 != 0, 0)    # Zellen ohne Grundwasser verlieren keins
gw_cell_2050 = (gw_2025 - (cwb_gw/cwb_gw.sum()) * (gw_2025.sum() - gw_in_2050)).clip(lower=0)
gw_cell_2050 = (gw_cell_2050/gw_cell_2050.sum()) * gw_in_2050

sw_in_2050 = sw_2025.sum() * FACTOR_2050   # MCM
sw_cell_2050 = (sw_2025 - (df_cwb_cell['CWP_zell']/df_cwb_cell['CWP_zell'].sum()) * (sw_2025.sum() - sw_in_2050)).clip(lower=0)
sw_cell_2050 = (sw_cell_2050/sw_cell_2050.sum()) * sw_in_2050

gw_cell_2050.rename('water_availability_gw[MCM]').to_csv('../data/interim/water/water_availability_gw_2050.csv')
sw_cell_2050.rename('water_availability_sw[MCM]').to_csv('../data/interim/water/water_availability_sw_2050.csv')
df_total_loss_water_cell = (df_cwb_cell['CWP_zell']/df_cwb_cell['CWP_zell'].sum()) * water_loss_2050    #Is positiv, Anteil_zelle_loss * Gesamtloss = Zellenloss
df_water_cell_2050 = ds_water_ges_2025 - df_total_loss_water_cell    #Pos or neg water in each cell

# Score for 2050
ds_water_res_2025 = (- df_water_consumption_2025['Water_Consumption[BCM]'] * 10**9 
            + df_water_2025_gw['water_availability_gw[MCM]'] *10**6 
            + df_water_2025_sw['water_availability_sw[MCM]'] *10**6)
ds_water_res_2050 = (- df_water_consumption_2050['Water_Consumption[BCM]'] * 10**9 
            + df_water_cell_2050 *10**6)

# 50/50 between Wateravailability and Wateravailability residual
ds_water_res = ds_water_res_2050.copy()
ds_water_avail = df_water_cell_2050.copy()

ds_water_res.loc[ds_water_res <= 0] = 0
ds_water_res.loc[ds_water_res > 0] = ((ds_water_res.loc[ds_water_res > 0] - ds_water_res.loc[ds_water_res > 0].min())/
                              (ds_water_res_2025.max() - ds_water_res.loc[ds_water_res > 0].min())) * 50                 #2025 as benchmark

ds_water_avail.loc[ds_water_avail <= 0] = 0
ds_water_avail.loc[ds_water_avail > 0] = ((ds_water_avail.loc[ds_water_avail > 0] - ds_water_avail.loc[ds_water_avail > 0].min())/
                              (ds_water_ges_2025.max() - ds_water_avail.loc[ds_water_avail > 0].min())) * 50                 #2025 as benchmark

ds_water_50_50 = ds_water_avail + ds_water_res

    # Cost = 100, negativ values = 0, positiv values min-max scale
list_water = []
for i in range(len(gdf_grid)):
    cell = gdf_grid.geometry[i]
    # Küstenzelle: Abstand zur Küstenlinie höchstens 1 m. Ein reiner Berührungstest (intersects)
    # hängt bei zwei Zellen von Rundungen ab (Abstand ~1e-11 m, Fehlerprotokoll Nr. 111).
    cell_at_coast = gdf_coast.distance(cell) <= 1    # [m]
    
    if any(cell_at_coast):
        score = 100
    else:
        score = ds_water_50_50[i]

    list_water.append(score)

df_water = pd.DataFrame(data = list_water)

df_water.to_csv('../data/interim/mca_criteria/results_water_res_availabil_2050.csv', index=False)