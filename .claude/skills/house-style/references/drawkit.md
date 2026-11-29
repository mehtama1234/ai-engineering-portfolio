# Drawing kit (see `house-kit/drawkit/`)

`scene.py`: `Scene(k, gp=True)` with `box`, `prism`, `extrude`, `cyl`, `ball`, `flat`, `disc`, `line`, `path`, `tube`, `shadow`, `ground`, `sub`, `svg(title)`; and `defs()` for the shared hatch patterns (once per page).
`demos.py`: `box()`, `plates()`, `tray()`. `drawkit.css`: styles from the tokens.

Rules for a drawing: 30-degree isometric, 1.25px ink edges, three face tones, a hatched ground shadow, one rust-hatched thing in focus (class `focus` on a part), a dashed hatched mark (`tex` plus `dash`) for what is not known. Repeated parts are drawn as one continuous block so nothing can be counted. Every drawing has a title and an aria-label. Keep each drawing to one idea; name its parts with `sub()`.
Paint order is by depth; pass `key=` to force it. Coordinates: x down-right, y down-left, z up.
