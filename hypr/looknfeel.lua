-- Mac-style motion: windows grow in on a spring with no bounce, close quickly,
-- and workspaces slide sideways like macOS Spaces. Overrides Omarchy's defaults.
hl.curve("macSpring", { type = "spring", mass = 1, stiffness = 320, dampening = 34 })
hl.curve("macOut", { type = "bezier", points = { { 0.32, 0.72 }, { 0, 1 } } })
hl.curve("macClose", { type = "bezier", points = { { 0.4, 0 }, { 1, 1 } } })

hl.animation({ leaf = "windows", enabled = true, speed = 4, spring = "macSpring" })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 4, spring = "macSpring", style = "popin 85%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 1.8, bezier = "macClose", style = "popin 85%" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 4, spring = "macSpring" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 3, bezier = "macOut", style = "popin 95%" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 4.5, bezier = "macOut", style = "slide" })
hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 4, bezier = "macOut", style = "slidevert" })
