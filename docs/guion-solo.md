# Guion para exponer solo (TB1, Grupo 3, MDS · UPC 2026-2)

Una sola voz, 19 minutos, la misma presentación de 12 diapositivas. Las cifras son las de
`guion-exposicion.md` (que sale del paper); aquí solo cambia el reparto y se quitan los pases entre
expositores. Si dudas de una cifra, la guía de defensa (`guia-defensa.md`) la trae con su sección.

## Antes de empezar (5 minutos, en este orden)

1. Collaborate: entra 15 min antes, prueba micrófono, cámara y **compartir pantalla**.
2. Terminal en el repo `tetouan-power-forecast`: `docs/demo/demo.sh`. Todo en OK. Anota la cifra de «Confianza» que
   imprime (cobertura en vivo del día).
3. Chrome al 150 %, modo claro, dos pestañas abiertas (paso 1 y paso 2 del recorrido), más la pestaña de
   https://curva.rosewt.dev ya despierta.
4. Presentación abierta en otra ventana, en la diapositiva 1. Ten abiertos `plan-b-capturas.pdf` y
   `recorrido-demo.mp4`.
5. Un reloj a la vista (el de tu celular, boca arriba).

**Regla de la demo:** si en 20 segundos no carga o dice «Datos de prueba», plan B: curva.rosewt.dev; si tampoco,
el PDF de capturas con las mismas frases. No se arregla en vivo.

## Cronograma de una sola voz (meta: terminar en 19:00)

| Reloj | Diapositiva | Idea | Corte si vas tarde |
|---|---|---|---|
| 0:00 | 1 · Título | quién eres, qué hicieron | — |
| 0:20 | 2 · Problema | el COES, 1 h y 24 h, por área | quitar «subestimar cuesta más» |
| 1:30 | 3 · El Niño | ICEN 3.98, Norte +17 %, criterio de éxito | quitar las tres reglas simples (basta decir «reglas simples») |
| 2:40 | 4 · Tres casos | Tetuán, Ceuta, SEIN; 2016-24 / 2025 / 2026 | decir solo SEIN con su partición |
| 4:00 | 5 · Hallazgos | +27 %, el pico se movió, el Sur, El Niño | dejar solo «+27 %» y «El Niño cambia de signo» |
| 5:30 | 6 · Preparación | regla de información, **la razón**, partición | **no cortar la razón** (es la idea central) |
| 7:30 | 7 · Modelado | 3 algoritmos, regla escrita antes, 43.2 / 42.9 / 26.4 | quitar importancia por permutación |
| 9:00 | 8 · Antes de 2026 | con poca historia depende de contra qué comparas | resumir en una frase |
| 10:00 | 9 · La prueba | 51.7 / 57.9 / 29.1 y 34.5 / 42.2 / 11.9 | — |
| 11:30 | 10 · Adaptación | clima y reentrenar ≈ 1 %; 3 hipótesis fallaron | quitar las cifras de ablación |
| 12:40 | 11 · Fundacionales | 55 → 48 MW; 86 → 75; Sur 57 → 52 | quitar «necesita GPU» |
| 13:40 | Demo | recorrido de 2:13 (ver abajo) | paso 3 (+2 °C) se puede saltar |
| 16:00 | 12 · Cierre | tres conclusiones, la lección de CRISP-DM | — |
| 18:30 | Fin | «Muchas gracias; atento a sus preguntas» | |

Quedan unos 90 segundos de margen. Si a los 10:00 aún no mostraste la diapositiva 9, aplica los cortes de las filas
anteriores. Si vas bien, no cortes nada.

## Qué decir (resumen; las frases completas están en `guion-exposicion.md`)

Cambios para una sola voz: en vez de «mi compañero les explica», di «ahora lo explico» y no hagas pases.

- **1 · Título.** «Buenas noches. Soy Rody Vilchez, del Grupo 3. Nuestro trabajo pronostica la demanda eléctrica del
  Perú una hora y un día antes, y la pone a prueba en El Niño Costero de 2026.» (Si la profesora pregunta por los
  demás: «Los compañeros no pudieron conectarse hoy; presento el trabajo completo del grupo.» Corto y sin dramas.)
- **2 · Problema.** El COES decide qué centrales generan; conoce la demanda cuando ya pasó; la necesita a 1 h (tiempo
  real) y a 24 h (programa del día siguiente), por Norte, Centro y Sur.
- **3 · El Niño.** ICEN 3.98 en agosto, el mayor desde 1997-98; Norte hasta +17 % sobre 2025. Es el caso donde un
  modelo entrenado con el pasado puede fallar. Criterio fijado antes: ganarle a la mejor de tres reglas simples. No
  digas que El Niño empezó en noviembre: para el ENFEN, en marzo.
- **4 · Tres casos.** Tetuán (52,416 registros), Ceuta (391,975), SEIN (189,504 periodos). Entrenar 2016-2024, elegir
  con 2025, probar en 2026 una sola vez. No digas que se usó el SAIDI.
- **5 · Hallazgos.** +27 % (5,496 → 6,982 MW); el pico se movió (87 % de los días en 2016, 25-33 % desde 2023); el
  Sur es carga minera; El Niño cambia de signo (2017 cae, 2023 y 2026 suben). Variable de fallas: no se pudo evaluar.
- **6 · Preparación.** (1) Solo lo que se sabía al predecir. (2) **Pedir una razón**, no megavatios: 738.5 → 613.4 kW
  en Tetuán. (3) Partición por fechas con hueco: 154,791 / 17,518 / 13,920. «Esta idea nació de un error nuestro; lo
  cuento al final.»
- **7 · Modelado.** Ridge, Random Forest, XGBoost, validación cruzada temporal de 5 pliegues, regla escrita antes.
  RF 43.2 %, XGBoost 42.9 % (empate práctico), Ridge 26.4 %. Lo que más sirve para la próxima hora es la demanda de
  ahora.
- **8 · Antes de 2026.** Tetuán gana a las tres reglas (41-56 %), pero frente al delta gana en 1 zona de 3; Ceuta: el
  delta semanal gana los 5 veranos. Lección: con poca historia, depende de contra qué te comparas. SEIN 2023-2025:
  108 de 108 meses-área. **No** decir que le gana al delta ni al COES en el SEIN.
- **9 · La prueba.** Modelo fijo, una sola corrida. 1 h: 51.7 / 57.9 / 29.1 %; 24 h: 34.5 / 42.2 / 11.9 %. Mejor que
  2025 en 5 de 6. Norte: 42.9 % en enero a 61.6 % en septiembre. Única pérdida: Sur a 24 h en octubre.
- **10 · Adaptación.** Clima y reentrenar mueven ≈ 1 %. A 24 h el clima empeoró el pronóstico (Centro +1.35 MW).
  Tres hipótesis no se cumplieron (1b, 3, 4). «"Sin efecto" también es un resultado.»
- **11 · Fundacionales.** 8 modelos sin entrenar ganan a 1 h; ajustado Chronos-2 + XGBoost: Centro 55 → 48 MW (1 h),
  86 → 75 (24 h), Sur 57 → 52. Extensión posterior a la prueba: no decir «prueba ciega».
- **Demo (2:13).** Ver el recorrido en `docs/demo/README.md`. Tabla de abajo.
- **12 · Cierre.** Tres conclusiones; recomendación (pronosticar la razón, medirse contra la regla fuerte, reentrenar
  cada semana a 1 h, no apoyarse en el clima a 24 h en un evento extraordinario); CRISP-DM es un ciclo: cambiar el
  algoritmo movió 18 kW, cambiar el objetivo más de 1,200. Límites: un año, un evento, comparación con el COES en
  curso, seguimiento en vivo con pocos días.

## Demo, resumen

| Paso | Dónde | Dices |
|---|---|---|
| 1 · Hoy | pestaña 1 | Corre nuestros modelos sobre la demanda del COES; lo real llega hasta ayer; desde la línea punteada es pronóstico. Bajar a «Lo que dijimos para ayer». |
| 2 · Un día de El Niño | pestaña 2 (27-ago-2026, 19:00) | Pronosticó 4,810, fue 4,772. Tocar el pico: dijo 5,007, fue 5,027. Luego un clic en el título «¿Acertamos…?». |
| 3 · +2 °C | enlace «¿Y si hace más calor?» | El pico sube 8 MW (0.2 %); en 2026 el clima empeoró a 24 h. Si no responde, clic otra vez. |
| 4 · Confianza | cabecera | 10 de 10 meses, 71.9 MW a 24 h (−47 %), cobertura 91 %. Lee la cifra roja en vivo de la pantalla. Es seguimiento, no resultado. |
| 5 · Cierre | volver a la presentación | «El diseño se midió con instrumentos sintéticos; falta probarlo con personas.» |

Lo que no se dice: «tiempo real», «validado con usuarios», «el combinado está en vivo».

## Lo que cambia por exponer solo (para tener claro)

- **Rúbrica.** El guion advierte que la ausencia de un integrante cae en «Insuficiente» del criterio I (borrador hecho
  sin acceso al Aula). Eso no se puede arreglar hoy; avisa a la profesora antes o al empezar, en una frase.
- **Sin respaldo de pantalla.** Si se cae tu conexión no hay quien siga. Ten el celular listo para compartir datos y
  la laptop en cable.
- **Sin quien lleve el tiempo.** Cronómetro a la vista; los cortes de la tabla son para recuperar tiempo.
- **Las 10 preguntas finales** son tuyas todas. Las más probables están en `guia-defensa.md` (hoja de cifras y
  preguntas 31 a 34 sobre el COES y los deltas) y en «Preguntas probables de la profesora» del kit de la demo.
