"""Markiert Zellen, in denen nicht gebaut werden darf (Militär, Naturschutz, Gebirge, Splitterzellen).

No-Go-Maske der MCA (1 = zulässig, 0 = ausgeschlossen).

Eine Zelle wird ausgeschlossen, wenn mindestens 50 % ihrer Fläche von
OSM-Flächen der Klassen ``military``, ``nature_reserve`` oder
``recreation_ground`` bedeckt sind, oder wenn sie laut Topografie-Layer
ausgeschlossen ist (``NoGo`` = 0). Beide Masken werden per Minimum kombiniert.
Außerdem werden Splitterzellen unter 1 km² ausgeschlossen (seit 27.11.2026, Fehlerprotokoll
Nr. 75): Das sind 48 Zellen am Rand des Rasters, die an Grenze oder Küste fast ganz
abgeschnitten sind. In ihnen sind Flächenanteile und Dichten nicht aussagekräftig.

Eingaben:
    data/interim/grid/grid_morocco_clear.shp
    data/raw/osm/gis_osm_landuse_a_free_1.shp   (Spalte fclass)
    data/interim/layers/ToPo_1500.shp                          (Spalte NoGo, 0/1; aus ki_generiert/topography_grid.py,
                                                 zeilengleich mit dem Raster)

Ausgaben:
    data/interim/mca_criteria/results_nogo_zones.csv   eine Spalte ``NoGo``, zeilengleich mit dem Raster

Hinweise:
    - In ``mca_maps.py`` wird der gewichtete Score mit dieser Maske multipliziert.
      Seit 27.11.2026 schließt auch die Kostenanalyse diese Zellen aus (Fehlerprotokoll Nr. 54).
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python no_go_zones.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import geopandas as gpd
import numpy as np
import pandas as pd

from custom import list_index

MIN_CELL_AREA_KM2 = 1   # kleinere Splitterzellen sind nicht zulässig (Fehlerprotokoll Nr. 75)

# Data
    # Current potential
gdf_grid = gpd.read_file('../data/interim/grid/grid_morocco_clear.shp')

    # No-Go Zones
    # Source: OSM, via QGIS
gdf_landuse_utm29n = gpd.read_file('../data/raw/osm/gis_osm_landuse_a_free_1.shp').to_crs("EPSG:32629")

    # NO-GO Zones: Military, Nature Reserve, Recreation Ground
gdf_nogo_zones = gdf_landuse_utm29n[gdf_landuse_utm29n['fclass'].isin(['military', 'nature_reserve', 'recreation_ground'])]
gdf_nogo_zones.reset_index(drop=True, inplace=True)
gdf_nogo_zones.index = range(len(gdf_nogo_zones))

    # No-Go Zones: Topography
    # Source: Copernicus DEM GLO-90, Höhenspanne je Zelle aus ki_generiert/topography_grid.py
gdf_topo_utm29n = gpd.read_file('../data/interim/layers/ToPo_1500.shp').to_crs("EPSG:32629")   #Already 1 or 0

list_nogo = []
for i in range(len(gdf_grid)):
    cell, list_index_intersection = list_index(gdf_nogo_zones, i, gdf_grid)

    if len(list_index_intersection) == 0:
        a = 1
    else:
        intersected_area = gdf_nogo_zones.iloc[list_index_intersection].intersection(cell).area.sum()
        if intersected_area/cell.area >= 0.5:
            a = 0
        else:
            a = 1

    list_nogo.append(a)

array_nogo = np.array(list_nogo)
array_nogo = np.minimum(array_nogo, gdf_topo_utm29n['NoGo'])

    # Splitterzellen am Rand: Fläche unter MIN_CELL_AREA_KM2 → nicht zulässig
cell_area_km2 = gdf_grid.to_crs("EPSG:32629").area / 1e6
array_nogo = np.where(cell_area_km2 < MIN_CELL_AREA_KM2, 0, array_nogo)
print(f'Ausgeschlossen: {(array_nogo == 0).sum()} Zellen, davon {(cell_area_km2 < MIN_CELL_AREA_KM2).sum()} Splitterzellen unter {MIN_CELL_AREA_KM2} km²')

df_nogo_zones = pd.DataFrame({'NoGo': array_nogo})

df_nogo_zones.to_csv('../data/interim/mca_criteria/results_nogo_zones.csv', index=False)