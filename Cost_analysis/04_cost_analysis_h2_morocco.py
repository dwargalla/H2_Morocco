"""Hauptmodell: Wasserstoffkosten (LCOH) eines 100-MW-Elektrolyseurs für jede Zelle.

Schritt 4 der Kostenanalyse: Wasserstoffkosten je Rasterzelle für 2025 und 2050 (Hauptmodell).

Betrachtet einen 100-MW-PEM-Elektrolyseur. Ablauf:
    1. Abstände aller Zellen untereinander (7219 × 7219) und zum nächsten
       Industriehafen berechnen.
    2. Jahreskosten für Elektrolyseur, PV, Wind, Stromübertragung (HGÜ-Freileitung
       je km plus Konverterstation an beiden Enden) und H2-Pipeline (je km) berechnen. Alle Annahmen
       (CAPEX, OPEX, Lebensdauer, Zins, Quellen) stehen in
       data/model_parameters/model_parameters.csv.
    3. Jeder Zelle den repräsentativen Standort zuordnen, dessen (FLH_PV,
       FLH_Wind) ihren eigenen Werten am nächsten liegt. Der Abstand wird in
       €/MW/a gemessen: Volllaststunden mal LCOE je Technologie (lcoe_pv,
       lcoe_wind aus model_parameters.csv), je Szenariojahr eigene Zuordnung.
    4. Für jede Bedarfszelle die günstigste Produktionszelle wählen
       (Strom + Elektrolyse + Netz über die Entfernung + Pipeline zum Hafen).
       Übertragungsverluste erhöhen den Strombedarf am Erzeugungsort.
       Eigenversorgung (Distanz 0) kostet kein Netz.
    5. Wasserkosten addieren: 13 kg Wasser je kg H2, bezogen in der Reihenfolge
       Oberflächenwasser → Grundwasser → Entsalzung (nur Küste) → Transport aus
       der nächsten Zelle mit Wasser. Verfügbar ist nur, was nach Abzug des
       heutigen bzw. künftigen Verbrauchs übrig bleibt (seit 23.11.2026,
       Fehlerprotokoll Nr. 42). Die genutzte Quelle wird je Zelle gespeichert.

Eingaben:
    data/model_parameters/model_parameters.csv               Annahmen und Literaturwerte (über h2morocco.utils)
    data/interim/grid/grid_morocco_clear.shp
    data/raw/infrastructure/industrial_ports_morocco_{2025,2050}.shp
    data/interim/re_profiles/data_re_flh_electrolyzer_{2025,2050}.shp   aus 03_assignment_re_data.py (Auslegung je Jahr)
    data/interim/re_profiles/flh_re.csv                     aus ki_generiert/01b_flh_re.py
    data/interim/re_profiles/cell_flh_re.csv                FLH_PV, FLH_Wind je Zelle, aus ki_generiert/01c_cell_flh_re.py
    data/raw/origin_unknown/morocco_coast_line.shp
    data/interim/water/water_availability_{sw,gw}{,_2050}.csv   aus water_exploitable_{sw,gw}.py bzw. water_forecast.py
    data/interim/water/Water_Consumption_{2025,2050}.csv         aus water_consumption.py

Ausgaben (je Lauf ein neuer Ordner, siehe h2morocco/runs.py):
    results/runs/<Datum>_<Uhrzeit>_<Commit>[-dirty]_cost/
        results_cost_2025.csv, results_cost_2050.csv   je Zelle: Produktionszelle, FLH,
                                 Kostenanteile (Wasser, Elektrolyse, EE, Netz, Pipeline),
                                 Gesamtpreis in €/MWh_H2, Wasserquelle und Transportweg des Wassers
        run_info.json, model_parameters.csv, changes.patch, FLH_electrolyzer_{2025,2050}.csv
                                 Codestand, Parameter und Auslegung dieses Laufs
    Optional: --note "was geändert wurde"
    Die Übersichtsfolie entsteht nicht mehr hier, sondern in compare_mca_cost.py (Schritt in main.ipynb).

Hinweise:
    - Die Distanzmatrix und ihre Sortierung brauchen mehrere GB Arbeitsspeicher.
    - Seit 05.11.2026 behoben (Korrekturplan): F-04 (PV/Wind-Leistung in % als MW
      gelesen), F-05 (Konverter auch bei Distanz 0), F-07 (PV-Jahreskosten mit CAPEX
      statt OPEX).
    - Lesart: Ergebnis je Zelle = Standortpotenzial für ein einzelnes 100-MW-Projekt.
      Netzkosten nach Danish Energy Agency (2025) für große HGÜ-Leitungen (4.000 MW) und
      Konverterstationen (1.500–2.000 MW), verstanden als Anteil des Projekts an gemeinsamer
      Infrastruktur. Wechselstrom wurde geprüft und weggelassen (Kosten kaum anders,
      Fehlerprotokoll Nr. 63). Eine eigene 100-MW-Leitung wäre je MW etwa viermal so teuer
      (Fehlerprotokoll Nr. 63); Elektrolyse am Erzeugungsort fehlt als Option (Nr. 44).
    - Annahme Konglomerat auch für die H2-Pipeline: Das Projekt ist an eine gemeinsame
      Sammelleitung angeschlossen und zahlt den spezifischen Preis einer 1,7-GW_H2-Leitung
      (untere Grenze der Quelle Galimova et al. 2023, 2050 auf 1,7 GW umgerechnet). Eine
      eigene 60-MW-Leitung wäre je MW etwa 4,5-mal so teuer (Fehlerprotokoll Nr. 49).
      Kompressionsstrom und Transportverluste der Pipeline sind bewusst nicht enthalten.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python 04_cost_analysis_h2_morocco.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import argparse
import shutil

import geopandas as gpd
import numpy as np
import pandas as pd

from h2morocco.runs import new_run_dir
from h2morocco.utils import annuity_factor, read_model_parameters

# Jeder Lauf bekommt einen eigenen Ordner in results/runs/ (Datum, Uhrzeit, Commit).
# Optional eine Notiz, was geändert wurde:  python 04_cost_analysis_h2_morocco.py --note "CAPEX Elektrolyseur DEA"
parser = argparse.ArgumentParser()
parser.add_argument('--note', default='', help='kurze Beschreibung, was in diesem Lauf geändert wurde')
run_dir = new_run_dir('cost', note=parser.parse_args().note, script='04_cost_analysis_h2_morocco.py')
print(f'Laufordner: {run_dir}')


############################################################
# 1. Annahmen aus data/model_parameters/model_parameters.csv
############################################################
# Alle Werte, Einheiten und Quellen stehen in der CSV.
# model_parameters['name'] enthält die Werte für beide Jahre; [[2025, 2050]] legt die Reihenfolge fest,
# in der sie den beiden Variablen links zugewiesen werden.
model_parameters = read_model_parameters()

    # Allgemein (für 2025 und 2050 gleich, daher nur der Wert für 2025)
discount_rate               = model_parameters['discount_rate', 2025]               # [–]
electrolyzer_capacity       = model_parameters['electrolyzer_capacity', 2025]       # [MW]
h2_lower_heating_value      = model_parameters['h2_lower_heating_value', 2025]      # [kWh/kg]
electrolysis_water_demand   = model_parameters['electrolysis_water_demand', 2025]   # [kg Wasser / kg H2]
pv_lifetime                 = model_parameters['pv_lifetime', 2025]                 # [a]
wind_lifetime               = model_parameters['wind_lifetime', 2025]               # [a]
transmission_lifetime       = model_parameters['transmission_lifetime', 2025]       # [a] HGÜ-Leitung und Konverter
dc_line_loss_per_100km      = model_parameters['dc_line_loss_per_100km', 2025]      # [1/(100 km)]
substation_loss             = model_parameters['substation_loss', 2025]             # [–] je Konverterstation
h2_pipeline_lifetime        = model_parameters['h2_pipeline_lifetime', 2025]        # [a]

    # Elektrolyse
electrolyzer_efficiency_2025,   electrolyzer_efficiency_2050   = model_parameters['electrolyzer_efficiency'][[2025, 2050]]    # [–]
electrolyzer_capex_2025,        electrolyzer_capex_2050        = model_parameters['electrolyzer_capex'][[2025, 2050]]         # [€/MW]
electrolyzer_opex_share_2025,   electrolyzer_opex_share_2050   = model_parameters['electrolyzer_opex_share'][[2025, 2050]]    # [1/a]
electrolyzer_lifetime_2025,     electrolyzer_lifetime_2050     = model_parameters['electrolyzer_lifetime'][[2025, 2050]]      # [a]
    # PV
pv_capex_2025,                  pv_capex_2050                  = model_parameters['pv_capex'][[2025, 2050]]                   # [€/MWp]
pv_opex_share_2025,             pv_opex_share_2050             = model_parameters['pv_opex_share'][[2025, 2050]]              # [1/a]
    # Wind
wind_capex_2025,                wind_capex_2050                = model_parameters['wind_capex'][[2025, 2050]]                 # [€/MW]
wind_opex_share_2025,           wind_opex_share_2050           = model_parameters['wind_opex_share'][[2025, 2050]]            # [1/a]
    # LCOE: Gewichte für die Zuordnung Zelle → Referenzpunkt
lcoe_pv_2025,                   lcoe_pv_2050                   = model_parameters['lcoe_pv'][[2025, 2050]]                    # [€/MWh]
lcoe_wind_2025,                 lcoe_wind_2050                 = model_parameters['lcoe_wind'][[2025, 2050]]                  # [€/MWh]
    # Stromübertragung per HGÜ (Danish Energy Agency 2025)
dc_line_capex_2025,             dc_line_capex_2050             = model_parameters['dc_line_capex'][[2025, 2050]]              # [€/km/MW]
dc_substation_capex_2025,       dc_substation_capex_2050       = model_parameters['dc_substation_capex'][[2025, 2050]]        # [€/MW] je Leitungsende
transmission_opex_share_2025,   transmission_opex_share_2050   = model_parameters['transmission_opex_share'][[2025, 2050]]    # [1/a]
    # H2-Pipeline
h2_pipeline_capex_2025,         h2_pipeline_capex_2050         = model_parameters['h2_pipeline_capex'][[2025, 2050]]          # [€/km/MW_h2]
h2_pipeline_opex_share_2025,    h2_pipeline_opex_share_2050    = model_parameters['h2_pipeline_opex_share'][[2025, 2050]]     # [1/a]
    # Wasser
water_surface_cost_2025,        water_surface_cost_2050        = model_parameters['water_surface_cost'][[2025, 2050]]         # [€/m³]
water_ground_cost_2025,         water_ground_cost_2050         = model_parameters['water_ground_cost'][[2025, 2050]]          # [€/m³]
water_desalination_cost_2025,   water_desalination_cost_2050   = model_parameters['water_desalination_cost'][[2025, 2050]]    # [€/m³]
water_transport_cost_2025,      water_transport_cost_2050      = model_parameters['water_transport_cost'][[2025, 2050]]       # [€/m³/km]


############################################################
# 2. Eingangsdaten
############################################################
    # Raster
gdf_grid                    = gpd.read_file('../data/interim/grid/grid_morocco_clear.shp').to_crs("EPSG:32629")
cell_centroids              = gdf_grid.geometry.centroid
    # Industrial ports
    # Source: OSM, via QGIS
gdf_ports_2025              = gpd.read_file("../data/raw/infrastructure/industrial_ports_morocco_2025.shp").to_crs(gdf_grid.crs)
gdf_ports_2050              = gpd.read_file("../data/raw/infrastructure/industrial_ports_morocco_2050.shp").to_crs(gdf_grid.crs)
    # Repräsentative Standorte (Referenzpunkte) aus 02_FLH_el.py (PyPSA):
    # FLH Elektrolyseur, PV- und Windleistung
    # Je Szenariojahr eine eigene Auslegung (02 optimiert mit den Kosten des Jahres)
gdf_ref_points_2025         = gpd.read_file('../data/interim/re_profiles/data_re_flh_electrolyzer_2025.shp').to_crs(gdf_grid.crs)
gdf_ref_points_2050         = gpd.read_file('../data/interim/re_profiles/data_re_flh_electrolyzer_2050.shp').to_crs(gdf_grid.crs)
pv_capacity_2025            = gdf_ref_points_2025['PV_ratio']   * electrolyzer_capacity   # [MW] je Referenzpunkt
wind_capacity_2025          = gdf_ref_points_2025['Wind_ratio'] * electrolyzer_capacity   # [MW] je Referenzpunkt
pv_capacity_2050            = gdf_ref_points_2050['PV_ratio']   * electrolyzer_capacity   # [MW] je Referenzpunkt
wind_capacity_2050          = gdf_ref_points_2050['Wind_ratio'] * electrolyzer_capacity   # [MW] je Referenzpunkt
df_ref_points_flh           = pd.read_csv('../data/interim/re_profiles/flh_re.csv')    # FLH PV und Wind je Referenzpunkt
df_cell_flh                 = pd.read_csv('../data/interim/re_profiles/cell_flh_re.csv')      # FLH PV und Wind je Zelle
    # Küste und Wasserverfügbarkeit je Zelle [Mio. m³]
gdf_coast                   = gpd.read_file('../data/raw/origin_unknown/morocco_coast_line.shp').to_crs("EPSG:32629")
df_surface_water_2025       = pd.read_csv('../data/interim/water/water_availability_sw.csv')
df_ground_water_2025        = pd.read_csv('../data/interim/water/water_availability_gw.csv')
df_surface_water_2050       = pd.read_csv('../data/interim/water/water_availability_sw_2050.csv')
df_ground_water_2050        = pd.read_csv('../data/interim/water/water_availability_gw_2050.csv')
    # Wasserverbrauch je Zelle [Mrd. m³ → Mio. m³]
water_use_2025              = pd.read_csv('../data/interim/water/Water_Consumption_2025.csv')['Water_Consumption[BCM]'] * 1000
water_use_2050              = pd.read_csv('../data/interim/water/Water_Consumption_2050.csv')['Water_Consumption[BCM]'] * 1000


def water_left_after_use(surface_water, ground_water, water_use):
    """Wasser, das nach Abzug des Verbrauchs übrig bleibt [Mio. m³] (Fehlerprotokoll Nr. 42).

    Der Verbrauch wird zuerst vom Oberflächenwasser abgezogen, der Rest vom Grundwasser.
    """
    surface_left = (surface_water - water_use).clip(lower=0)
    ground_left  = (ground_water - (water_use - surface_water).clip(lower=0)).clip(lower=0)
    return surface_left, ground_left


surface_water_left_2025, ground_water_left_2025 = water_left_after_use(
    df_surface_water_2025['water_availability_sw[MCM]'], df_ground_water_2025['water_availability_gw[MCM]'], water_use_2025)
surface_water_left_2050, ground_water_left_2050 = water_left_after_use(
    df_surface_water_2050['water_availability_sw[MCM]'], df_ground_water_2050['water_availability_gw[MCM]'], water_use_2050)


############################################################
# 3. Geometrie: Küstenzellen und Entfernungen
############################################################
# Küstenzelle: Abstand zur Küstenlinie höchstens 1 m. Ein reiner Berührungstest (intersects)
# hängt bei zwei Zellen von Rundungen ab (Abstand ~1e-11 m, Fehlerprotokoll Nr. 111).
is_coastal_cell = gdf_grid.distance(gdf_coast.union_all()) <= 1    # [m]
coastal_cells   = is_coastal_cell[is_coastal_cell == True].index

# Distance all cells to all cells
list_distance = []
for i in range(len(gdf_grid)):
    list_distance.append(cell_centroids.distance(cell_centroids[i]))

df_distance_km = pd.DataFrame(list_distance)
df_distance_km = df_distance_km / 1000  # Convert to km

# Für jede Zelle alle anderen Zellen nach Entfernung sortiert (für die Suche nach Wasser in der Nähe)
cells_by_distance = np.argsort(df_distance_km.values, axis=1)

# Distance all cells to ports for 2025
list_distance_ports_2025 = []
for i in range(len(gdf_grid)):
    list_distance_ports_2025.append(min(gdf_ports_2025.distance(cell_centroids[i])))

df_distance_port_km_2025 = pd.DataFrame(list_distance_ports_2025)
df_distance_port_km_2025 = df_distance_port_km_2025/1000  # Convert to km

# Distance all cells to ports for 2050
list_distance_ports_2050 = []
for i in range(len(gdf_grid)):
    list_distance_ports_2050.append(min(gdf_ports_2050.distance(cell_centroids[i])))

df_distance_port_km_2050 = pd.DataFrame(list_distance_ports_2050)
df_distance_port_km_2050 = df_distance_port_km_2050/1000  # Convert to km

# Zellen, aus denen Wasser bezogen werden kann (Oberflächen- oder Grundwasser oder Küste).
# Andere Zellen liefern 0 m³ und werden bei der Suche nach Wasser in der Nähe übersprungen.
cells_with_water_or_coast_2025 = (set(surface_water_left_2025[surface_water_left_2025 > 0].index)
                                  | set(ground_water_left_2025[ground_water_left_2025 > 0].index)
                                  | set(coastal_cells))
cells_with_water_or_coast_2050 = (set(surface_water_left_2050[surface_water_left_2050 > 0].index)
                                  | set(ground_water_left_2050[ground_water_left_2050 > 0].index)
                                  | set(coastal_cells))


############################################################
# 4. Jahreskosten je Anlage (Annuität + OPEX)
############################################################
#Electrolysis
    # 2025
electrolyzer_opex_2025        = electrolyzer_opex_share_2025 * electrolyzer_capex_2025                                                       # [€/MW/a]
electrolyzer_annuity_2025     = annuity_factor(discount_rate, electrolyzer_lifetime_2025) * electrolyzer_capacity * electrolyzer_capex_2025  # €/a
electrolyzer_annual_cost_2025 = electrolyzer_annuity_2025 + electrolyzer_opex_2025 * electrolyzer_capacity                                  # €/a
    # 2050
electrolyzer_opex_2050        = electrolyzer_opex_share_2050 * electrolyzer_capex_2050                                                       # [€/MW/a]
electrolyzer_annuity_2050     = annuity_factor(discount_rate, electrolyzer_lifetime_2050) * electrolyzer_capacity * electrolyzer_capex_2050  # €/a
electrolyzer_annual_cost_2050 = electrolyzer_annuity_2050 + electrolyzer_opex_2050 * electrolyzer_capacity                                  # €/a

# PV Cost je Referenzpunkt
    # 2025
pv_opex_2025        = pv_opex_share_2025 * pv_capex_2025                                    # [€/MWp/a]
pv_annuity_2025     = annuity_factor(discount_rate, pv_lifetime) * pv_capacity_2025 * pv_capex_2025  # €/a
pv_annual_cost_2025 = pv_annuity_2025 + pv_opex_2025 * pv_capacity_2025                     # €/a
    # 2050
pv_opex_2050        = pv_opex_share_2050 * pv_capex_2050                                    # [€/MWp/a]
pv_annuity_2050     = annuity_factor(discount_rate, pv_lifetime) * pv_capacity_2050 * pv_capex_2050  # €/a
pv_annual_cost_2050 = pv_annuity_2050 + pv_opex_2050 * pv_capacity_2050                     # €/a

# Wind Cost je Referenzpunkt
    #2025
wind_opex_2025        = wind_opex_share_2025 * wind_capex_2025                                      # [€/MW/a]
wind_annuity_2025     = annuity_factor(discount_rate, wind_lifetime) * wind_capex_2025 * wind_capacity_2025  # €/a
wind_annual_cost_2025 = wind_annuity_2025 + wind_opex_2025 * wind_capacity_2025                     # €/a
    # 2050
wind_opex_2050        = wind_opex_share_2050 * wind_capex_2050                                      # [€/MW/a]
wind_annuity_2050     = annuity_factor(discount_rate, wind_lifetime) * wind_capex_2050 * wind_capacity_2050  # €/a
wind_annual_cost_2050 = wind_annuity_2050 + wind_opex_2050 * wind_capacity_2050                     # €/a

# Store costs into df
    # 2025
gdf_ref_points_2025['Cost_pv_2025 [EUR/a]']     = pv_annual_cost_2025
gdf_ref_points_2025['Cost_wind_2025 [EUR/a]']   = wind_annual_cost_2025
gdf_ref_points_2025['Cost_re_2025 [EUR/a]']     = pv_annual_cost_2025 + wind_annual_cost_2025
    # 2050
gdf_ref_points_2050['Cost_pv_2050 [EUR/a]']     = pv_annual_cost_2050
gdf_ref_points_2050['Cost_wind_2050 [EUR/a]']   = wind_annual_cost_2050
gdf_ref_points_2050['Cost_re_2050 [EUR/a]']     = pv_annual_cost_2050 + wind_annual_cost_2050

# Stromübertragung per HGÜ: Jahreskosten (Annuität + Betrieb) je Verbindung mit Leistung des Elektrolyseurs,
# ein Anteil je km (Leitung) und ein fester Anteil (Konverterstation an jedem Ende).
def transmission_annual_costs(line_capex, substation_capex, opex_share):
    """Gibt (€/km/a, €/a) für eine Verbindung mit electrolyzer_capacity zurück."""
    factor = annuity_factor(discount_rate, transmission_lifetime) + opex_share
    return factor * line_capex * electrolyzer_capacity, factor * 2 * substation_capex * electrolyzer_capacity

dc_line_annual_cost_2025, dc_stations_annual_cost_2025 = transmission_annual_costs(dc_line_capex_2025, dc_substation_capex_2025, transmission_opex_share_2025)
dc_line_annual_cost_2050, dc_stations_annual_cost_2050 = transmission_annual_costs(dc_line_capex_2050, dc_substation_capex_2050, transmission_opex_share_2050)

#H2 Pipeline Cost (je km), ausgelegt auf die H2-Leistung
    # 2025
h2_pipeline_opex_2025    = h2_pipeline_opex_share_2025 * h2_pipeline_capex_2025                                       # €/km/MW_h2/a
h2_pipeline_annuity_2025 = (annuity_factor(discount_rate, h2_pipeline_lifetime)
                            * electrolyzer_capacity * electrolyzer_efficiency_2025 * h2_pipeline_capex_2025)                  # €/km/a
h2_pipeline_annual_cost_2025 = h2_pipeline_annuity_2025 + h2_pipeline_opex_2025 * electrolyzer_capacity * electrolyzer_efficiency_2025  # €/km/a
    # 2050
h2_pipeline_opex_2050    = h2_pipeline_opex_share_2050 * h2_pipeline_capex_2050                                       # €/km/MW_h2/a
h2_pipeline_annuity_2050 = (annuity_factor(discount_rate, h2_pipeline_lifetime)
                            * electrolyzer_capacity * electrolyzer_efficiency_2050 * h2_pipeline_capex_2050)                  # €/km/a
h2_pipeline_annual_cost_2050 = h2_pipeline_annuity_2050 + h2_pipeline_opex_2050 * electrolyzer_capacity * electrolyzer_efficiency_2050  # €/km/a


############################################################
# 5. Kosten je Zelle
############################################################
# H2-Pipeline: von jeder Zelle zum nächsten Hafen [€/a]
df_h2_pipeline_cost_2025 = df_distance_port_km_2025 * h2_pipeline_annual_cost_2025
df_h2_pipeline_cost_2050 = df_distance_port_km_2050 * h2_pipeline_annual_cost_2050

#Zuweisung der RE Quelle: jede Zelle bekommt den Referenzpunkt mit den ähnlichsten (FLH_PV, FLH_Wind).
#Abstand in €/MW/a: Unterschied der Volllaststunden mal LCOE der Technologie, damit eine Stunde PV
#und eine Stunde Wind nach ihrem Wert gewichtet werden. Die LCOE sind je Jahr verschieden,
#deshalb gibt es je Jahr eine eigene Zuordnung.
ref_flh_pv   = df_ref_points_flh['FLH_PV'].values
ref_flh_wind = df_ref_points_flh['FLH_Wind'].values

def nearest_ref_point(i, lcoe_pv, lcoe_wind):
    """Index des Referenzpunkts mit dem kleinsten LCOE-gewichteten FLH-Abstand zu Zelle i."""
    diff_pv   = (ref_flh_pv   - df_cell_flh.at[i, 'FLH_PV'])   * lcoe_pv     # [€/MW/a]
    diff_wind = (ref_flh_wind - df_cell_flh.at[i, 'FLH_Wind']) * lcoe_wind   # [€/MW/a]
    distance  = np.sqrt(diff_pv ** 2 + diff_wind ** 2)
    return np.argmin(distance)

df_cell_re_2025 = pd.DataFrame()
df_cell_re_2050 = pd.DataFrame()
for i in range(len(cell_centroids)):
    k_2025 = nearest_ref_point(i, lcoe_pv_2025, lcoe_wind_2025)
    k_2050 = nearest_ref_point(i, lcoe_pv_2050, lcoe_wind_2050)
    df_cell_re_2025.at[i, 'Cost_re_2025 [EUR/a]'] = gdf_ref_points_2025.at[k_2025, 'Cost_re_2025 [EUR/a]']
    df_cell_re_2025.at[i, 'FLH_electrolyzer']     = gdf_ref_points_2025.at[k_2025, 'FLH_electr']
    df_cell_re_2050.at[i, 'Cost_re_2050 [EUR/a]'] = gdf_ref_points_2050.at[k_2050, 'Cost_re_2050 [EUR/a]']
    df_cell_re_2050.at[i, 'FLH_electrolyzer']     = gdf_ref_points_2050.at[k_2050, 'FLH_electr']


############################################################
# 6. H2-Kosten je Bedarfszelle: günstigste Produktionszelle + Wasser
############################################################
def h2_cost_per_cell(year, electrolyzer_annual_cost, electrolyzer_efficiency, cost_re_cells, flh_cells,
                     transmission, df_h2_pipeline_cost, surface_water, ground_water, cells_with_water_or_coast,
                     water_surface_cost, water_ground_cost, water_desalination_cost, water_transport_cost):
    """H2-Kosten und Kostenanteile je Bedarfszelle für ein Jahr, als Tabelle mit einer Zeile je Zelle.

    Alle Argumente sind die Werte des Jahres ``year`` (Einheiten siehe Abschnitte 1, 4 und 5).
    ``transmission`` enthält die Jahreskosten der HGÜ-Übertragung (siehe Abschnitt 4).
    Jahresunabhängige Größen (Raster, Küste, Distanzen, electrolyzer_capacity, h2_lower_heating_value,
    electrolysis_water_demand) kommen direkt aus den Abschnitten oben.
    """
    df_results = pd.DataFrame(columns= ['index_source_cell', 'FLH_electrolyzer' ,
                                        'Water_cost [EUR/MWh_h2]', 'Electrolyzer_cost [EUR/MWh_h2]',
                                        'RE_cost [EUR/MWh_h2]', 'Distribution_cost [EUR/MWh_h2]',
                                        'Pipeline_cost [EUR/MWh_h2]', f'H2_Price_{year} [EUR/MWh_h2]',
                                        'Transmission_km', 'Water_source', 'Water_transport_km'],
                                        index=range(len(gdf_grid)))

    print(f'Beginn Schleife {year}')
    for i in range(len(gdf_grid)):
        # Fortschrittbalken:
        if i % 200 == 0:
            print(f'{year}: Berechnung für Zelle {i} von {len(gdf_grid)}')

        # HGÜ von jeder möglichen Produktionszelle j zur Zelle i [€/a].
        # Verluste: Zelle j muss 1/(1 - Verlust) so viel Strom erzeugen; Mehrkosten = EE-Kosten × Verlust/(1 - Verlust).
        distance_km = df_distance_km.iloc[:, i].to_numpy()
        loss        = 2 * substation_loss + dc_line_loss_per_100km * distance_km / 100
        grid_cost   = (transmission['dc_line'] * distance_km + transmission['dc_stations']
                       + cost_re_cells.to_numpy() * loss / (1 - loss))
        grid_cost[distance_km == 0] = 0.0      # Eigenversorgung: keine Leitung, keine Konverter, keine Verluste
        grid_cost = pd.Series(grid_cost, index=cost_re_cells.index)

        # H2-Kosten je MWh_h2 für Zelle i, wenn sie aus jeder möglichen Produktionszelle versorgt wird
        cost_per_source_cell = ((electrolyzer_annual_cost + grid_cost + cost_re_cells + df_h2_pipeline_cost.iat[i, 0])
                                /(flh_cells*electrolyzer_capacity*electrolyzer_efficiency))
        source_cell      = cost_per_source_cell.idxmin()  # günstigste Produktionszelle
        lcoh_excl_water  = cost_per_source_cell.min()     # €/MWh_h2 ohne Wasser
            # Water Costs
        h2_production_mwh = (flh_cells*electrolyzer_capacity*electrolyzer_efficiency).loc[source_cell]    # MWh_h2
        h2_kg = h2_production_mwh * 1000 / h2_lower_heating_value     # Convert MWh_h2 into kg_h2
        water_demand_m3 = h2_kg * electrolysis_water_demand           # Calculate water demand [dm^3] (1 kg water = 1 dm^3)
        water_demand_m3 = water_demand_m3 / 1000                      # Convert to m^3


        ##########################
        # Water Cost calculation #
        ##########################

        # Use at first the cheapest option for water and so on
        surface_water_used  = min(water_demand_m3, surface_water.loc[i] * 10**6)
        remaining_demand    = water_demand_m3 - surface_water_used
        water_cost          = surface_water_used * water_surface_cost
        water_source        = 'surface'      # Quelle, aus der der Bedarf zuletzt gedeckt wurde
        water_transport_km  = 0.0


        if remaining_demand > 0: # we have to use groundwater
            water_source = 'ground'
            ground_water_used = min(remaining_demand, ground_water.loc[i] * 10**6)
            remaining_demand = remaining_demand - ground_water_used
            water_cost += ground_water_used * water_ground_cost
            if remaining_demand > 0: # we have to use desalination or transport water from other cell
                cell_is_coastal = is_coastal_cell[i]    # gleicher Test wie oben (Abschnitt 3)
                if cell_is_coastal:
                    water_source = 'desalination'
                    desalinated_water = remaining_demand
                    water_cost += desalinated_water * water_desalination_cost
                else: # we have to transport water from other cell
                    water_source = 'transport'
                    for neighbour_cell in cells_by_distance[i]:
                        if neighbour_cell == i:
                            continue  # Skip the same cell
                        if neighbour_cell not in cells_with_water_or_coast:
                            continue  # Skip cells without water availability
                        distance_to_neighbour_km = df_distance_km.iat[i, neighbour_cell]
                        water_transport_km = distance_to_neighbour_km      # weiteste genutzte Zelle
                        neighbour_surface_water = min(remaining_demand,
                                                      surface_water.loc[neighbour_cell] * 10**6)
                        remaining_demand = remaining_demand - neighbour_surface_water
                        water_cost += neighbour_surface_water * water_surface_cost
                        water_from_neighbour = neighbour_surface_water
                        if remaining_demand > 0:
                            neighbour_ground_water = min(remaining_demand,
                                                         ground_water.loc[neighbour_cell] * 10**6)
                            remaining_demand = remaining_demand - neighbour_ground_water
                            water_cost += neighbour_ground_water * water_ground_cost
                            water_from_neighbour += neighbour_ground_water
                            if remaining_demand > 0:
                                neighbour_is_coastal = any(gdf_grid.geometry[neighbour_cell].intersects(gdf_coast.geometry))
                                if neighbour_is_coastal:
                                    desalinated_water = remaining_demand
                                    water_cost += desalinated_water * water_desalination_cost
                                    water_from_neighbour += desalinated_water
                                    remaining_demand = 0
                        transport_cost = distance_to_neighbour_km * water_transport_cost * water_from_neighbour  # €
                        water_cost += transport_cost
                        if remaining_demand <= 0:
                            break
        # Store results
        df_results.at[i, 'index_source_cell']                = source_cell
        df_results.at[i, 'FLH_electrolyzer']                 = flh_cells.loc[source_cell]
        df_results.at[i, 'Water_cost [EUR/MWh_h2]']          = water_cost/h2_production_mwh
        df_results.at[i, 'Electrolyzer_cost [EUR/MWh_h2]']   = electrolyzer_annual_cost/h2_production_mwh
        df_results.at[i, 'RE_cost [EUR/MWh_h2]']             = cost_re_cells.loc[source_cell]/h2_production_mwh
        df_results.at[i, 'Distribution_cost [EUR/MWh_h2]']   = grid_cost.loc[source_cell]/h2_production_mwh   # Netz inkl. Verluste
        df_results.at[i, 'Pipeline_cost [EUR/MWh_h2]']       = df_h2_pipeline_cost.iat[i, 0]/h2_production_mwh
        df_results.at[i, f'H2_Price_{year} [EUR/MWh_h2]']    = lcoh_excl_water + water_cost/h2_production_mwh
        df_results.at[i, 'Transmission_km']                  = distance_km[cost_re_cells.index.get_loc(source_cell)]
        df_results.at[i, 'Water_source']                     = water_source
        df_results.at[i, 'Water_transport_km']               = water_transport_km

    return df_results


df_results_2025 = h2_cost_per_cell(
    year                        = 2025,
    electrolyzer_annual_cost    = electrolyzer_annual_cost_2025,
    electrolyzer_efficiency     = electrolyzer_efficiency_2025,
    cost_re_cells               = df_cell_re_2025['Cost_re_2025 [EUR/a]'],
    flh_cells                   = df_cell_re_2025['FLH_electrolyzer'],
    transmission                = {'dc_line': dc_line_annual_cost_2025, 'dc_stations': dc_stations_annual_cost_2025},
    df_h2_pipeline_cost         = df_h2_pipeline_cost_2025,
    surface_water               = surface_water_left_2025,
    ground_water                = ground_water_left_2025,
    cells_with_water_or_coast   = cells_with_water_or_coast_2025,
    water_surface_cost          = water_surface_cost_2025,
    water_ground_cost           = water_ground_cost_2025,
    water_desalination_cost     = water_desalination_cost_2025,
    water_transport_cost        = water_transport_cost_2025,
)

df_results_2050 = h2_cost_per_cell(
    year                        = 2050,
    electrolyzer_annual_cost    = electrolyzer_annual_cost_2050,
    electrolyzer_efficiency     = electrolyzer_efficiency_2050,
    cost_re_cells               = df_cell_re_2050['Cost_re_2050 [EUR/a]'],
    flh_cells                   = df_cell_re_2050['FLH_electrolyzer'],
    transmission                = {'dc_line': dc_line_annual_cost_2050, 'dc_stations': dc_stations_annual_cost_2050},
    df_h2_pipeline_cost         = df_h2_pipeline_cost_2050,
    surface_water               = surface_water_left_2050,
    ground_water                = ground_water_left_2050,
    cells_with_water_or_coast   = cells_with_water_or_coast_2050,
    water_surface_cost          = water_surface_cost_2050,
    water_ground_cost           = water_ground_cost_2050,
    water_desalination_cost     = water_desalination_cost_2050,
    water_transport_cost        = water_transport_cost_2050,
)


############################################################
# 7. Ergebnisse speichern
############################################################
# Alles in den Laufordner, nichts wird überschrieben. Die Auslegung aus 02 wird mitkopiert,
# damit nachvollziehbar bleibt, mit welchen Volllaststunden gerechnet wurde.
df_results_2025.to_csv(run_dir / 'results_cost_2025.csv', index=False)
df_results_2050.to_csv(run_dir / 'results_cost_2050.csv', index=False)
for year in [2025, 2050]:
    shutil.copy2(f'../data/interim/re_profiles/FLH_electrolyzer_{year}.csv', run_dir / f'FLH_electrolyzer_{year}.csv')
print(f'Fertig: {run_dir}')