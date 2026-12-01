# chile-blackout-tutorial

Companion command reference for the **Ni8towl** follow along video
**"Rebuild the Chilean Blackout with Free Tools"**.

Published as a dark themed GitHub Pages site, with every command copy and paste ready:

**https://ni8towl.github.io/chile-blackout-tutorial/**

## What's here

| File | Purpose |
|---|---|
| `index.html` | The published page (self contained). Served as is. |
| `Chile_Blackout_Tutorial_Command_Reference.md` | The source text of the page. |
| `chile2a_tutorial.ipynb` | The notebook used in the video. |
| `chile2a_dynawo.py` | The helper: published numbers and the Dynawo input files. Keep it in the same folder as the notebook and the `dynawo` folder. |
| `build.py` | Regenerates `index.html` from the markdown (`pip install markdown`, then `python build.py`). |
| `.nojekyll` | Tells GitHub Pages to serve `index.html` directly. |

The model is a simplified two area model built from published numbers. It is not the system operator's model.

## Licence

MIT (see LICENSE).
