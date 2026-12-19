# Render dello sfondo del dungeon

Scena procedurale di Blender (Cycles) da cui escono i panorami stereo `assets/pano/dungeon_L.jpg` e `dungeon_R.jpg`.

    pip install bpy   # Blender come modulo Python (testato con 5.3)
    python dungeon.py -- RES CAMPIONI USCITA NEBBIA ESPOSIZIONE [border]

- `RES`: altezza per occhio (l'immagine è larga il doppio). Bozza: `512 16`; finale: `2048 32`.
- `NEBBIA`: 1 per la foschia volumetrica (più lenta).
- `border`: rende solo la fascia frontale (±108°), ad alta qualità.

Il finale pubblicato unisce un render `2048 32 … border` (davanti) con uno `1024 24` a 360° (lati e retro).
Coordinate: si ragiona come in three.js (occhi in 0,0,0, pavimento a −1,2 m, davanti = −Z).
