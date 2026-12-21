# Pronóstico en vivo (SEIN, por área)

Cada mañana el COES publica la demanda por área del día anterior en el anexo diario del IEOD (`AnexoA_DDMM.xlsx`,
hoja `DEMANDA_AREAS`), hacia las 09:45. Es la misma fuente y la misma definición que la capa silver: el anexo del
22 de octubre de 2026 coincide periodo a periodo con ella, y el empalme del 23 no tiene salto. Con eso, la tubería
de `tetouan_power_forecast.en_vivo` pronostica el día de hoy y lo deja registrado antes de que exista su real.

## Qué es en vivo y qué no

| | ¿En vivo? | Por qué |
|---|---|---|
| **24 h** | Sí | Con los datos hasta el fin de ayer (D), se pronostica desde cada uno de los 48 orígenes de D el periodo 24 h después: el perfil completo de hoy (D+1). Se registra con el sello UTC de la corrida y su real llega mañana. |
| **1 h** | No | Cada origen necesita la demanda de una hora antes del objetivo, y esa demanda llega al día siguiente, en el mismo anexo que trae el real. El 1 h de ayer se emite igual para seguirlo, siempre como **reconstruido**. |

Cada fila del registro lleva un `tipo`, calculado con su sello de emisión:

- `ex_ante_estricto`: al emitirse, el periodo objetivo todavía no empezaba.
- `en_vivo`: el periodo ya había empezado, pero su día no había terminado, así que el COES no podía haber publicado
  su real. (Es una cota conservadora: lo emitido entre el fin del día y la publicación también sería en vivo.)
- `reconstruido`: se emitió después. Es el relleno inicial (del 23 de octubre al día anterior a la primera corrida),
  todo el 1 h y cualquier corrida atrasada. Usa solo los datos hasta su origen, pero no se registró antes del real.

Como el anexo llega hacia las 10:00, en el perfil de hoy las medias horas de la madrugada son `en_vivo` y las del
resto del día `ex_ante_estricto`. La evaluación separa los dos grupos del reconstruido.

## Cómo correrlo

```bash
experimentos/en_vivo/entorno.sh RUTA/chronos2ftcal.tar   # una vez: venv y pesos en ~/.cache/tpf-vivo
experimentos/en_vivo/diario.sh                           # ingesta → pronóstico → evaluación
experimentos/en_vivo/diario.sh relleno                   # lo mismo, sin emitir el día de hoy
experimentos/en_vivo/diario.sh verificar                 # compara la inferencia local con la guardada de Colab
```

`diario.sh` usa `TETOUAN_DATA` (por defecto, `../tetouan-power-forecast/data` junto al repo) y el Python de
`~/.cache/tpf-vivo/venv` (o `TPF_VIVO_PYTHON`). Es idempotente: si el anexo de ayer ya entró y el perfil de hoy ya
se emitió, no pide nada al COES, no carga el modelo y no agrega filas. Mide su duración y la deja en
`corridas.jsonl` y en `diario.log`.

Códigos de salida: `0` listo; `75` el COES todavía no publica el anexo de ayer, u otra corrida está en curso
(reintentar más tarde); `3` un anexo no pasa las validaciones (no se emite nada: hay que mirarlo); `1` otro error.

## En GitHub Actions (la que corre)

La corrida diaria no depende de una máquina prendida: la corre el workflow programado
[`.github/workflows/en-vivo.yml`](../../.github/workflows/en-vivo.yml) («En vivo») cada 30 minutos de 09:07 a 17:37
en hora de Lima (`7,37 14-22 * * *` en UTC; Perú no cambia de hora). Antes corría en el cron de la Lenovo, y el
20 de diciembre de 2026, con la laptop suspendida, no hubo pronóstico. El repo es público: los minutos no cuestan.

Cada corrida empieza en una máquina vacía (Ubuntu, 4 vCPU, 16 GB) y tarda unos 2 minutos:

1. Instala Python 3.13, torch 2.14.0 para CPU y [`requisitos.txt`](requisitos.txt): las versiones exactas del venv de
   la Lenovo (con la caché de uv, segundos).
2. `despliegue/estado_vivo.py bajar rosewt` baja del dataset **privado** `rosewt/curva-vivo` los pesos de Chronos-2
   ajustado (478 MB) y el estado (~120 MB), en unos 10 s. Los pesos no se guardan en la caché de Actions: la pueden
   leer los workflows de cualquier PR. El estado es esto:

   | Qué | Para qué |
   |---|---|
   | `coes/silver/demanda_areas.parquet` | La historia: el contexto de 2048 periodos y la validación del empalme |
   | `coes/silver/demanda_areas_en_vivo.parquet`, `coes/bronze/ieod_diario/` | La demanda en vivo, los anexos y `procedencia.jsonl` (de ahí salen las correcciones del COES) |
   | `reportes/sein/en_vivo/` (los tres parquet, `corridas.jsonl`, `diario.log`) | El registro, que solo crece, y la bitácora |
   | `reportes/sein/fundacionales/chronos2ftcal_c2048.parquet` | Los errores del base desde 2025, para `+calor` |
   | `exogenas/bronze/open_meteo_previous_runs/`, `exogenas/silver/temperatura_areas.parquet` | La temperatura pronosticada y su ajuste a ERA5 |

3. Corre `diario.sh`, igual que en la Lenovo: si el anexo de ayer todavía no sale, termina con 75 en segundos; si ya
   se emitió todo, no pide nada al COES ni carga el modelo.
4. `estado_vivo.py subir` guarda en el dataset privado lo que cambió (también si la corrida falló: lo bajado del COES y
   la línea de `corridas.jsonl` no se pierden). **Solo si eso salió bien**, `despliegue/actualizar_hf.py` copia los
   tres archivos del registro al dataset público `rosewt/curva-datos`, que la app relee cada 15 minutos.

El token es el secreto del repo `HF_TOKEN` (de grano fino, de la cuenta personal, con escritura solo en esos dos
datasets). Las corridas programadas solo trabajan con la variable del repo `EN_VIVO_ACTIVO=true`; una a mano
(Actions → «En vivo» → «Run workflow») con `subir` sin marcar es una prueba completa que no escribe nada. Cómo se
pasó de la Lenovo a GitHub y cómo volver: [`despliegue/README.md`](../../despliegue/README.md#el-paso-de-la-lenovo-a-github-una-vez).

**Las etiquetas siguen siendo honestas.** El `tipo` de cada fila se calcula con su `emitido_en`, el sello UTC del
momento en que la corrida la emite (el reloj del runner está sincronizado). Que GitHub atrase una corrida programada,
cosa que pasa en las horas de carga, solo puede mover filas de `ex_ante_estricto` a `en_vivo` o a `reconstruido`,
nunca al revés. Si el estado no se pudo guardar, esas filas no existen para nadie: la próxima corrida las emite de
nuevo con su propio sello y su propio `tipo`. Como el registro público se escribe recién después del estado, la web
nunca muestra una fila que luego cambie. `subir` parte del commit que se bajó: si el dataset privado avanzó entretanto,
falla en vez de pisarlo y no se publica nada. El `concurrency` del workflow impide que dos corridas se crucen. `version_codigo` es el
commit de `main` que corrió.

**Verificado (21 de diciembre de 2026).**

- Desde los runners de GitHub responden el portal del COES (el listado del 19-dic en 3 peticiones, 7 s) y Open-Meteo.
- Ensayo en el propio workflow (un push de prueba, sin escribir nada): con el estado bajado de `curva-vivo` se deshizo
  la corrida de las 02:18 de la Lenovo (el anexo del 19, la demanda en vivo de ese día y sus 864 filas) y se volvió a
  correr. Salieron las mismas 864 filas (base, `+rango` y `+calor`), con los mismos `tipo` y `datos_sha256`, y una
  diferencia máxima de 0.001 MW en `pred`, `q10` y `q90` (redondeo de punto flotante entre procesadores). Chronos-2
  tardó 39 s con las 150 series y la corrida entera 63 s, lo mismo que en la Lenovo. El job completo duró 1 min 50 s;
  bajar el estado y los pesos del Hub, 11 s.

**Riesgos que quedan.** GitHub puede atrasar varios minutos una corrida programada o, en raros casos de carga, saltarla:
hay 18 intentos al día. Apaga los workflows programados de un repo público tras 60 días sin actividad; el último paso
de cada corrida lo vuelve a habilitar (si igual se apagara, se prende en Actions → «En vivo»). Open-Meteo podría
limitar las IP compartidas de GitHub: `+calor` sigue con lo ya guardado y, si no le alcanza, reintenta en la próxima
corrida. La copia de las capas al Drive (`subir_drive.sh` en la Lenovo) ya no corre: la copia del estado, con su
historia commit por commit, es el dataset privado.

### En una máquina propia (cron o systemd)

Es como corría en la Lenovo, y el plan B: con `EN_VIVO_ACTIVO` en `false` y el estado bajado a la carpeta de datos
(ver `despliegue/README.md`). Nunca las dos a la vez: el registro solo crece en un lugar.

Con cron, cada 30 minutos de 09:00 a 17:30 en hora de Lima. Las corridas antes de la publicación salen con 75 y
cuestan tres listados del portal (unos 30 kB); después de la primera que funciona, el resto del día no hace nada:

```cron
CRON_TZ=America/Lima
*/30 9-17 * * * /RUTA/AL/REPO/experimentos/en_vivo/diario.sh >> /RUTA/A/DATOS/reportes/sein/en_vivo/cron.log 2>&1
```

O con un timer de systemd del usuario (`systemctl --user enable --now tpf-vivo.timer`):

```ini
# ~/.config/systemd/user/tpf-vivo.service
[Service]
Type=oneshot
ExecStart=/RUTA/AL/REPO/experimentos/en_vivo/diario.sh
SuccessExitStatus=75

# ~/.config/systemd/user/tpf-vivo.timer
[Timer]
OnCalendar=*-*-* 09..17:00,30:00 America/Lima
Persistent=true

[Install]
WantedBy=timers.target
```

Para subir las capas al Drive después de cada corrida (mismas rutas que en el disco):

```bash
d="$TETOUAN_DATA"; r=gdrive:datalake/tetouan-power-forecast
rclone copy "$d/coes/bronze/ieod_diario" "$r/coes/bronze/ieod_diario"
rclone copyto "$d/coes/silver/demanda_areas_en_vivo.parquet" "$r/coes/silver/demanda_areas_en_vivo.parquet"
rclone copy "$d/reportes/sein/en_vivo" "$r/reportes/sein/en_vivo" --exclude ".corrida.lock"
```

## Qué hace cada paso

1. **Ingesta.** Baja los anexos que falten desde el último día de la serie hasta ayer: pocas peticiones (listado
   del año, del mes y del día, y la descarga de ~1.2 MB), espaciadas 3 s y con los reintentos de `coes._pedir`. Los
   lee con `coes.leer_demanda_areas`, el lector que armó la silver, y valida: los 48 periodos, sin vacíos, Norte +
   Centro + Sur = SEIN (±1 MW), que el día empiece justo después del último dato y que el cambio de 30 minutos en el
   empalme caiga dentro de lo visto a esa hora en los dos últimos años. Si algo falla, no agrega ni emite nada.
   Guarda el Excel tal cual en `coes/bronze/ieod_diario/AAAA-MM-DD/` y lo agrega a
   `coes/silver/demanda_areas_en_vivo.parquet`; la silver histórica no se toca. Cuando entra un día nuevo vuelve a
   mirar los listados de los dos anteriores: si el COES corrigió un anexo (cambian su tamaño u observaciones), baja
   la versión nueva, la guarda aparte con su sha256 y corrige el real; lo ya emitido no cambia.
2. **Pronóstico.** Chronos-2 ajustado con feriados (`chronos2ftcal`), en CPU, con la inferencia de
   `experimentos/fundacionales/chronos2_variantes.py`: 2048 periodos de contexto, el feriado de Perú como covariable
   pasada y futura (el rango de años sale de las fechas) y los cuantiles 10, 50 y 90 %. Emite lo que falte en el
   registro: el 24 h del día siguiente al último dato y el 1 h del último día. Cada fila guarda el modelo, el sha256
   de los pesos, `emitido_en`, `datos_hasta`, el sha256 del anexo usado y el commit del código.
   `verificar` reproduce los pronósticos guardados de Colab (`reportes/sein/fundacionales/chronos2ftcal_c2048.parquet`)
   con una diferencia máxima de 0.0005 MW.
3. **Rango adaptativo (modelo en paralelo).** Con las filas de `chronos2ftcal` ya registradas emite las de
   `chronos2ftcal+rango`: el mismo pronóstico central y el rango 10–90 recalibrado en línea con ACI por lado
   (γ = 0.2), porque el del modelo cubre 74–76 % en vez de 80 % (2025 y 2026). El rango del día X usa solo los reales
   hasta X − 1 y arranca con el estado al cerrar el 22 de octubre (`ESTADO_RANGO_CHRONOS`). No llama al modelo, no
   toca las filas del base y la app sigue mostrando el base. Elegido con 2025 en `experimentos/sesgo/remedios.py`.
   Si falla, queda en el log y el base y `chronos2ftcal+calor` (abajo) se registran igual.
4. **Evaluación.** Cruza el registro con el real que ya llegó: `seguimiento.parquet` (error de cada periodo, si cayó
   dentro del rango y las referencias) y `resumen.parquet` (MAE, sesgo y cobertura por día y acumulados, por tipo,
   frente a la mejor referencia ingenua en esas mismas filas: ayer o la semana pasada a 24 h; también el último dato
   a 1 h). Se rehacen en cada corrida.

La app lo muestra en `GET /en-vivo/{area}` y en la sección «En vivo» de la vista de cada área. Los modelos en
paralelo (nombre con «+») se registran y se evalúan, pero la app sigue mostrando el base.

### En paralelo: `chronos2ftcal+calor`

Después del base se emite, con su propio sello, el mismo pronóstico corregido por la temperatura pronosticada:
pronóstico × (1 + β · grados), con los grados de la media diaria pronosticada (GFS, archivo de corridas previas de
Open-Meteo, llevada al nivel de ERA5) sobre el umbral del área en el día objetivo (Lima: 23 °C) y un β ≥ 0 por bloque
de horas que se reestima cada día con los errores del base desde 2025, solo con días ya cerrados al emitir. Se eligió
con 2025 en `experimentos/temperatura/`: baja el error del pico del Centro en los días cálidos (también en 2026 y en
vivo), pero sube el nivel de esos días (sesgo positivo). Su versión es `<sha de los pesos>+calor-gfs-v1`.

- Solo corre si está el archivo de pronósticos de temperatura en `exogenas/bronze/open_meteo_previous_runs/`
  (`python -m experimentos.temperatura.descarga`, una vez). Cada día baja la ventana reciente (40 días atrás y 3
  adelante, ~140 kB, una consulta) a `reciente/` y no la repite ese día.
- Si Open-Meteo no responde, sigue con lo ya guardado; si eso no cubre un día, ese día no se emite y se reintenta en la
  siguiente corrida. Si el paralelo falla por cualquier otra razón, queda en el log y en `corridas.jsonl`
  (`filas_calor`) y el base y `chronos2ftcal+rango` siguen igual. Los tres conviven en el registro, cada uno con su
  `modelo` y su `version_pesos`.
- El primer relleno (del 23 de octubre al día de la primera corrida) sale como reconstruido.
- Para el Drive: `rclone copy "$d/exogenas/bronze/open_meteo_previous_runs" "$r/exogenas/bronze/open_meteo_previous_runs"`.

| Archivo (dentro de `TETOUAN_DATA`) | Qué es |
|---|---|
| `coes/bronze/ieod_diario/AAAA-MM-DD/AnexoA_DDMM.xlsx` | El anexo tal cual; una corrección del COES va aparte con su sha256 en el nombre |
| `coes/bronze/ieod_diario/procedencia.jsonl` | Una línea por descarga: ruta, sha256, firma del listado, hora y salto del empalme |
| `coes/silver/demanda_areas_en_vivo.parquet` | La demanda cada 30 minutos desde el 23 de octubre de 2026, con el sha256 de su anexo |
| `reportes/sein/en_vivo/pronosticos.parquet` | El registro, que solo crece |
| `reportes/sein/en_vivo/seguimiento.parquet`, `resumen.parquet` | La evaluación |
| `reportes/sein/en_vivo/corridas.jsonl`, `diario.log` | Una línea por corrida y su detalle |
| `exogenas/bronze/open_meteo_previous_runs/` | Pronósticos de temperatura archivados (por año y la ventana reciente de cada día) y el ajuste de nivel a ERA5 |

## El combinado, después

El combinado de la app (`peso · Chronos-2 ajustado + (1 − peso) · híbrido`) necesita los pesos de Simons-297M
(1.19 GB), que todavía no están en esta máquina. Para sumarlo basta una clase con `nombre`, `version` y
`pronosticar(demanda, origenes)` que devuelva el mismo formato que `ChronosAjustado` (una fila por origen y área con
`pred_2`, `q10_2`, `q90_2`, `pred_48`, `q10_48` y `q90_48`, como los parquet de `experimentos/fundacionales`):
Simons en el mismo formato, el XGBoost híbrido con `_variables_fundacionales` de `app/backend/pronosticador_hibrido.py`
y la mezcla con `combinado.json`. El registro lo separa por `modelo` y `version_pesos`, así que convive con lo ya
emitido; su primer tramo también sería reconstruido.

## Lo que falta o no está verificado

- La hora de publicación del anexo se midió un solo día; los fines de semana largos y feriados pueden atrasarla (el
  del sábado 31 de octubre figura publicado el lunes 2). Si un día falta, la ingesta se detiene ahí: la serie no
  puede tener huecos y no se interpola.
- No se compara el SEIN del anexo con el total del tiempo real del portal (debería quedar 50 a 130 MW por debajo).
- Los días no laborables que decreta el gobierno sobre la marcha no están en `holidays`.
- Una corrida con código 3 (anexo inválido) o 1 (error) queda en rojo en Actions y GitHub avisa por correo. Si el COES
  no publica en todo el día (75 hasta las 17:37), no hay aviso: solo el resumen de cada corrida.

## Archivo de publicaciones del COES

El colector guarda el anexo de despacho del programa diario, los archivos de despacho de
actualizaciones y reprogramaciones, la demanda del portal y de la API, y el pronóstico
automático con su banda. Para capturar con el entorno Python del proyecto:

```bash
python -m tetouan_power_forecast.archivo_coes --archivo /ruta/privada/archivo-coes
```

Prográmalo cada 30 minutos. El Ejecutado se vuelve a consultar durante los dos días
posteriores al día objetivo para conservar sus revisiones. Los bytes originales
quedan en `objetos/`, identificados por
SHA-256. Cada corrida deja un manifiesto en `capturas/` con la fecha objetivo, el origen,
la hora de observación en UTC y los estados de captura, ausencia y error. El sello de
actualización que publica el COES para el pronóstico automático se registra como dato de
la fuente. Una primera observación del anexo solo acredita que estaba disponible a esa hora.
Respalda ambos directorios para conservar juntos los manifiestos y sus archivos.
En Exodia, la entrada de cron `tpf-archivo-coes` ejecuta el colector. La tarea
`tpf-archivo-coes-respaldo.timer` de la máquina de respaldo recoge el archivo
de Exodia y lo copia cada día al Drive del proyecto.
