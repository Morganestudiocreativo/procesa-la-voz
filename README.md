# procesa-la-voz

Skill de Claude Code para procesar la voz en off de un timeline abierto en DaVinci Resolve: elige la última toma buena de cada frase comparando con el guion, quita silencios y errores sin cortar finales de palabra, pone fundidos, iguala la sonoridad a -18 LUFS, ecualiza, activa Voice Isolation y configura el Ducker si hay música.

## Requisitos

- Claude Code con el conector MCP de DaVinci Resolve Studio
- ffmpeg
- Python 3

## Instalación

```bash
git clone <url-del-repo> ~/.claude/skills/procesa-la-voz
```

Luego pide en Claude Code: «procesa la voz».

## Contenido

- `SKILL.md` — instrucciones de la skill
- `scripts/frases.py` — detecta los límites de cada frase en los .wav
