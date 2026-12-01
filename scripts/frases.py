#!/usr/bin/env python3
"""Localiza las frases de una locución y da sus límites en fotogramas.

Uso:
    python3 -I frases.py [--fps 29.97] [--pre 0.08] [--post 0.12] audio1.wav [audio2.wav ...]

Para cada archivo imprime una línea por frase:
    inicio-fin (s)   [fuerte inicio-fin]   f <fotograma inicial>-<fotograma final>   sub: tramos internos

- Los límites usan un umbral fino (38-40 dB bajo el pico RMS, con paso alto a 120 Hz)
  para no cortar la «s» final ni la última sílaba tras una micropausa.
- Los fotogramas ya incluyen el margen de cabeza (--pre) y de cola (--post), y son
  relativos al inicio del archivo: sirven tal cual como startFrame/endFrame de
  MediaPool.AppendToTimeline.
- «sub» lista los tramos separados por pausas de 0,10 s o más dentro de la frase:
  sirve para partir una región que contiene dos tomas seguidas.

Requiere ffmpeg en el PATH. Solo lee los archivos.
"""
import argparse
import array
import math
import subprocess
import sys

H = 0.01  # tamaño de ventana en segundos


def envolvente(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-af", "highpass=f=120",
         "-f", "s16le", "-ac", "1", "-ar", "48000", "-"],
        capture_output=True,
    )
    if raw.returncode != 0 or not raw.stdout:
        sys.exit(f"ffmpeg no pudo leer {path}: {raw.stderr.decode(errors='replace')[:300]}")
    a = array.array("h")
    a.frombytes(raw.stdout[: len(raw.stdout) // 2 * 2])
    n = 480
    return [
        10 * math.log10(sum(x * x for x in a[i:i + n]) / n / 32768 ** 2 + 1e-12)
        for i in range(0, len(a) - n, n)
    ]


def regiones(e, umbral, min_silencio):
    """Tramos por encima de `umbral`, separados por >= min_silencio ventanas en silencio."""
    out, ini, quieto = [], None, 0
    for i, v in enumerate(e):
        if v >= umbral:
            if ini is None:
                ini = i
            quieto = 0
        elif ini is not None:
            quieto += 1
            if quieto >= min_silencio:
                out.append((ini, i - quieto + 1))
                ini, quieto = None, 0
    if ini is not None:
        out.append((ini, len(e)))
    return out


def analizar(path, fps, pre, post):
    e = envolvente(path)
    pico = max(e)
    u_fuerte = pico - 18   # define las frases
    u_medio = pico - 23    # separa tramos dentro de una frase
    u_fino = pico - 31     # límites reales: colas suaves y «s» finales
    fuertes = [r for r in regiones(e, u_fuerte, 25) if r[1] - r[0] >= 8]
    finas = regiones(e, u_fino, 8)
    medias = regiones(e, u_medio, 10)
    print(f"== {path}")
    print(f"   duración {len(e) * H:.2f} s · pico RMS {pico:.0f} dB · umbral fino {u_fino:.0f} dB")
    for k, (s, t) in enumerate(fuertes):
        fs = min([a for a, b in finas if a <= s < b] or [s])
        ft = max([b for a, b in finas if a < t <= b] or [t])
        siguiente = fuertes[k + 1][0] if k + 1 < len(fuertes) else len(e)
        # rebrote tras el final aparente: «s» final o última sílaba
        for a, b in finas:
            if ft < a <= ft + 35 and b < siguiente - 5 and max(e[a:b]) > u_fino + 2:
                ft = b
        f0 = max(0, math.floor((fs * H - pre) * fps))
        f1 = math.ceil((ft * H + post) * fps)
        sub = [f"{a * H:.2f}-{b * H:.2f}" for a, b in medias if s - 5 <= a and b <= t + 5]
        extra = f"   sub: {' '.join(sub)}" if len(sub) > 1 else ""
        print(f"   {fs * H:7.2f}-{ft * H:7.2f}  [fuerte {s * H:.2f}-{t * H:.2f}]  f {f0}-{f1}{extra}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("archivos", nargs="+")
    p.add_argument("--fps", type=float, default=29.97)
    p.add_argument("--pre", type=float, default=0.08, help="margen antes de la frase, en segundos")
    p.add_argument("--post", type=float, default=0.12, help="cola después de la frase, en segundos")
    a = p.parse_args()
    for f in a.archivos:
        analizar(f, a.fps, a.pre, a.post)


if __name__ == "__main__":
    main()
