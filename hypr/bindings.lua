-- rice: visão geral das janelas (também no canto superior esquerdo do monitor principal).
o.bind("SUPER + D", "Visão geral das janelas", "omarchy-shell rice.overview toggle")
-- rice: fala com o Maestro (grava; de novo, para; o texto vai sozinho quando o superwhisper cola).
o.bind("SUPER + ALT + M", "Falar com o Maestro", os.getenv("HOME") .. "/.config/omarchy/rice/bin/rice-maestro falar")
