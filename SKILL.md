---
name: procesa-la-voz
description: Procesa la voz en off de un timeline abierto en DaVinci Resolve - elige la última toma buena de cada frase comparando con el guion, quita silencios y errores sin cortar finales de palabra, pone fundidos, iguala la sonoridad a -18 LUFS, ecualiza, activa Voice Isolation y, si ya hay canción, corta la música y configura el Ducker. Úsala cuando pidan «procesa la voz», «organiza la voz en off», «limpia los audios», «quita silencios de la voz», «haz los ajustes de audio» en DaVinci, o lo mismo sobre un clip concreto (por ejemplo «el clip de color chocolate»). Requiere el conector MCP de DaVinci Resolve y ffmpeg.
---

# Procesa la voz (DaVinci Resolve)

Receta afinada con el usuario en noviembre de 2026 sobre locuciones de recetas (voz grabada baja, pico ≈ -20 dBFS, ruido ≈ -75 dB). Se hace de corrido, sin preguntar paso a paso. El usuario suele adjuntar el guion en PDF.

**No puedes escuchar el resultado.** Dilo siempre al terminar y pide un repaso de oído. Todo se verifica por transcripción y medición.

## Antes de tocar nada

1. `get_resolve_status`, y luego un script que lea el timeline actual: pistas, clips de la pista de voz (inicio, fin, fotogramas de origen, ruta del archivo, Start TC), y qué más hay en el tramo.
2. Localiza la pista de voz **por su nombre («VOZ»)**: el número cambia entre proyectos (A3, A2…). Si hay varios timelines con el mismo nombre, identifícalos por `GetUniqueId()`.
3. Lee el guion si lo adjuntaron. Puede traer más de un video: usa solo la parte que corresponde a lo grabado.
4. Alcance: **solo los clips de voz**. No muevas ni borres nada más. Respeta los recortes que el usuario ya hizo a mano (si un clip usa solo una parte del archivo, lo que dejó fuera se queda fuera). Si pide trabajar un clip concreto (por color, por nombre), toca solo ese y comprueba al final que los demás no cambiaron de sitio.

## 1. Elegir tomas

- Transcribe cada archivo: `mpi.TranscribeAudio()` y `mpi.GetTranscription()`. La primera llamada puede devolver sin esperar: reintenta `GetTranscription()` en un bucle con `time.sleep(1)`.
- Compara con el guion. Si una frase se repite, **gana la última toma completa**. Fuera arranques en falso y comentarios («ok», «sigo», «se me fue la voz»).
- Los tiempos por palabra de la transcripción son aproximados y a veces faltan retomas enteras (aparecen como «(...)» aunque haya voz). Sirven para elegir, no para cortar. Cuando la transcripción no cuadre con el audio, decide por duración (≈ 15-19 caracteres por segundo) y posición, y avisa al usuario de qué frases elegiste así.

## 2. Medir los límites reales

Ejecuta el script incluido sobre los .wav de la voz:

```bash
python3 -I ~/.claude/skills/procesa-la-voz/scripts/frases.py --fps <fps del timeline> "<ruta1.wav>" "<ruta2.wav>"
```

Da, por frase, inicio y fin en segundos, los fotogramas ya con margen (`f inicio-fin`) y los tramos internos (`sub:`) para partir una región que contenga dos tomas seguidas. Los fotogramas son relativos al inicio del archivo y sirven como `startFrame`/`endFrame`.

Reglas de corte:

- Acorta solo las pausas de más de ~0,35 s; une las frases separadas por menos. Entre frases deben quedar ~0,2-0,3 s.
- **Finales de palabra** (fallo corregido dos veces por el usuario): no cortar la «s» final (ingredientes, encurtidos, minutos) ni la última sílaba tras una micropausa («encurti-da»). El script ya usa un umbral fino y busca rebrotes; si aun así dudas, deja cola de más. Al usuario le molesta más una palabra cortada que una pausa algo larga.
- Si te señalan un final cortado, mira la envolvente de los 400 ms siguientes y alarga hasta el silencio real.

## 3. Reconstruir la pista

1. Respaldo: `timeline.DuplicateTimeline("<nombre> - RESPALDO antes de limpiar voz")` y vuelve con `project.SetCurrentTimeline(original)`. Comprueba por `GetUniqueId()` que sigues en el original. Para un solo clip que solo se recorta, el respaldo no hace falta.
2. `timeline.DeleteClips(clips_de_voz, False)` (sin ripple).
3. `media_pool.AppendToTimeline([...])` con `mediaType: 2`, `trackIndex: <pista VOZ>`, `recordFrame` consecutivo para que queden contiguos. El origen puede variar ±1 fotograma.
4. Dónde empieza: en el mismo punto que estaba. Excepción: si la voz estaba apilada sobre un clip de intro ya grabado con su propio audio, colócala a continuación de la intro y dilo.
5. Si el clip tenía color de clip, restáuralo con `SetClipColor`.

## 4. Ajustes por clip y por pista

En este orden, con el timeline **abierto como actual**:

1. **Sonoridad:** `timeline.NormalizeAudioLevel(items, {"normalizationMode": "ITU-R BS.1770-4", "targetLoudness": -18.0, "setLevelMode": resolve.NORMALIZE_AUDIO_SET_LEVEL_INDEPENDENT})`.
2. **Fundidos:** `item.SetFades({"FadeIn": 1, "FadeOut": 2})` en cada clip.
3. **Voice Isolation:** `timeline.SetVoiceIsolationState(<pista>, {"isEnabled": True, "amount": 25})`.
4. **Ecualizador** (la API no lo expone): paso alto ≈ 97 Hz y banda 4 en ≈ 4 kHz, +1,8 a +2 dB, Q 1,0.
   - Si ya hay otro clip de voz ecualizado en el timeline, cópialo: `origen.CopyAttributes(destinos, {"audioEqualizer": True})`.
   - Si no, ajusta un clip a mano con computer-use (`app_*`, en segundo plano) en la página Fairlight: clic en el clip → inspector, pestaña Audio → Equalizer: activar el interruptor, clic en «B 1», y **arrastrar el nodo 4** de la gráfica hasta 4 kHz / +2 dB (escribir en los campos numéricos no funciona en segundo plano). Luego copia al resto.
5. **Fader de la pista VOZ:** si no está en 0 (el usuario suele subirlo antes de normalizar), restablécelo desde el inspector de pista (clic en la cabecera de la pista sin clip seleccionado → botón de reset de Track Level) y avísale.
6. **Comprobar:** `item.AnalyzeAudioLevels("ITU-R BS.1770-4")` en cada clip. Tras el EQ quedan en ≈ -17,3 LUFS. El pico real debe quedar por debajo de -1 dB (no hay limitador por script); si un clip se pasa, baja su `AudioVolume` lo justo. Si un clip suelto no cuadra con los demás tras normalizar, corrige su volumen a mano y vuelve a medir.

## 5. Música y Ducker (solo si ya hay canción)

Si el usuario aún no eligió canción, no hagas nada de esto y dilo.

1. Corta la música al final del video: borra el clip y vuelve a añadirlo con el mismo inicio y origen, y fin = final del video. Fundidos: 10 de entrada, 24 de salida.
2. Mide la canción con `ffmpeg -af ebur128` y deja el clip a unos -23 LUFS (`AudioVolume`).
3. Ducker en la pista de música (inspector de pista, Fairlight): activar, **Source 1 = VOZ**, **Duck Level = 9 dB**, resto por defecto. Bajo la voz queda ≈ 15 dB por debajo de ella.
   - El desplegable Source no acepta la selección en segundo plano: pide `request_full_control`, haz ese clic y el Duck Level, y suelta con `release_full_control`.
   - No escribas texto «a ciegas» en la ventana de Resolve: las teclas sueltas son atajos.

## Trampas de la API (comprobadas)

- `CopyAttributes` devuelve False en la página Fairlight; funciona en **Edit** (`resolve.OpenPage("edit")` y volver después). Sí copia entre timelines.
- `SetVoiceIsolationState` sobre un timeline que no es el actual devuelve True pero no se guarda.
- `AppendToTimeline` y `NormalizeAudioLevel` actúan sobre el timeline actual.
- El doble clic sobre el EQ del mezclador no abre la ventana en segundo plano; usa el Equalizer del inspector del clip.
- Compresor y limitador no se pueden poner por script. Valores para dárselos al usuario: compresor 3:1, umbral ≈ -22 dB, ataque 10 ms, release 100 ms; limitador a -1 dB; objetivo de mezcla final -14 LUFS.

## Al terminar

Informa en español, breve y concreto:

- Duración antes y después, y número de clips.
- Qué tomas eliminaste y cuál dejaste en cada frase repetida.
- Diferencias con el guion que siguen en el audio (no hay otra toma) y frases elegidas con poca certeza.
- Cualquier cosa que cambiaste fuera de lo pedido (posición de la voz, fader).
- Que hay respaldo y cómo se llama.
- Que no lo has escuchado.

Si trabajaste más de un timeline, verifica cada uno por separado antes de decir que algo quedó aplicado «en ambos».
