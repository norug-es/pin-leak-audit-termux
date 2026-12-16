#!/usr/bin/env python3
"""
PIN Leak Audit (Termux) — auditoría local y autorizada de tu propio móvil.

Replica el concepto del vídeo analizado: a partir de un vídeo donde solo se
ve la parte trasera del teléfono y el pulgar tecleando (pantalla oculta),
estima qué dígitos se pulsaron y genera los 10 PIN candidatos más probables.

Cómo funciona (sin dependencias: solo Python stdlib + ffmpeg):
  1. ffmpeg extrae frames del vídeo (PPM) a fps configurable.
  2. Diferencia entre frames -> centroide de movimiento (el pulgar).
  3. Picos de energía de movimiento -> instantes de tap (con descarte de
     cortes de escena).
  4. Cada tap se mapea sobre el rectángulo calibrado del teclado (3x4)
     y se convierte en probabilidades por dígito (gaussiana sobre centros).
  5. Beam search -> top-10 PIN con probabilidad relativa.

Modos:
  --video FILE     análisis automático del vídeo
  --taps "x,y;..." posiciones normalizadas del pulgar por tap (manual, fiable)
  --demo-pin 8419  prueba sintética determinista (verificación)

USO AUTORIZADO: solo sobre tu propio dispositivo o con permiso explícito
del propietario, con fines de auditoría/concienciación. Todo es local:
no se envía nada a ningún servidor y no intenta desbloquear nada.
"""
import argparse
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

# ---------- UI dark cyberpunk/forense (ANSI) ----------
C = {
    "reset": "\033[0m", "green": "\033[92m", "cyan": "\033[96m",
    "magenta": "\033[95m", "yellow": "\033[93m", "red": "\033[91m",
    "dim": "\033[2m", "bold": "\033[1m",
}
if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
    C = {k: "" for k in C}

KEYPAD = [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], ["*", "0", "#"]]
DIGITS = "1234567890"

# Tipos de teclado: geometría de teclas + rectángulo por defecto en el
# encuadre (móvil centrado ocupando buena parte del alto; --keypad lo pisa).
#  lockscreen:   numérico grande de pantalla de bloqueo, teclas 1-9/0 en
#                rejilla 3x4 que ocupa casi todo el ancho y la mitad
#                inferior de la pantalla.
#  alphanumeric: teclado de letras pequeño; los dígitos van en una fila
#                superior de 10 teclas pequeñas (1..9,0).
KEYPAD_TYPES = {
    "lockscreen": {"rect": (0.20, 0.38, 0.80, 0.92), "cols": 3, "rows": 4},
    "alphanumeric": {"rect": (0.02, 0.56, 0.98, 0.66), "cols": 10, "rows": 1},
}


def banner():
    print(f"{C['cyan']}{C['bold']}"
          "╔══════════════════════════════════════════════════════╗\n"
          "║  PIN LEAK AUDIT · Termux · auditoría local propia    ║\n"
          "║  ¿Cuánto filtra tu pulgar cuando tecleas el PIN?     ║\n"
          "╚══════════════════════════════════════════════════════╝"
          f"{C['reset']}")
    print(f"{C['yellow']}Solo tu propio móvil o con permiso explícito. "
          f"100% local, sin red.{C['reset']}\n")


# ---------- Geometría del teclado ----------
def key_centers(rect, keypad_type="lockscreen"):
    """rect=(x0,y0,x1,y1) normalizado -> {dígito:(x,y)} centros del teclado.

    lockscreen: rejilla 3x4 (1-9 y 0 centrado abajo).
    alphanumeric: fila única de 10 teclas (1..9,0).
    """
    x0, y0, x1, y1 = rect
    centers = {}
    if keypad_type == "alphanumeric":
        w, h = (x1 - x0) / 10.0, (y1 - y0)
        for c, key in enumerate("1234567890"):
            centers[key] = (x0 + (c + 0.5) * w, y0 + 0.5 * h)
        return centers, w, h
    w, h = (x1 - x0) / 3.0, (y1 - y0) / 4.0
    for r, row in enumerate(KEYPAD):
        for c, key in enumerate(row):
            if key in DIGITS:
                centers[key] = (x0 + (c + 0.5) * w, y0 + (r + 0.5) * h)
    return centers, w, h


def digit_probs(point, rect, sigma_factor=0.62, keypad_type="lockscreen"):
    """Probabilidades por dígito para un tap en `point` (normalizado)."""
    centers, w, h = key_centers(rect, keypad_type)
    sigma = max(w, h) * sigma_factor
    raw = {}
    for d, (cx, cy) in centers.items():
        dist2 = (point[0] - cx) ** 2 + (point[1] - cy) ** 2
        raw[d] = math.exp(-dist2 / (2 * sigma * sigma))
    total = sum(raw.values()) or 1.0
    return {d: v / total for d, v in raw.items()}


def top_candidates(per_tap_probs, top_n=10, beam_width=400):
    """Beam search: top-N PIN combinando probabilidades por posición."""
    beam = [("", 1.0)]
    for probs in per_tap_probs:
        cand = []
        for prefix, p in beam:
            for d in DIGITS:
                cand.append((prefix + d, p * probs.get(d, 0.0)))
        cand.sort(key=lambda t: t[1], reverse=True)
        beam = cand[:beam_width]
    total = sum(p for _, p in beam) or 1.0
    return [(pin, p / total) for pin, p in beam[:top_n]]


def report(per_tap_probs, points, source):
    print(f"{C['cyan']}Fuente:{C['reset']} {source}")
    print(f"{C['cyan']}Taps:{C['reset']} {len(points)}")
    for i, (pt, probs) in enumerate(zip(points, per_tap_probs), 1):
        best = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)[:3]
        best_s = "  ".join(f"{d}:{p*100:.0f}%" for d, p in best)
        print(f"  Tap {i}: ({pt[0]:.3f},{pt[1]:.3f})  ->  {best_s}")
    cands = top_candidates(per_tap_probs)
    print(f"\n{C['magenta']}{C['bold']}TOP-10 PIN CANDIDATOS{C['reset']}")
    for i, (pin, p) in enumerate(cands, 1):
        bar = "█" * max(1, int(p * 40))
        print(f"  {i:2d}. {C['green']}{C['bold']}{pin}{C['reset']}  "
              f"{p*100:5.1f}%  {C['cyan']}{bar}{C['reset']}")
    if cands:
        top1 = cands[0][1]
        risk = "ALTO" if top1 >= 0.25 else "MEDIO" if top1 >= 0.08 else "BAJO"
        color = C["red"] if risk == "ALTO" else C["yellow"] if risk == "MEDIO" else C["green"]
        print(f"\nRiesgo de filtración visual: {color}{C['bold']}{risk}{C['reset']} "
              f"(top-1 = {top1*100:.1f}%)")
        print(f"{C['dim']}Mitigación: biometría, PIN de 6+ dígitos, tapar con la "
              f"otra mano, no teclear frente a cámaras.{C['reset']}")
    return cands


# ---------- Vídeo: frames + movimiento ----------
def read_ppm(path):
    with open(path, "rb") as fh:
        data = fh.read()
    # Cabecera P6 <w> <h> <maxval> con posibles comentarios
    tokens, i = [], 0
    while len(tokens) < 4:
        while i < len(data) and chr(data[i]) in " \t\r\n":
            i += 1
        if data[i:i+1] == b"#":
            while i < len(data) and data[i] != 0x0A:
                i += 1
            continue
        j = i
        while j < len(data) and chr(data[j]) not in " \t\r\n":
            j += 1
        tokens.append(data[i:j].decode())
        i = j
    i += 1  # un único whitespace tras maxval
    w, h = int(tokens[1]), int(tokens[2])
    return w, h, data[i:i + w * h * 3]


def motion_track(video, fps=20, width=320, thresh=28, overlay_strip=0.22):
    """Devuelve [(t, energía, centroide_norm|None)] por frame."""
    if not shutil.which("ffmpeg"):
        sys.exit("ERROR: ffmpeg no encontrado. En Termux: pkg install ffmpeg | En Windows (PowerShell): winget install Gyan.FFmpeg")
    tmp = tempfile.mkdtemp(prefix="pinleak_")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", video,
             "-vf", f"fps={fps},scale={width}:-1",
             os.path.join(tmp, "f%05d.ppm")],
            check=True)
        files = sorted(f for f in os.listdir(tmp) if f.endswith(".ppm"))
        if len(files) < 2:
            sys.exit("ERROR: no se pudieron extraer frames del vídeo.")
        track, prev = [], None
        for idx, name in enumerate(files):
            w, h, px = read_ppm(os.path.join(tmp, name))
            if prev is None or len(prev) != len(px):
                track.append((idx / fps, 0.0, None))
                prev = px
                continue
            sx = sy = n = 0
            step = 2  # submuestreo para velocidad en el móvil
            # Franja inferior: ahí van overlays (cajas de dígitos del
            # montaje); su movimiento no es el pulgar.
            y_max = int(h * (1.0 - overlay_strip)) if overlay_strip else h
            for y in range(0, y_max, step):
                base = y * w * 3
                for x in range(0, w, step):
                    o = base + x * 3
                    # Excluir píxeles de overlay cian/verde (trayectoria y
                    # cajas dibujadas sobre el vídeo, no el pulgar real).
                    r, g, b = px[o], px[o+1], px[o+2]
                    if (g > 140 and b > 140 and r < 130 and g - r > 50) or \
                       (g > 150 and r < 120 and b < 120):
                        continue
                    d = (abs(r - prev[o]) + abs(g - prev[o+1])
                         + abs(b - prev[o+2]))
                    if d > thresh * 3:
                        sx += x; sy += y; n += 1
            total = (w // step) * (y_max // step)
            energy = n / total if total else 0.0
            centroid = (sx / n / w, sy / n / h) if n >= 8 else None
            track.append((idx / fps, energy, centroid))
            prev = px
        return track
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def detect_taps(track, fps=20, expected=4, min_gap_s=0.30):
    """Segmenta ráfagas de movimiento: una ráfaga = un tap.

    Mejoras frente a picos sueltos: umbral adaptativo descendente hasta
    obtener las ráfagas esperadas, fusión de ráfagas cercanas y descarte
    de la ráfaga de transición final (corte a la pantalla de resultados),
    que antes se colaba como último tap y hacía perder el primero.
    """
    energies = [e for _, e, _ in track]
    if not energies:
        return [], track
    scene_cut = 0.55
    usable = [e if e < scene_cut else 0.0 for e in energies]
    smooth = []
    for i in range(len(usable)):
        win = usable[max(0, i-1):i+2]
        smooth.append((win[0] + 2 * usable[i] + win[-1]) / 4.0
                      if len(win) == 3 else sum(win) / len(win))
    bursts = []
    for floor_frac in (0.05, 0.03, 0.015, 0.008):
        floor = max(0.003, (max(smooth) if smooth else 0) * floor_frac)
        bursts, i = [], 0
        while i < len(smooth):
            if smooth[i] > floor:
                j = i
                while j < len(smooth) and smooth[j] > floor:
                    j += 1
                bursts.append((i, j - 1))
                i = j
            else:
                i += 1
        merged = []
        for b in bursts:
            if merged and (b[0] - merged[-1][1]) / fps < min_gap_s:
                merged[-1] = (merged[-1][0], b[1])
            else:
                merged.append(b)
        # Transición final: ráfaga que empieza en los últimos 0,3 s.
        bursts = [b for b in merged if b[0] < len(smooth) - 0.3 * fps]
        if len(bursts) >= expected:
            break
    if expected and len(bursts) > expected:
        strongest = sorted(bursts,
                           key=lambda b: max(smooth[b[0]:b[1] + 1]),
                           reverse=True)[:expected]
        bursts = sorted(strongest)
    points = []
    for a, b in bursts:
        pts = [(track[j][2], track[j][1]) for j in range(a, b + 1)
               if track[j][2] is not None]
        if not pts:
            continue
        tw = sum(e for _, e in pts) or 1.0
        points.append((sum(p[0] * e for p, e in pts) / tw,
                       sum(p[1] * e for p, e in pts) / tw))
    return points, track


def pin_rank(per_tap_probs, pin):
    """Puesto exacto de `pin` entre todos los PIN de su longitud."""
    if len(per_tap_probs) != len(pin):
        return None
    import itertools
    target = 1.0
    for probs, d in zip(per_tap_probs, pin):
        target *= probs.get(d, 0.0)
    rank = 1
    for combo in itertools.product(DIGITS, repeat=len(pin)):
        v = 1.0
        for probs, d in zip(per_tap_probs, combo):
            v *= probs.get(d, 0.0)
        if v > target:
            rank += 1
    return rank


def auto_keypad_rect(points, padx=0.5, pady=0.25):
    """Auto-calibración experimental: rectángulo desde la extensión de los
    taps (útil si el encuadre es estable y los taps recorren el teclado)."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    w = (max(xs) - min(xs)) or 0.1
    h = (max(ys) - min(ys)) or 0.1
    return (max(0.0, min(xs) - padx * w), max(0.0, min(ys) - pady * h),
            min(1.0, max(xs) + padx * w), min(1.0, max(ys) + pady * h))


# ---------- Modos ----------
def parse_rect(s):
    vals = [float(v) for v in s.split(",")]
    if len(vals) != 4 or not (0 <= vals[0] < vals[2] <= 1 and 0 <= vals[1] < vals[3] <= 1):
        sys.exit("ERROR: --keypad debe ser x0,y0,x1,y1 normalizado (0..1).")
    return tuple(vals)


def main():
    ap = argparse.ArgumentParser(description="PIN Leak Audit (Termux, local)")
    ap.add_argument("--video", help="vídeo a analizar (pantalla oculta, pulgar visible)")
    ap.add_argument("--taps", help='posiciones manuales "x,y;x,y;..." normalizadas')
    ap.add_argument("--demo-pin", help="prueba sintética con este PIN (p. ej. 8419)")
    ap.add_argument("--keypad-type", choices=sorted(KEYPAD_TYPES),
                    default="lockscreen",
                    help="tipo de teclado: lockscreen=numérico grande de "
                         "pantalla de bloqueo (3x4, teclas grandes); "
                         "alphanumeric=teclado de letras pequeño, dígitos "
                         "en fila superior de 10 teclas (def. lockscreen)")
    ap.add_argument("--keypad", default=None,
                    help="rectángulo del teclado x0,y0,x1,y1 normalizado; "
                         "pisa el preset de --keypad-type")
    ap.add_argument("--auto-keypad", action="store_true",
                    help="auto-calibra el rectángulo desde la extensión "
                         "de los taps detectados (experimental)")
    ap.add_argument("--known-pin", default=None,
                    help="PIN real conocido (auditoría propia): muestra "
                         "su puesto exacto entre todos los candidatos")
    ap.add_argument("--overlay-strip", type=float, default=0.22,
                    help="fracción inferior del frame a ignorar por "
                         "overlays (def. 0.22; 0 para desactivar)")
    ap.add_argument("--digits", type=int, default=4, help="nº de dígitos (def. 4)")
    ap.add_argument("--fps", type=int, default=20)
    ap.add_argument("--noise", type=float, default=0.035,
                    help="ruido sintético del modo demo (def. 0.035)")
    ap.add_argument("--json", action="store_true", help="salida JSON además")
    args = ap.parse_args()
    rect = (parse_rect(args.keypad) if args.keypad
            else KEYPAD_TYPES[args.keypad_type]["rect"])
    banner()

    if args.demo_pin:
        if not args.demo_pin.isdigit():
            sys.exit("ERROR: --demo-pin debe ser numérico.")
        rng = random.Random(20261216)
        centers, _, _ = key_centers(rect, args.keypad_type)
        points = [(centers[d][0] + rng.gauss(0, args.noise),
                   centers[d][1] + rng.gauss(0, args.noise))
                  for d in args.demo_pin]
        probs = [digit_probs(p, rect, keypad_type=args.keypad_type) for p in points]
        cands = report(probs, points, f"demo sintética PIN={args.demo_pin} ruido={args.noise}")
        pins = [p for p, _ in cands]
        rank = pins.index(args.demo_pin) + 1 if args.demo_pin in pins else None
        print(f"\nVerificación: PIN real {args.demo_pin} -> "
              f"{'puesto #' + str(rank) + ' del top-10' if rank else 'fuera del top-10'}")
        result = {"mode": "demo", "pin": args.demo_pin, "rank": rank,
                  "candidates": [{"pin": p, "prob": round(v, 4)} for p, v in cands]}
    elif args.taps:
        points = []
        for chunk in args.taps.split(";"):
            x, y = chunk.split(",")
            points.append((float(x), float(y)))
        probs = [digit_probs(p, rect, keypad_type=args.keypad_type) for p in points]
        cands = report(probs, points, "taps manuales")
        result = {"mode": "taps",
                  "candidates": [{"pin": p, "prob": round(v, 4)} for p, v in cands]}
    elif args.video:
        if not os.path.isfile(args.video):
            sys.exit(f"ERROR: no existe {args.video}")
        print(f"Extrayendo frames y tracking de movimiento de {args.video} ...")
        track = motion_track(args.video, fps=args.fps, overlay_strip=args.overlay_strip)
        cuts = sum(1 for _, e, _ in track if e >= 0.55)
        points, _ = detect_taps(track, fps=args.fps, expected=args.digits)
        print(f"Frames analizados: {len(track)} | cortes de escena descartados: {cuts}")
        if len(points) < 2:
            sys.exit("No se detectaron taps suficientes. Prueba a calibrar "
                     "--keypad o usa --taps con posiciones manuales.")
        if args.auto_keypad and not args.keypad:
            rect = auto_keypad_rect(points)
            print(f"Auto-calibración: keypad={rect[0]:.2f},{rect[1]:.2f},"
                  f"{rect[2]:.2f},{rect[3]:.2f}")
        probs = [digit_probs(p, rect, keypad_type=args.keypad_type)
                 for p in points]
        cands = report(probs, points,
                       f"vídeo {os.path.basename(args.video)} "
                       f"(tipo={args.keypad_type} "
                       f"keypad={rect[0]:.2f},{rect[1]:.2f},"
                       f"{rect[2]:.2f},{rect[3]:.2f})")
        if args.known_pin:
            rk = pin_rank(probs, args.known_pin)
            print(f"PIN real {args.known_pin}: puesto "
                  f"{rk if rk else 'n/a'} de {10 ** len(args.known_pin)}")
        print(f"{C['yellow']}Nota: sin calibrar el rectángulo del teclado sobre "
              f"tu vídeo, los candidatos son orientativos. El modo --taps es el "
              f"fiable.{C['reset']}")
        result = {"mode": "video", "video": args.video, "taps": len(points),
                  "scene_cuts": cuts,
                  "candidates": [{"pin": p, "prob": round(v, 4)} for p, v in cands]}
    else:
        ap.print_help()
        return 2

    if args.json:
        print("\n" + json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
