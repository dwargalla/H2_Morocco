"""Überträgt die Fließakkumulation (MERIT Hydro upa) auf das Modellraster, als Gewicht für die Verteilung des Oberflächenwassers.

**KI-generiert:** erstellt mit Claude (Claude Code) am 05.11.2026 (damals als
``flow_direction_grid.py``), am 17.11.2026 auf MERIT Hydro ``upa`` umgestellt und am
18.11.2026 umbenannt; Übersicht in ``ki_generiert/README.md``.

Für jede Rasterzelle wird die Summe aller ``upa``-Pixelwerte gebildet, deren
Mittelpunkt in der Zelle liegt. ``upa`` ist die Einzugsfläche je Pixel in km², also
wie viel Fläche oberhalb zu diesem Pixel entwässert (Fließakkumulation). Zellen an
großen Flüssen bekommen dadurch hohe Werte. Das Ergebnis ``_sum`` verteilt in
``water_exploitable_sw.py`` das Oberflächenwasser jedes Einzugsgebiets auf die Zellen.

Eingaben:
    data/interim/grid/grid_morocco_clear.shp                 Raster (EPSG:32629)
    data/raw/hydrology/merit_hydro_upa/*_upa.tif             MERIT Hydro ``upa``, 8 Kacheln je 5° × 5°,
                                                             3″ (etwa 90 m), EPSG:4326, Einheit km²

Ausgaben:
    data/interim/layers/flow_accumulation_grid.shp   Spalten FID, _sum; zeilengleich mit dem Raster
                                                     (bis 18.11.2026 flow_direction_grid.shp)

Hinweise:
    - Bis 17.11.2026 las das Skript die Fließrichtung ``dir`` (D8-Codes 1, 2, 4, …, 128) und
      summierte die Codes; das war kein Maß für Abflusswege (Fehlerprotokoll Nr. 110). Die
      Berechnung (Summe je Zelle) ist gleich geblieben, nur die Eingabe ist neu.
    - Summe statt Maximum je Zelle wie im ursprünglichen Rechenweg; ein Test mit dem Maximum
      ergab fast dasselbe (MCA-Rangkorrelation 0,995).
    - Lizenz MERIT Hydro: CC BY-NC 4.0, Rohdaten nicht weitergeben.
    - Zellen ohne ``upa``-Pixel: 6 Randstücke unter 0,1 km², sie bekommen 0.
    - Speicherbedarf kurzzeitig etwa 5 GB, Dauer etwa 10 s.
    - Direkt in VS Code oder aus beliebigem Arbeitsordner starten: ``python flow_accumulation_grid.py``
"""

# Arbeitsordner automatisch setzen: direkter Start in VS Code ist möglich.
import os as _os
from pathlib import Path as _Path

if __name__ == "__main__":
    _os.chdir(_Path(__file__).resolve().parent)


import glob

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.merge import merge

gdf_grid = gpd.read_file('../../data/interim/grid/grid_morocco_clear.shp')

# Die upa-Kacheln liegen in Längen-/Breitengrad, deshalb das Raster dafür umrechnen
gdf_grid_lonlat = gdf_grid.to_crs('EPSG:4326')

# MERIT Hydro upa: 8 Kacheln (je 5° × 5°) zu einem Raster um Marokko zusammenfügen
tile_paths = sorted(glob.glob('../../data/raw/hydrology/merit_hydro_upa/*_upa.tif'))
tiles = [rasterio.open(path) for path in tile_paths]
nodata = tiles[0].nodata                               # -9999
merged, transform = merge(tiles, bounds=tuple(gdf_grid_lonlat.total_bounds))
for tile in tiles:
    tile.close()

upstream_area = merged[0]                              # Einzugsfläche je Pixel [km²], float32
del merged
upstream_area[upstream_area == nodata] = 0             # NoData (Meer) zählt nicht mit

# Zellnummer 1..n je Pixel (0 = außerhalb); Pixel zählt, wenn sein Mittelpunkt in der Zelle liegt
cell_id = rasterize(((geom, i + 1) for i, geom in enumerate(gdf_grid_lonlat.geometry)),
                    out_shape=upstream_area.shape, transform=transform,
                    fill=0, dtype='int16', all_touched=False)

inside = cell_id > 0
sum_per_cell = np.bincount(cell_id[inside], weights=upstream_area[inside],
                           minlength=len(gdf_grid) + 1)[1:]
pixels_per_cell = np.bincount(cell_id[inside], minlength=len(gdf_grid) + 1)[1:]
print(f'Zellen ohne upa-Pixel: {(pixels_per_cell == 0).sum()} von {len(gdf_grid)}')

gdf_flow = gpd.GeoDataFrame({'FID': gdf_grid['FID'], '_sum': sum_per_cell},
                            geometry=gdf_grid.geometry, crs=gdf_grid.crs)
gdf_flow.to_file('../../data/interim/layers/flow_accumulation_grid.shp', driver='ESRI Shapefile')
