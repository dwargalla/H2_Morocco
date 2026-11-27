"""Bewertet je Zelle, wie stark ein neues Projekt mit der lokalen Wassernutzung konkurrieren würde.

MCA-Kriterium Wasser 2025 und 2050: Wasser-Score 0–100 je Zelle aus dem Wasserstress
nach WRI Aqueduct 4.0 (Kuzma et al. 2023).

KI-generiert (Claude, 27.11.2026). Ersetzt die eigene Wasserkette (water_exploitable_{sw,gw}.py,
water_consumption.py, water_net.py, water_forecast.py, flow_accumulation_grid.py,
irrigation_grid.py; Stand im Git-Tag ``stand-vor-aqueduct``).

Gemessen wird der Wasserstress (Entnahme ÷ verfügbares erneuerbares Wasser), nicht die
Wassermenge. Hoher Stress heißt: Das Wasser ist umkämpft, ein neuer Verbraucher konkurriert
mit Landwirtschaft und Städten. Rechenweg:

    1. Aqueduct-Bewertung des Wasserstresses je Teileinzugsgebiet, 0 (niedrig) bis 5
       (extrem hoch). 2025: ``bws_score`` (Basis 1979–2019). 2050: ``bau50_ws_x_s``
       (Szenario „business as usual“, SSP3-7.0).
    2. Wasser-Score = 100 × (5 − Bewertung) / 5, also niedriger Stress → 100, extrem hoher → 0.
    3. Klasse „arid and low water use“ hat bei Aqueduct die Bewertung 5 und bekommt damit 0 Punkte:
       Dort gibt es kein lokales Süßwasser, das ein Projekt nutzen könnte.
    4. Je Zelle der flächengewichtete Mittelwert über alle Teileinzugsgebiete, die sie
       berührt. Gebiete ohne Daten (Aqueduct „No Data“) zählen nicht mit; eine Zelle ganz
       ohne Daten bekommt 0 Punkte.
    5. Küstenzellen (Abstand zur Küstenlinie höchstens 1 m) bekommen 100, weil dort
       Meerwasserentsalzung möglich ist (wie bisher, Fehlerprotokoll Nr. 69, 111).

Eingaben:
    data/interim/grid/grid_morocco_clear.shp
    data/raw/aqueduct/Aq40_Y2023D07M05.gdb          WRI Aqueduct 4.0, Ebenen baseline_annual
                                                    und future_annual (siehe data/README.md)
    data/raw/origin_unknown/morocco_coast_line.shp

Ausgaben:
    data/interim/mca_criteria/results_water_stress.csv        Spalte water_stress_score, 2025
    data/interim/mca_criteria/results_water_stress_2050.csv   Spalte water_stress_score, 2050
    beide zeilengleich mit dem Raster

Hinweise:
    - Die Bewertung ist in Aqueduct bereits auf feste Klassengrenzen bezogen (< 10, 10–20,
      20–40, 40–80, > 80 % Entnahme am Dargebot). Deshalb gibt es hier keine Min-max-Skalierung,
      und 2025 und 2050 sind direkt vergleichbar.
    - Aqueduct bildet keine Überleitungen zwischen Einzugsgebieten ab. Die Moulouya gilt dort als
      wenig gestresst, in den offiziellen Bilanzen im Defizit (results/runs/analyse_wasser/).
    - Lizenz Aqueduct: CC BY 4.0.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python water_stress_aqueduct.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import geopandas as gpd
import pandas as pd

AQUEDUCT = '../../data/raw/aqueduct/Aq40_Y2023D07M05.gdb'
# Rechteck um Marokko und Westsahara in Grad (W, S, O, N), damit nicht die ganze Welt gelesen wird
MOROCCO_BBOX = (-17.5, 20.5, -0.9, 36.1)
NO_DATA = -9999
HIGHEST_STRESS = 5   # höchste Aqueduct-Bewertung (extrem hoch bzw. arid)

gdf_grid = gpd.read_file('../../data/interim/grid/grid_morocco_clear.shp').to_crs('EPSG:32629')
gdf_coast = gpd.read_file('../../data/raw/origin_unknown/morocco_coast_line.shp').to_crs('EPSG:32629')


def read_aqueduct(layer, column):
    """Liest eine Aqueduct-Ebene im Rechteck um Marokko und gibt Polygone mit Wasser-Score 0–100 zurück."""
    gdf = gpd.read_file(AQUEDUCT, layer=layer, columns=[column], bbox=MOROCCO_BBOX)
    gdf = gdf[gdf[column] != NO_DATA]
    gdf = gdf.dropna(subset=[column])
    gdf['water_stress_score'] = 100 * (HIGHEST_STRESS - gdf[column]) / HIGHEST_STRESS
    return gdf[['water_stress_score', 'geometry']].to_crs(gdf_grid.crs)


def score_per_cell(gdf_aqueduct):
    """Flächengewichteter Mittelwert des Wasser-Scores je Zelle; Zellen ohne Daten bekommen 0."""
    gdf_cells = gdf_grid[['geometry']].copy()
    gdf_cells['cell'] = range(len(gdf_cells))
    pieces = gpd.overlay(gdf_cells, gdf_aqueduct, how='intersection', keep_geom_type=True)
    pieces['area'] = pieces.geometry.area
    pieces['score_times_area'] = pieces['water_stress_score'] * pieces['area']

    sums = pieces.groupby('cell')[['score_times_area', 'area']].sum()
    score = sums['score_times_area'] / sums['area']

    # Eine Zeile je Zelle in der Reihenfolge des Rasters; Zellen ohne Daten → 0
    score = score.reindex(range(len(gdf_grid)), fill_value=0)
    cells_without_data = len(gdf_grid) - len(sums)
    print(f'  Zellen ohne Aqueduct-Daten (Score 0): {cells_without_data}')
    return score


# Küstenzelle: Abstand zur Küstenlinie höchstens 1 m (Fehlerprotokoll Nr. 111)
is_coastal_cell = gdf_grid.distance(gdf_coast.union_all()) <= 1    # [m]
print(f'Küstenzellen (Score 100): {is_coastal_cell.sum()}')

for year, layer, column, output_file in [
        (2025, 'baseline_annual', 'bws_score',    'results_water_stress.csv'),
        (2050, 'future_annual',   'bau50_ws_x_s', 'results_water_stress_2050.csv')]:
    print(f'{year}: Aqueduct-Ebene {layer}, Spalte {column}')
    score = score_per_cell(read_aqueduct(layer, column))
    score[is_coastal_cell.values] = 100

    df_out = pd.DataFrame({'water_stress_score': score.values})
    df_out.to_csv(f'../../data/interim/mca_criteria/{output_file}', index=False)
    print(f'  Mittel {score.mean():.1f}, Zellen mit 0 Punkten: {(score == 0).sum()}, gespeichert: {output_file}')
