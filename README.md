# Velune: a product film built with Python in Blender

A 10-second vertical perfume film. A glass bottle drops into water, and the splash is a real fluid
simulation. Everything is scripted: the simulation, materials, lighting, camera moves and soundtrack.
Velune is a fictional brand.

<table>
<tr>
<td><img src="media/preview.gif" width="300" alt="Bottle landing in water"></td>
<td><img src="media/still.jpg" width="300" alt="Studio still of the bottle"></td>
</tr>
</table>

**[Watch the film with sound (20 MB)](media/velune-film.mp4)**

## How it is made

| Step | Script | What it does |
|---|---|---|
| 1. Simulate | `sim.py` | Mantaflow liquid simulation of the bottle landing. One Blender unit is 1 cm with gravity left at 9.81, so it plays about ten times slower than life |
| 2. Measure | `level.py` | Prints the settled water height, used to extend still water past the simulated square |
| 3. Render | `render.py` | Cycles materials, light set, three camera moves; 240 frames at 1080×1920, 24 fps |
| 4. Sound | `sound.py` | Pad, riser, impact, splash and glass chimes, synthesised with NumPy and SciPy |
| Extra | `still.py` | A separate high-detail studio still with procedural scratches, smudges and dust |

Three details that made the difference:

- **Glass and liquid overlap slightly.** With a tiny gap between them, light sees air and the perfume
  looks detached from the bottle, so the liquid is scaled up by about 1%.
- **The aperture is scaled with the scene.** The scene is in centimetres while Blender reads metres;
  without the correction there is no real macro depth of field.
- **The sea is mostly fake.** Only a 26×32 cm square is simulated. A flat ring of still water at the
  measured height hides its edge.

## Run it

Needs [Blender](https://www.blender.org/) with an NVIDIA OptiX GPU (change `compute_device_type` in
`render.py` for other hardware), plus `ffmpeg` and Python with `numpy` and `scipy`.

```bash
# 1. simulate: resolution, cache folder, last frame. Writes cache.blend next to the cache
blender -b -P sim.py -- 256 cache 186

# 2. optional: read the water level, then pass it as WATER_Z when rendering
blender -b cache.blend -P level.py

# 3. render: output folder, scale %, samples, frames. Safe to stop and resume at 100%
blender -b cache.blend -P render.py -- frames 100 128 1-240

# 4. sound, then join
python sound.py
ffmpeg -framerate 24 -i frames/%04d.png -i sound.wav -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -shortest velune.mp4

# the still
blender -b --factory-startup -P still.py -- still.png 100 256
```

Start with a low resolution and `25` for the scale to check the setup quickly. Resolution and sample
counts above are sensible starting points, not a record of the exact settings of the published film.

`model/` holds the bottle as seven STL parts in millimetres: glass, perfume, cap, collar, band, tube and
wordmark.
