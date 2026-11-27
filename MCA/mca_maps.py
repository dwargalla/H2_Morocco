"""Fasst alle Kriterien gewichtet zum Eignungs-Score 0–100 je Zelle zusammen und zeichnet die Karten.

MCA-Endergebnis: gewichteter Eignungs-Score 2025 und 2050 plus Karten.

Liest alle Kriterien-CSVs aus ``data/interim/mca_criteria/``, skaliert sie auf 0–100
(Landwirtschaft und Stadt invertiert; Wasser und Nicht-Konflikt sind bereits
skaliert, Wasser aus ki_generiert/water_stress_aqueduct.py), gewichtet sie mit den Gewichten aus ``data/model_parameters/mca_weights.csv`` und multipliziert die
Summe mit der No-Go-Maske. Minimum und Maximum der Skalierung kommen nur aus den zulässigen
Zellen, nicht aus den No-Go-Zellen (seit 24.11.2026, Fehlerprotokoll Nr. 74).
Für 2050 ändern sich nur Landnutzung und Wasser.

Eingaben:
    data/interim/grid/grid_morocco_clear.shp
    data/raw/boundaries/morocco_Morocco_Country_Boundary.shp
    data/model_parameters/mca_weights.csv   Gewichte (Hauptkriterien und Straßenklassen)
    data/interim/mca_criteria/results_*.csv   alle Kriterien (PV, Wind, Erreichbarkeit, Landwirtschaft,
                            Stadt, Industrie, ländlich, Wasser, Nicht-Konflikt, No-Go)

Ausgaben:
    results/mca/results_mca_morocco_2025_2050.csv   Spalten MCA_Morocco_2025, MCA_Morocco_2050
    results/figures/mca/mca_morocco_{2025,2050,diff}.{png,pdf}
    results/figures/mca/pie_chart_weights.{png,pdf}

Hinweise:
    - Gewichte und Tortendiagramm kommen aus ``mca_weights.csv`` (bis 06.11.2026 fest im Code,
      das Tortendiagramm mit abweichenden Werten, Fehlerprotokoll Nr. 26). Wasser ist seit
      27.11.2026 ein Kriterium (Wasserstress nach Aqueduct), vorher im Diagramm in Grund- und
      Oberflächenwasser zu je halbem Gewicht geteilt.
    - Die Straßengewichte werden über den Spaltennamen von results_accessibility.csv zugeordnet.
    - ``plt.show()`` blockiert ohne grafische Oberfläche (``MPLBACKEND=Agg`` setzen).
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python mca_maps.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import pandas as pd
import matplotlib.pyplot as plt
import geopandas as gpd
import contextily as cx
import matplotlib.colors as mcolors
import os
from dotenv import load_dotenv

from h2morocco.utils import read_mca_weights

# Min-Max_scale-funtion
# Minimum und Maximum kommen nur aus den zulässigen Zellen (allowed = True). No-Go-Zellen
# bestimmen die Skala also nicht mit (Fehlerprotokoll Nr. 74). Ihr Wert kann außerhalb
# von 0–1 liegen, wird aber später mit der No-Go-Maske ohnehin auf 0 gesetzt.
def min_max_scale(df, allowed):
    """Skaliert jede Spalte linear auf 0–1 (Minimum → 0, Maximum → 1 der zulässigen Zellen)."""
    low = df[allowed].min()
    high = df[allowed].max()
    return (df - low)/(high - low)

def inverted_min_max_scale(df, allowed):
    """Skaliert jede Spalte invertiert auf 0–1 (Maximum → 0, Minimum → 1 der zulässigen Zellen)."""
    return min_max_scale(-df, allowed)

# Kriterien, die sich bis 2050 ändern, bekommen für beide Jahre dieselben Grenzen (Minimum und
# Maximum über 2025 und 2050 zusammen). So sind die Punkte beider Jahre direkt vergleichbar
# (Fehlerprotokoll Nr. 28; bis 24.11.2026 hatte jedes Jahr seine eigene Skala).
def min_max_scale_both_years(df_2025, df_2050, allowed):
    """Skaliert 2025 und 2050 linear auf 0–1 mit Minimum und Maximum über beide Jahre (zulässige Zellen)."""
    both_years = pd.concat([df_2025[allowed], df_2050[allowed]])
    low = both_years.min()
    high = both_years.max()
    return (df_2025 - low)/(high - low), (df_2050 - low)/(high - low)

def inverted_min_max_scale_both_years(df_2025, df_2050, allowed):
    """Wie min_max_scale_both_years, aber invertiert (Maximum → 0, Minimum → 1)."""
    return min_max_scale_both_years(-df_2025, -df_2050, allowed)

# Grid morocco
gdf_morocco_boundary    = gpd.read_file('../data/raw/boundaries/morocco_Morocco_Country_Boundary.shp').to_crs("EPSG:32629")
gdf_mca_morocco_2025 = gpd.read_file('../data/interim/grid/grid_morocco_clear.shp').to_crs("EPSG:32629")
gdf_mca_morocco_2050 = gdf_mca_morocco_2025.copy()

# weights: from data/model_parameters/mca_weights.csv (criterion -> weight)
dict_weights_category = read_mca_weights('main')    # main criteria
dict_weights_roads = read_mca_weights('roads')      # road classes within accessibility

# Read results
    # 2025
df_pv_yeald = pd.read_csv('../data/interim/mca_criteria/results_pv_yeald.csv')
df_wind_flh = pd.read_csv('../data/interim/mca_criteria/results_wind_flh.csv')
df_accessibility = pd.read_csv('../data/interim/mca_criteria/results_accessibility.csv')
df_agriculture = pd.read_csv('../data/interim/mca_criteria/results_agriculture.csv')
df_urban = pd.read_csv('../data/interim/mca_criteria/results_urban.csv')
df_industrie = pd.read_csv('../data/interim/mca_criteria/results_industrie.csv')
df_rural = pd.read_csv('../data/interim/mca_criteria/results_rural.csv')
df_water = pd.read_csv('../data/interim/mca_criteria/results_water_stress.csv')
df_non_conflict_areas = pd.read_csv('../data/interim/mca_criteria/results_non_conflict_areas.csv')

df_nogo_zones = pd.read_csv('../data/interim/mca_criteria/results_nogo_zones.csv')

    # 2050
df_agriculture_2050 = pd.read_csv('../data/interim/mca_criteria/results_agriculture_2050.csv')
df_urban_2050 = pd.read_csv('../data/interim/mca_criteria/results_urban_2050.csv')
df_rural_2050 = pd.read_csv('../data/interim/mca_criteria/results_rural_2050.csv')
df_water_2050 = pd.read_csv('../data/interim/mca_criteria/results_water_stress_2050.csv')

# Scale results.
# Water and non conflict already scored (Wasser: feste Aqueduct-Klassen, 2025 und 2050 direkt vergleichbar)
allowed = df_nogo_zones['NoGo'] == 1     # zulässige Zellen, nur sie bestimmen Minimum und Maximum

    # PV Yeald and wind flh. If high, then high score.
    # Zellen ohne Daten (Wert 0, nur Splitterzellen am Rand) bestimmen die Skala nicht mit
    # und bekommen 0 Punkte (Fehlerprotokoll Nr. 24; bis 24.11.2026 war ihre 0 das Minimum).
has_pv_data = df_pv_yeald.iloc[:, 0] > 0
df_pv_yeald = min_max_scale(df_pv_yeald, allowed & has_pv_data).clip(lower=0)*100

has_wind_data = df_wind_flh.iloc[:, 0] > 0
df_wind_flh = min_max_scale(df_wind_flh, allowed & has_wind_data).clip(lower=0)*100

    # Accessibility. If high, then high score
df_accessibility = min_max_scale(df_accessibility, allowed)
df_accessibility = df_accessibility*100*pd.Series(dict_weights_roads)    # weight per road class, matched by column name

ds_accessibility_sum = df_accessibility.sum(axis=1).astype(float)

    # Agriculture, area share of agricultural land. If high, then low score
df_agriculture, df_agriculture_2050 = inverted_min_max_scale_both_years(df_agriculture, df_agriculture_2050, allowed)
df_agriculture, df_agriculture_2050 = df_agriculture*100, df_agriculture_2050*100

    # Urban areas, area share of urban land. If high, then low score
df_urban, df_urban_2050 = inverted_min_max_scale_both_years(df_urban, df_urban_2050, allowed)
df_urban, df_urban_2050 = df_urban*100, df_urban_2050*100

    # Industrie, area share of industrial land. If high, then high score
df_industrie = min_max_scale(df_industrie, allowed)*100

    # Rural areas, area share of rural land. If high, then high score
df_rural, df_rural_2050 = min_max_scale_both_years(df_rural, df_rural_2050, allowed)
df_rural, df_rural_2050 = df_rural*100, df_rural_2050*100

# Results 2025
dict_results = {'avg_pv_yeald': df_pv_yeald.values.flatten(), 
                         'avg_windpower': df_wind_flh.values.flatten(), 
                         'accessibility': ds_accessibility_sum.values.flatten(),
                         'agricultural_land_share': df_agriculture.values.flatten(),
                         'urban_zone_share': df_urban.values.flatten(),
                         'industrial_zone_share': df_industrie.values.flatten(),
                         'rural_zone_share': df_rural.values.flatten(),
                         'water_stress': df_water.values.flatten(),
                         'non_conflict_areas': df_non_conflict_areas.values.flatten()}
df_results = pd.DataFrame(dict_results)

df_weighted_results = df_results*dict_weights_category
df_mca_morocco = df_weighted_results.sum(axis = 1) * df_nogo_zones['NoGo']
df_mca_morocco.name = 'MCA_Morocco'

gdf_mca_morocco_2025['Hydrogen_potential'] = df_mca_morocco

# Results 2050
dict_results_2050 = {'avg_pv_yeald': df_pv_yeald.values.flatten(), 
                         'avg_windpower': df_wind_flh.values.flatten(), 
                         'accessibility': ds_accessibility_sum.values.flatten(),
                         'agricultural_land_share': df_agriculture_2050.values.flatten(),
                         'urban_zone_share': df_urban_2050.values.flatten(),
                         'industrial_zone_share': df_industrie.values.flatten(),
                         'rural_zone_share': df_rural_2050.values.flatten(),
                         'water_stress': df_water_2050.values.flatten(),
                         'non_conflict_areas': df_non_conflict_areas.values.flatten()}
df_results_2050 = pd.DataFrame(dict_results_2050)

df_weighted_results_2050 = df_results_2050*dict_weights_category
df_mca_morocco_2050 = df_weighted_results_2050.sum(axis = 1) * df_nogo_zones['NoGo']
df_mca_morocco_2050.name = 'MCA_Morocco'

gdf_mca_morocco_2050['Hydrogen_potential'] = df_mca_morocco_2050

# Results export (csv)
df_mca = pd.concat([df_mca_morocco, df_mca_morocco_2050], axis=1)
df_mca.columns = ['MCA_Morocco_2025', 'MCA_Morocco_2050']
df_mca.to_csv('../results/mca/results_mca_morocco_2025_2050.csv', index=False)

### MAPS ###

# Hintergrundkarte: CARTO-Kacheln brauchen einen API-Key (CARTO_API_KEY in H2_Morocco/.env)
load_dotenv('../.env')
if not os.getenv('CARTO_API_KEY'):
    raise SystemExit('CARTO_API_KEY fehlt: .env.example nach .env kopieren und Key eintragen.')
basemap = cx.providers.CartoDB.Positron(apikey=os.getenv('CARTO_API_KEY'))

theme_rating = 'viridis'     # perzeptuell gleichmäßig; gut geeignet = gelb (bis 24.11.2026 'jet_r', Fehlerprotokoll Nr. 84)
theme_diff   = 'RdBu'      # rot = schlechter, blau = besser, weiß = keine Änderung

# No-Go-Zellen werden in allen Karten schwarz gezeichnet (seit 27.11.2026, wie in den Kostenkarten).
# Dafür bekommen sie in der Kartenspalte keinen Wert; missing_kwds färbt fehlende Werte.
is_nogo_cell = df_nogo_zones['NoGo'] == 0
nogo_style = {'color': 'black'}
gdf_mca_morocco_2025['map_value'] = gdf_mca_morocco_2025['Hydrogen_potential'].where(~is_nogo_cell)
gdf_mca_morocco_2050['map_value'] = gdf_mca_morocco_2050['Hydrogen_potential'].where(~is_nogo_cell)

# Gemeinsame Farbskala für die Karten 2025 und 2050, damit gleiche Farbe gleiche Punktzahl heißt
# (nur zulässige Zellen; No-Go-Zellen sind schwarz und bestimmen die Skala nicht mit)
map_vmin = min(gdf_mca_morocco_2025['map_value'].min(), gdf_mca_morocco_2050['map_value'].min())
map_vmax = max(gdf_mca_morocco_2025['map_value'].max(), gdf_mca_morocco_2050['map_value'].max())

# Map MCA 2025
fig, ax = plt.subplots(figsize=(15, 10))
gdf_morocco_boundary.plot(ax=ax, edgecolor='black', facecolor="none", linewidth=1)
gdf_mca_morocco_2025.plot(ax=ax, cmap = theme_rating, vmin=map_vmin, vmax=map_vmax, column= 'map_value', legend=True, legend_kwds={"label": "Relative hydrogen potential", "orientation": "vertical"},
                          missing_kwds=nogo_style)
cx.add_basemap(ax, crs=gdf_mca_morocco_2025.crs, source=basemap)
plt.axis('off')
cbar_ax = fig.axes[-1]
cbar_ax.tick_params(labelsize=14)
cbar_ax.yaxis.label.set_size(20)
plt.tight_layout()
plt.savefig("../results/figures/mca/mca_morocco_2025.png", format="png", dpi=300, bbox_inches='tight', pad_inches=0)
plt.savefig("../results/figures/mca/mca_morocco_2025.pdf", format="pdf", bbox_inches='tight', pad_inches=0)
plt.show()

# Map MCA 2050
fig, ax = plt.subplots(figsize=(15, 10))
gdf_morocco_boundary.plot(ax=ax, edgecolor='black', facecolor="none", linewidth=1)
gdf_mca_morocco_2050.plot(ax=ax, cmap = theme_rating, vmin=map_vmin, vmax=map_vmax, column= 'map_value', legend=True, legend_kwds={"label": "Relative hydrogen potential", "orientation": "vertical"},
                          missing_kwds=nogo_style)
cx.add_basemap(ax, crs=gdf_mca_morocco_2050.crs, source=basemap)
plt.axis('off')
cbar_ax = fig.axes[-1]
cbar_ax.tick_params(labelsize=14)
cbar_ax.yaxis.label.set_size(20)
plt.tight_layout()
plt.savefig("../results/figures/mca/mca_morocco_2050.png", format="png", dpi=300, bbox_inches='tight', pad_inches=0)
plt.savefig("../results/figures/mca/mca_morocco_2050.pdf", format="pdf", bbox_inches='tight', pad_inches=0)
plt.show()

    #Difference
gdf_mca_morocco_diff = gpd.GeoDataFrame(geometry=gdf_mca_morocco_2025.geometry, crs = gdf_mca_morocco_2025.crs,
                                               data = gdf_mca_morocco_2050['Hydrogen_potential'] - gdf_mca_morocco_2025['Hydrogen_potential'])

# No-Go-Zellen schwarz wie in den anderen Karten; zulässige Zellen ohne Änderung sind weiß (0)
gdf_mca_morocco_diff['Hydrogen_potential'] = gdf_mca_morocco_diff['Hydrogen_potential'].where(~is_nogo_cell)
# Symmetrische Skala um 0, damit Zellen mit positiver Änderung nicht abgeschnitten werden
# (bis 24.11.2026 vmax = 0, Fehlerprotokoll Nr. 84)
max_change = gdf_mca_morocco_diff['Hydrogen_potential'].abs().max()
print(f"MCA-Änderung 2050 − 2025: min {gdf_mca_morocco_diff['Hydrogen_potential'].min():.2f}, "
      f"max {gdf_mca_morocco_diff['Hydrogen_potential'].max():.2f} Punkte (in die Bildunterschrift)")

# Map MCA diff
fig, ax = plt.subplots(figsize=(15, 10))
gdf_morocco_boundary.plot(ax=ax, edgecolor='black', facecolor="none", linewidth=1)
gdf_mca_morocco_diff.plot(ax=ax, vmin=-max_change, vmax=max_change, cmap=theme_diff, column= 'Hydrogen_potential', legend=True,
                          legend_kwds={"label": "Relative change in hydrogen potential", "orientation": "vertical"},
                          missing_kwds=nogo_style)
cx.add_basemap(ax, crs=gdf_mca_morocco_2025.crs, source=basemap)
plt.axis('off')
cbar_ax = fig.axes[-1]
cbar_ax.tick_params(labelsize=14)
cbar_ax.yaxis.label.set_size(20)
plt.tight_layout()
plt.savefig("../results/figures/mca/mca_morocco_diff.png", format="png", dpi=300, bbox_inches='tight', pad_inches=0)
plt.savefig("../results/figures/mca/mca_morocco_diff.pdf", format="pdf", bbox_inches='tight', pad_inches=0)
plt.show()

# Pie chart of weights (values from mca_weights.csv, labels in English for the paper)
df_weights = pd.read_csv('../data/model_parameters/mca_weights.csv')
df_weights = df_weights[df_weights['group'] == 'main']

colors_by_criterion = {'water_stress': 'deepskyblue', 'non_conflict_areas': 'lightcoral',
                       'industrial_zone_share': 'orange', 'avg_windpower': 'limegreen',
                       'accessibility': 'plum', 'avg_pv_yeald': 'yellow', 'rural_zone_share': 'sandybrown',
                       'agricultural_land_share': 'green', 'urban_zone_share': 'gray'}

labels, sizes, colors = [], [], []
for _, row in df_weights.iterrows():
    labels.append(row['label_en'])
    sizes.append(row['weight'] * 100)
    colors.append(colors_by_criterion[row['criterion']])

fig, ax = plt.subplots(figsize=(10, 6))
wedges, texts, autotexts = ax.pie(
    sizes,
    labels=None,  # Keine Labels an den Tortenstücken
    colors=colors,
    startangle=90,
    autopct='%1.2f%%',
    counterclock=False
)
ax.axis('equal')
ax.legend(wedges, labels, title="Criteria", bbox_to_anchor=(1, 0.5), loc="center left", 
          fontsize=14, title_fontsize=16)
plt.subplots_adjust(left=0.05, right=0.75)

# Shift the percentages of the two smallest slices (last in the list) outwards, so they do not overlap
autotexts[-2].set_position((1.2 * autotexts[-2].get_position()[0], 1.2 * autotexts[-2].get_position()[1]))
autotexts[-1].set_position((1.3 * autotexts[-1].get_position()[0], 1.3 * autotexts[-1].get_position()[1]))

for autotext in autotexts:
    autotext.set_fontsize(12)  # z.B. 16, nach Wunsch anpassen

plt.tight_layout()
plt.savefig("../results/figures/mca/pie_chart_weights.png", format="png", dpi=300, bbox_inches='tight', pad_inches=0)
plt.savefig("../results/figures/mca/pie_chart_weights.pdf", format="pdf", bbox_inches='tight', pad_inches=0)
plt.show()