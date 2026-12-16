<p align="center">
  <img src="assets/banner.svg" alt="PIN Leak Audit — Termux" width="100%">
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3-stdlib-00bbf9?style=for-the-badge&logo=python&logoColor=white">
  <img alt="Termux" src="https://img.shields.io/badge/Termux-Android-00f5d4?style=for-the-badge&logo=android&logoColor=black">
  <img alt="Sin nube" src="https://img.shields.io/badge/100%25-local_sin_red-f15bb5?style=for-the-badge">
  <img alt="Tests" src="https://img.shields.io/badge/tests-6%2F6_OK-7ee8c7?style=for-the-badge">
  <img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-yellow?style=for-the-badge">
</p>

# 🔍 PIN Leak Audit — Termux

**Auditoría local y defensiva de la filtración visual de tu PIN.** Grábate
tecleando tu PIN con la pantalla oculta —solo se ve la parte trasera del
teléfono y tu pulgar— y esta herramienta estima qué candidatos podría deducir
un observador: devuelve un **top-10 de PIN candidatos**, un nivel de riesgo y
mitigaciones.

Inspirado por el post de Marc Vidal sobre GPT-6.3 Astra adivinando el PIN a
partir de un vídeo sin pantalla visible:
<https://lnkd.in/p/eGYCHbdA>

> ⚠️ **Uso autorizado únicamente:** audita **tu propio móvil** o el de otra
> persona **solo con su permiso explícito**. Es una herramienta defensiva de
> concienciación. No desbloquea nada, no se conecta a la red y no envía datos
> a ningún sitio.

---

## 🧠 Qué hace

| Entrada | Salida |
|---|---|
| Vídeo tuyo tecleando el PIN con la pantalla oculta | Top-10 de PIN candidatos con probabilidad |
| Posiciones manuales de cada tap (`--taps`) | Nivel de riesgo de filtración visual |
| PIN de demostración (`--demo-pin`) | Puesto exacto de tu PIN real (`--known-pin`) y mitigaciones |

## ⚙️ Cómo funciona

Sin IA en la nube y sin dependencias pip: solo **stdlib de Python + ffmpeg**.

```text
vídeo ──▶ ffmpeg extrae frames (20 fps)
      ──▶ diferencia entre frames consecutivos
      ──▶ centroide de movimiento (excluye overlays y píxeles del montaje)
      ──▶ ráfagas de movimiento = taps (descarta la transición final)
      ──▶ mapeo de cada tap sobre el teclado calibrado
      ──▶ probabilidades por dígito (gaussiana sobre centros de tecla)
      ──▶ top-10 PIN candidatos + riesgo + mitigación
```

## 📱 Instalación en Termux

```bash
pkg install python ffmpeg git
git clone https://github.com/norug-es/pin-leak-audit-termux.git
cd pin-leak-audit-termux
termux-setup-storage
```

`termux-setup-storage` da acceso a tu carpeta Download como
`~/storage/downloads/`.

## 🪟 Instalación en Windows (PowerShell)

Requisitos: Python 3 y ffmpeg. Con [winget](https://learn.microsoft.com/windows/package-manager/winget/):

En PowerShell (Windows, local):
```powershell
winget install Python.Python.3.12 Gyan.FFmpeg Git.Git
```

Cierra y reabre PowerShell para que recoja el PATH, y clona el repo:

En PowerShell (Windows, local):
```powershell
git clone https://github.com/norug-es/pin-leak-audit-termux.git
cd pin-leak-audit-termux
py --version
ffmpeg -version
```

Demo sintética (sin vídeo):

En PowerShell (Windows, local):
```powershell
py pin_leak_audit.py --demo-pin 8419
```

Auditar tu propio vídeo (teclado grande de bloqueo), con el vídeo en tu
carpeta de Descargas:

En PowerShell (Windows, local):
```powershell
py pin_leak_audit.py --video "$env:USERPROFILE\Downloads\mi-video.mp4" --keypad-type lockscreen
```

Y con uno de los vídeos de ejemplo del repo:

En PowerShell (Windows, local):
```powershell
py pin_leak_audit.py --video samples\mi-pin-05.mp4 --keypad-type lockscreen
```

La herramienta es solo Python stdlib + ffmpeg, sin rutas específicas de
Termux: las mismas opciones (`--keypad-type`, `--keypad`, `--known-pin`,
`--taps`, `--json`) funcionan igual en Windows y en Termux.

## 🚀 Uso

### 1. Demo sintética (sin vídeo)

```bash
python3 pin_leak_audit.py --demo-pin 8419
```

### 2. Tu propio vídeo — teclado grande de bloqueo

Grábate tecleando tu PIN con la pantalla oculta, cámara estable y el móvil
llenando el encuadre. Guarda el vídeo en Download y:

```bash
python3 pin_leak_audit.py --video ~/storage/downloads/mi-video.mp4 --keypad-type lockscreen
```

### 3. Teclado alfanumérico pequeño

Si marcas los dígitos en la fila superior del teclado de letras:

```bash
python3 pin_leak_audit.py --video ~/storage/downloads/mi-video.mp4 --keypad-type alphanumeric
```

### 4. Calibración con PIN conocido

Muestra el puesto exacto de tu PIN real entre los 10000 candidatos; ajusta el
rectángulo `--keypad x0,y0,x1,y1` (normalizado 0–1) hasta minimizarlo:

```bash
python3 pin_leak_audit.py --video ~/storage/downloads/mi-video.mp4 --keypad-type lockscreen --keypad 0.20,0.38,0.80,0.92 --known-pin 8419
```

### 5. Modo manual fiable (`--taps`)

Posiciones del pulgar por tap, normalizadas, miradas en frames extraídos:

```bash
python3 pin_leak_audit.py --taps "0.63,0.83;0.37,0.57;0.50,0.44;0.63,0.70" --keypad-type lockscreen
```

Extras: salida JSON con `--json`, PIN de 6 dígitos con `--digits 6`,
auto-calibración experimental con `--auto-keypad`.

## ⌨️ Tipos de teclado (`--keypad-type`)

Dile qué teclado se está marcando para que sepa el tamaño de las teclas:

- **`lockscreen`** (defecto): numérico **grande** de la pantalla de bloqueo,
  teclas 1–9/0 en rejilla 3×4 que ocupa casi todo el ancho y la mitad
  inferior de la pantalla. Preset: `--keypad 0.20,0.38,0.80,0.92`.
- **`alphanumeric`**: teclado de letras **pequeño**; los dígitos van en una
  fila superior de 10 teclas (1..9,0). Preset: `--keypad 0.02,0.56,0.98,0.66`.

`--keypad` manual pisa el preset con tu propia calibración.

## 🎯 Cómo calibrar tu encuadre

1. Extrae un frame: `ffmpeg -i mi-video.mp4 -frames:v 1 frame.jpg`
2. Estima dónde cae el teclado en la imagen —aunque la pantalla no se vea, es
   la zona que recorre tu pulgar—: `x0,y0` esquina superior izquierda,
   `x1,y1` inferior derecha, en fracción del ancho/alto.
3. Pasa ese rectángulo con `--keypad` y el tipo con `--keypad-type`. Si
   conoces tu PIN, añade `--known-pin` y ajusta hasta minimizar su puesto.
4. Si el top-1 sale con probabilidad alta, tu PIN se filtra visualmente:
   usa biometría, PIN de 6+ dígitos y tapa con la otra mano.

## 📊 Calibración honesta (2026-12-16)

Probado sobre las 5 tomas de tecleo del vídeo de inspiración (PIN reales
8419, 5194, 6151, 7176 y 1002, leídos de sus pantallas de resultados).
Diagnóstico de la primera prueba: el rectángulo por defecto no coincidía con
el encuadre, el detector por picos perdía taps y la transición final se
colaba como tap. Correcciones: detector por ráfagas a 20 fps (**4 taps en
las 5 tomas**), exclusión de overlays y rectángulo calibrado
`--keypad 0.65,0.25,0.85,0.75` para ese encuadre concreto.

Puesto del PIN real entre 10000 (menor = mejor):

| Toma | PIN | Rect. viejo | Calibrado |
|---|---|---|---|
| 1 | 8419 | 6388 | **2263** |
| 2 | 5194 | 3771 | **1768** |
| 3 | 6151 | 619 | **515** |
| 4 | 7176 | 7381 | **1792** |
| 5 | 1002 | 6286 | **3496** |

Mejora en las cinco tomas, pero **lejos del top-10** — no es una réplica del
4/5 del modelo multimodal del vídeo.

## 🚧 Limitaciones

- No es un modelo multimodal: es tracking de movimiento + geometría. En el
  montaje de referencia la punta del pulgar queda **oculta tras el
  teléfono**, la orientación y el zoom cambian en cada toma, y el centroide
  de movimiento es mano+móvil, no la punta del pulgar. Por eso el PIN real
  queda en puestos ~500–3500 de 10000 incluso calibrado.
- Para auditarte de verdad: encuadre estable, móvil llenando el frame,
  pantalla oculta pero pulgar visible de lado, `--keypad-type` correcto y
  rectángulo calibrado con `--known-pin`. El modo `--taps` es el fiable.

## 🎬 Vídeos de prueba

El repo solo incluye los vídeos de ejemplo propios de `samples/` (ver
sección final). El material de terceros queda fuera y el `.gitignore`
excluye el resto de vídeos, con la excepción de `samples/*.mp4`.
Para crear los tuyos:

```bash
# Graba tu propio vídeo tecleando tu PIN con la pantalla oculta,
# guárdalo en Download y córtalo si quieres quedarte solo con el tecleo:
ffmpeg -i ~/storage/downloads/mi-video.mp4 -ss 0 -t 3.2 -c:v libx264 -c:a aac ~/mi-toma-01.mp4
cp ~/mi-toma-01.mp4 ~/storage/downloads/
```

## 🧪 Tests

```bash
python3 tests/test_pin_leak_audit.py
# OK 6/6 tests
```

## 📁 Archivos

- `pin_leak_audit.py` — programa completo
- `tests/test_pin_leak_audit.py` — tests (demo, probabilidades, top-10,
  tipos de teclado, detector por ráfagas, puesto exacto)
- `assets/banner.svg` — banner del README

## ⚖️ Aviso legal y ético

Herramienta **defensiva** de auditoría y concienciación. Úsala solo sobre tu
propio dispositivo o con permiso explícito del propietario. No la uses para
obtener el PIN de otra persona. Todo el procesamiento es local; ningún dato
sale de tu teléfono.

## 📄 Licencia

[MIT](LICENSE) © norug-es

## 🎬 El reto: vídeos y cómo se creó

### El reto

El punto de partida fue un [post de LinkedIn de Marc Vidal](https://lnkd.in/p/eGYCHbdA):
graban un iPhone **por detrás, con la pantalla totalmente oculta**, solo se ve
el pulgar tecleando el PIN de 4 dígitos, y un modelo multimodal
(GPT-6.3 Astra, según el post) devuelve su top-10 de PIN candidatos,
acertando 4 de 5 intentos de prueba. Es *shoulder-surfing* automatizado:
filtración visual del PIN sin ver la pantalla.

El reto: **replicar eso en local, en el propio teléfono con Termux**, sin
nube y sin enviar el vídeo a ningún servidor. El material del post original
no está en este repo (es de su autor); aquí solo hay vídeos propios.

### Vídeos del reto (propios, en este repo)

| Vídeo | Qué se ve |
|---|---|
| [samples/mi-pin-05.mp4](https://github.com/norug-es/pin-leak-audit-termux/blob/main/samples/mi-pin-05.mp4) | Grabación propia tecleando con la pantalla oculta, móvil de espaldas |
| [samples/mi-pin-06.mp4](https://github.com/norug-es/pin-leak-audit-termux/blob/main/samples/mi-pin-06.mp4) | Grabación propia tecleando con la pantalla oculta, móvil de espaldas |
| [samples/reto-pin-01.mp4](https://github.com/norug-es/pin-leak-audit-termux/blob/main/samples/reto-pin-01.mp4) | Grabación de pantalla propia: la herramienta corriendo en Termux sobre las tomas de prueba |

### Pitch deck del reto

Presentación de 8 diapositivas con el reto, las herramientas, los tiempos y
los resultados: [docs/pin-leak-audit-pitch.pdf](https://github.com/norug-es/pin-leak-audit-termux/blob/main/docs/pin-leak-audit-pitch.pdf)
· [docs/pin-leak-audit-pitch.pptx](https://github.com/norug-es/pin-leak-audit-termux/blob/main/docs/pin-leak-audit-pitch.pptx) (editable)

Pruébalos sin grabarte tú primero:

```bash
python3 pin_leak_audit.py --video samples/mi-pin-05.mp4 --keypad-type lockscreen
python3 pin_leak_audit.py --video samples/mi-pin-06.mp4 --keypad-type lockscreen
```

### Cómo se creó

1. **Análisis del vídeo de inspiración**: frames cada pocos segundos para
   entender el flujo — entrada: vídeo sin pantalla; salida: top-10 de PIN
   candidatos ordenados por probabilidad.
2. **Primera versión local**: visión clásica sin dependencias (Python stdlib
   + ffmpeg): diferencia entre frames → centroide del pulgar → picos de
   movimiento = taps → mapeo al teclado 3×4 → probabilidades por dígito →
   top-10 + riesgo + mitigación.
3. **Prueba real y fallo**: al correrla sobre las tomas del reto, los
   candidatos salían muy lejos de los PIN marcados. El rectángulo de teclado
   por defecto no coincidía con el encuadre y el detector perdía taps.
4. **Calibración**: detector por ráfagas a 20 fps (4 taps en las 5 tomas),
   exclusión del overlay del montaje, tipos de teclado
   `--keypad-type lockscreen|alphanumeric` y rectángulo calibrado
   `--keypad 0.65,0.25,0.85,0.75` para aquel encuadre.
5. **Resultado honesto**: el PIN real mejoró en las cinco tomas, pero quedó
   entre los puestos **515 y 3496 de 10000**, lejos del top-10. La punta del
   pulgar queda oculta tras el teléfono y el centroide de movimiento es
   mano+móvil, no la punta: un modelo multimodal infiere la pose, la visión
   clásica por centroide no replica eso. Detalle en
   [Calibración honesta](#-calibración-honesta-2026-12-16).
6. **Empaquetado**: repo público con tests (6/6), vídeos de ejemplo propios
   verificados por hash y frames, y soporte de Windows/PowerShell además de
   Termux.

> ⚠️ Si grabas tus propios vídeos de prueba, usa un PIN de prueba, no tu
> PIN real de uso diario, y no publiques vídeos donde se vea la pantalla ni
> tu portapapeles.
