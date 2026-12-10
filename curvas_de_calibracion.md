# Contexto Técnico: Curvas de Calibración, Análisis Térmico y Cambio de Fase

> **Propósito de este documento:** Servir como archivo de referencia técnica y contexto conceptual para la plataforma web interactiva del proyecto `Analisis_Temperatura` (**Frontend:** Nuxt 4 + Apache ECharts; **Backend:** Python 3.13 + Polars + SciPy + FastAPI). Reúne los fundamentos metrológicos, termodinámicos, experimentales (**ESP32 + 2× RTD Pt100 en sustancia y baño María**) y analíticos sobre **curvas de calibración**, **curvas térmicas de enfriamiento y calentamiento**, el fenómeno del ***plateau* (meseta térmica)**, el papel del **calor latente**, y la definición rigurosa de ***liquidus*** y ***solidus***.

---

## 1. ¿Qué es una Curva de Calibración en Análisis de Temperatura?

En el ámbito de la instrumentación térmica, la metrología y la ciencia de materiales, el término **curva de calibración** suele involucrar dos niveles complementarios e íntimamente ligados:

### 1.1. Curva de calibración instrumental (función de transferencia del sensor)
Es la relación matemática establecida experimentalmente entre la **señal cruda** de un sensor de temperatura (voltaje en $\text{mV}$ para termopares, resistencia en $\Omega$ para RTD/Pt100 o termistores, cuentas ADC o lectura sin corregir $T_{\text{leída}}$) y la **temperatura verdadera de referencia** ($T_{\text{ref}}$) conocida con trazabilidad metrológica:

$$T_{\text{real}} = f(S_{\text{medida}}) \quad \text{o bien} \quad \Delta T_{\text{corrección}}(T) = T_{\text{ref}} - T_{\text{leída}}$$

Su objetivo es corregir errores sistemáticos del sensor:
- **Error de cero (*offset*):** desplazamiento constante en toda la escala.
- **Error de ganancia o pendiente:** desviación proporcional al valor medido.
- **No linealidad:** curvatura inherente a la física del sensor (ej. relación resistencia-temperatura de termistores o fuerza electromotriz en termopares).
- **Deriva (*drift*):** cambio gradual de la respuesta del sensor por envejecimiento, ciclos térmicos o contaminación.

### 1.2. Curva térmica de cambio de fase (patrón de calibración por punto fijo)
Para construir una curva de calibración de alta exactitud, se necesita conocer temperaturas de referencia reproducibles y físicamente invariantes. Estas se obtienen registrando la **evolución de la temperatura en función del tiempo**, $T(t)$, durante la **solidificación (enfriamiento)** o **fusión (calentamiento)** de sustancias de alta pureza (puntos fijos termométricos, como los definidos en la **Escala Internacional de Temperatura de 1990 — ITS-90**).

En estas curvas térmicas de calibración, la transición de fase sólido $\leftrightarrow$ líquido genera una zona temporal característica de temperatura casi constante llamada ***plateau* (meseta térmica)**, cuyo valor de equilibrio (asociado al punto de ***liquidus***) constituye la referencia exacta para calibrar el sensor o caracterizar el material.

---

## 2. Métodos y Modelado de Curvas de Calibración Térmica

### 2.1. Calibración por puntos fijos vs. calibración por comparación

| Característica | Calibración por Puntos Fijos (ITS-90) | Calibración por Comparación |
| :--- | :--- | :--- |
| **Principio físico** | Transiciones de fase (punto triple, fusión o solidificación) de sustancias puras. | Comparación simultánea contra un termómetro patrón calibrado en un medio isotérmico. |
| **Curva experimental** | Curvas $T(t)$ con *plateau* de cambio de fase. | Pares de puntos $(S_{\text{sensor}}, T_{\text{patrón}})$ en varios escalones estables. |
| **Incertidumbre típica** | Muy baja (±0.0001 °C a ±0.01 °C). | Moderada (±0.01 °C a ±0.5 °C). |
| **Ejemplos de referencia** | Punto triple del $\text{H}_2\text{O}$ (0.01 °C), fusión de $\text{Ga}$ (29.7646 °C), solidificación de $\text{In}$ (156.5985 °C), $\text{Sn}$ (231.928 °C), $\text{Zn}$ (419.527 °C), $\text{Al}$ (660.323 °C). | Baños líquidos de aceite/agua, hornos de bloque seco (*dry-well*), cámaras climáticas. |

### 2.2. Modelos matemáticos frecuentes para la curva de calibración

1. **Ajuste lineal (rangos estrechos o sensores linealizados):**
   $$T_{\text{real}} = a_0 + a_1 \cdot T_{\text{leída}}$$
2. **Ajuste polinómico de grado $n$ (termopares y correcciones globales):**
   $$T_{\text{real}} = \sum_{k=0}^{n} c_k \cdot S^k$$
3. **Ecuación de Callendar–Van Dusen (RTD de platino, ej. Pt100):**
   - Para $T \ge 0\,{}^\circ\text{C}$:
     $$R(T) = R_0 \left(1 + A T + B T^2\right)$$
   - Para $T < 0\,{}^\circ\text{C}$:
     $$R(T) = R_0 \left(1 + A T + B T^2 + C (T - 100) T^3\right)$$
4. **Ecuación de Steinhart–Hart (termistores NTC):**
   $$\frac{1}{T(\text{K})} = A + B \ln(R) + C \left[\ln(R)\right]^3$$

### 2.3. Métricas de evaluación de la calibración
- **Residuales ($e_i = T_{\text{ref}, i} - \hat{T}_i$):** deben distribuirse aleatoriamente alrededor de cero; patrones curvos en los residuales indican que el modelo elegido subajusta la no linealidad real.
- **Error cuadrático medio (RMSE) y error máximo absoluto ($e_{\max}$):** cuantifican la desviación típica y el peor caso dentro del rango calibrado.
- **Histéresis térmica:** diferencia en la lectura al alcanzar una misma temperatura calentando frente a enfriando.
- **Incertidumbre expandida ($U = k \cdot u_c$):** combina la incertidumbre tipo A (estadística/repetibilidad) y tipo B (patrón, resolución del ADC, estabilidad del *plateau*, inmersión, gradiente térmico), habitualmente con factor de cobertura $k = 2$ ($\approx 95\,\%$ de confianza).

---

## 3. Física de las Curvas Térmicas ($T$ vs. $t$) y el Papel del Calor Latente

Para interpretar correctamente una curva de enfriamiento o calentamiento es fundamental distinguir dos formas de intercambio energético:

### 3.1. Calor sensible ($Q_s$)
Es la energía térmica que, al ser suministrada o extraída de un cuerpo, **produce un cambio de temperatura** sin alterar su estado de agregación. A nivel microscópico, modifica la **energía cinética promedio** de los átomos o moléculas:

$$Q_s = m \cdot c_p \cdot \Delta T$$

Donde:
- $m$: masa de la muestra ($\text{kg}$).
- $c_p$: calor específico a presión constante ($\text{J}\cdot\text{kg}^{-1}\cdot\text{K}^{-1}$), distinto en fase líquida ($c_{p,L}$) y fase sólida ($c_{p,S}$).
- $\Delta T$: variación de temperatura.

En la gráfica $T(t)$, las regiones gobernadas únicamente por calor sensible presentan una **pendiente pronunciada** ($\frac{dT}{dt} \ne 0$).

### 3.2. Calor latente de fusión/solidificación ($Q_L$)
Es la energía térmica absorbida o liberada durante un **cambio de fase a temperatura constante (o casi constante)**. A nivel microscópico, esta energía no modifica la energía cinética promedio (y por ello el termómetro no registra un cambio apreciable de temperatura), sino que se invierte en **romper o formar los enlaces de la red cristalina** (cambio de energía potencial interna / entalpía de cambio de fase):

$$Q_L = m \cdot \Delta H_f$$

Donde $\Delta H_f$ es la **entalpía específica de fusión** ($\text{J}\cdot\text{kg}^{-1}$):
- **En solidificación (enfriamiento):** la transformación de líquido desordenado a cristal ordenado es **exotérmica**; el material **libera** calor latente hacia el interior de la muestra, compensando el calor que escapa hacia el ambiente/horno.
- **En fusión (calentamiento):** la transformación de cristal ordenado a líquido desordenado es **endotérmica**; el material **absorbe** el calor suministrado por el horno para romper la estructura cristalina, impidiendo que la temperatura suba mientras queden cristales por fundir.

### 3.3. Balance energético (ecuación diferencial de la curva térmica)
Considerando una muestra de masa $m$ intercambiando calor con un entorno/horno a flujo neto $\dot{Q}_{\text{amb}}(t)$ (negativo al enfriar, positivo al calentar), el principio de conservación de la energía establece:

$$m \cdot c_p \cdot \frac{dT}{dt} = \dot{Q}_{\text{amb}}(T) + m \cdot \Delta H_f \cdot \frac{df_s}{dt}$$

Donde $f_s(t) \in [0, 1]$ es la **fracción sólida** en el instante $t$ (y la fracción líquida es $f_L = 1 - f_s$).

De esta ecuación se deducen directamente todos los regímenes de la curva:
1. **Sin cambio de fase ($\frac{df_s}{dt} = 0$):**
   $$\frac{dT}{dt} = \frac{\dot{Q}_{\text{amb}}(T)}{m \cdot c_p} \ne 0$$
   La temperatura cambia siguiendo una curva aproximadamente exponencial (ley de enfriamiento/calentamiento de Newton).
2. **Durante el cambio de fase en equilibrio (zona de *plateau*):**
   La tasa de liberación de calor latente durante la cristalización ($+m \Delta H_f \frac{df_s}{dt} > 0$) equilibra casi exactamente la pérdida de calor hacia el exterior ($\dot{Q}_{\text{amb}} < 0$):
   $$\dot{Q}_{\text{amb}}(T) + m \cdot \Delta H_f \cdot \frac{df_s}{dt} \approx 0 \implies \frac{dT}{dt} \approx 0$$
   Por eso la temperatura se "detiene" y forma la meseta térmica.

---

## 4. El *Plateau* (Meseta Térmica): Anatomía Detallada

El ***plateau*** (o meseta térmica / arresto térmico) es la **zona temporal de la curva $T(t)$ donde la temperatura permanece constante o casi constante ($\frac{dT}{dt} \approx 0$)** porque está ocurriendo activamente la transición de fase y el calor latente amortigua por completo el intercambio térmico con el entorno.

### 4.1. Esquema de la curva de enfriamiento (solidificación)

```text
Temperatura (T)
  ^
  |  \
  |   \   1. Enfriamiento del líquido
  |    \     (calor sensible, dT/dt < 0)
  |     \
  |      \         4. PLATEAU (meseta térmica: dT/dt ≈ 0)
  |       \           Coexisten líquido + sólido (0 < f_s < 1)
  |        \          El calor latente compensa la pérdida de calor
T_L --------\.......*=====================================*----------
  |          \     /  ^                                   ^ \
  |           \   /   | 3. Recalescencia                  |  \
  |            \_/    |    (liberación súbita de Q_L)     |   \  6. Enfriamiento
  |             ^     |                                   |    \    del sólido
  |             |     Inicio real del plateau             |     \   (dT/dt < 0)
  |    2. Sobreenfriamiento                               |      \
  |       (undercooling)                        5. Fin del plateau
  |       Se forma el primer                       Solidificación completa
  |       núcleo cristalino estable                (f_s = 1, Q_L agotado)
  +-------------------------------------------------------------------> Tiempo (t)
                    |<----------- Δt_plateau ------------>|
```

### 4.2. Secuencia cronológica exacta del *plateau* en solidificación

1. **Enfriamiento del líquido ($f_s = 0$):**
   La muestra está completamente fundida. Al perder calor sensible hacia el ambiente, $T$ desciende continuamente.
2. **Sobreenfriamiento (*supercooling* / *undercooling*) y formación del primer cristal:**
   - En un sistema ideal sin barrera cinética, el primer cristal aparecería exactamente al alcanzar la temperatura de equilibrio ($T_m$ o $T_L$).
   - En la realidad experimental, el líquido suele descender por debajo de $T_L$ (desde décimas de grado hasta varios grados Celsius, según el material y la pureza) sin solidificar todavía. Esto ocurre porque formar un embrión cristalino estable exige vencer una barrera energética interfacial (energía libre crítica de nucleación $\Delta G^*$).
   - En el **mínimo de sobreenfriamiento ($T_{\min}$)** ocurre la **nucleación**: se forman los primeros cristales estables (nucleación heterogénea en las paredes del crisol/termopozo o nucleación homogénea).
3. **Recalescencia:**
   Una vez formado el primer cristal, el crecimiento cristalino inicial en el líquido sobreenfriado es muy rápido. Se libera bruscamente una gran cantidad de **calor latente**, haciendo que la temperatura **suba repentinamente** desde $T_{\min}$ hasta recuperar la temperatura de equilibrio del cambio de fase.
4. **Región del *plateau* (crecimiento de la fase sólida, $0 < f_s < 1$):**
   - La temperatura se estabiliza en una meseta casi horizontal.
   - Comienza efectivamente cuando se establece la interfaz sólido-líquido estable tras la formación de los primeros cristales y la recalescencia.
   - Durante todo este intervalo ($\Delta t_{\text{plateau}}$), el líquido restante se transforma progresivamente en sólido. El calor latente liberado por cada porción de líquido que cristaliza sostiene la temperatura constante frente al enfriamiento externo.
5. **Fin del *plateau* (solidificación completa, $f_s = 1$):**
   - Cuando la última fracción de líquido cristaliza, el bloque está **completamente solidificado**.
   - Al agotarse el líquido, $\frac{df_s}{dt} \to 0$ y **deja de liberarse calor latente**.
   - La curva presenta un "hombro" o codo descendente (*roll-off*): la pendiente $\frac{dT}{dt}$ se vuelve marcadamente negativa de nuevo.
6. **Enfriamiento del sólido ($f_s = 1$):**
   La muestra sólida vuelve a perder únicamente calor sensible, descendiendo hacia la temperatura del horno o ambiente.

### 4.3. ¿Qué determina la duración del *plateau* ($\Delta t_{\text{plateau}}$)?
Integrando el balance energético durante la meseta (cuando $T \approx T_m$ es casi constante y el flujo de calor al entorno es aproximadamente constante $\dot{Q}_{\text{amb}} \approx -h A (T_m - T_{\text{horno}})$):

$$\Delta t_{\text{plateau}} \approx \frac{m \cdot \Delta H_f}{|\dot{Q}_{\text{amb}}|} \approx \frac{m \cdot \Delta H_f}{h \cdot A \cdot (T_m - T_{\text{horno}})}$$

Por lo tanto, el *plateau* será **más largo y estable** cuando:
- Mayor sea la masa de la muestra ($m$).
- Mayor sea su calor latente específico ($\Delta H_f$).
- Menor sea la diferencia de temperatura con el horno/ambiente ($|T_m - T_{\text{horno}}|$), es decir, enfriamiento lento y controlado (en celdas ITS-90 típicas, el horno se ajusta solo 0.5 °C a 1.5 °C por debajo de $T_m$, logrando *plateaus* que duran horas).

### 4.4. ¿Por qué en la realidad el *plateau* es "casi constante" y no perfectamente plano?
Incluso en sustancias comerciales de alta pureza (99.99 % o superior), el *plateau* suele mostrar una ligera inclinación (pendiente ligeramente negativa al enfriar, o ligeramente positiva al calentar) y bordes redondeados debido a:
1. **Segregación de impurezas:** la mayoría de las impurezas son más solubles en el líquido que en el cristal sólido (coeficiente de reparto $k_0 < 1$). A medida que avanza la solidificación, las impurezas se expulsan hacia el líquido remanente, aumentando su concentración y **reduciendo progresivamente la temperatura de equilibrio** del líquido restante (descenso crioscópico).
2. **Gradientes térmicos espaciales:** el calor sale por las paredes externas del crisol; la periferia solidifica antes que el centro donde está el sensor, redondeando el final del *plateau*.
3. **Resistencia térmica del sensor y termopozo:** introduce un leve retardo temporal (inercia térmica).
4. **Naturaleza de mezclas o aleaciones:** si el material no es puro ni de composición eutéctica exacta, la transformación ocurre a lo largo de un rango de temperaturas ($T_L - T_S$), transformando el *plateau* horizontal en una zona de pendiente reducida (arresto parcial).

---

## 5. El *Liquidus* ($T_L$) y el *Solidus* ($T_S$): Definición Exacta y Relación con Fusión y Solidificación

Comprender con precisión el concepto de ***liquidus*** (y su contraparte, el ***solidus***) es esencial para evitar errores de interpretación en curvas de calentamiento y enfriamiento.

### 5.1. Definiciones termodinámicas estrictas

- **Temperatura de *Liquidus* ($T_L$):**
  Es la temperatura límite **por encima de la cual el material es 100 % líquido** en equilibrio termodinámico. Dicho de otro modo, es la frontera superior de la región bifásica (líquido + sólido).
  - **En calentamiento (curva de fusión):** es el instante exacto en que **el último cristal sólido desaparece** y toda la muestra pasa a ser completamente líquida ($f_L = 1$, $f_s = 0$).
  - **En enfriamiento (curva de solidificación):** es la temperatura de equilibrio en la que **comienza a formarse el primer cristal sólido** desde el líquido ($f_s \to 0^+$), suponiendo ausencia de sobreenfriamiento cinético.

- **Temperatura de *Solidus* ($T_S$):**
  Es la temperatura límite **por debajo de la cual el material es 100 % sólido** en equilibrio termodinámico. Es la frontera inferior de la región bifásica.
  - **En calentamiento (curva de fusión):** es el instante en que **empieza a fundir** el sólido (aparece la primera gota de líquido, $f_L \to 0^+$).
  - **En enfriamiento (curva de solidificación):** es el punto donde **termina la solidificación** (desaparece la última gota de líquido, $f_s = 1$).

### 5.2. Aclaración crítica sobre la curva de calentamiento (fusión)

Es muy importante distinguir dos eventos durante la fusión:

```text
Temperatura (T)
  ^
  |                                                  /  4. Calentamiento
  |                                                 /      del líquido
  |                                                /       (100 % líquido)
  |                                               /
T_L ---------------------------------------------*-----------------------
  |                                            / ^
  |                3. PLATEAU DE FUSIÓN       /  |  LIQUIDUS (T_L):
  |                  (coexisten sólido +     /   |  El último cristal
  |                   líquido; se absorbe   /    |  desaparece (f_L = 1)
  |                   calor latente Q_L)   /     |  (fin de la fusión)
T_S -----------------*====================*
  |                 /^
  |                / |  SOLIDUS (T_S):
  |               /  |  Empieza a fundir (f_L > 0)
  |              /   |  (aparece el primer líquido)
  |  1. Calent. /
  |  del sólido/
  +-------------------------------------------------------------------> Tiempo (t)
                     |<--- Fusión activa -->|
```

> **Nota clave sobre sustancia pura vs. sustancia con impurezas / aleación:**
> - **En una sustancia perfectamente pura (1 componente, ideal):** $T_S = T_L = T_m$. Tanto el inicio de la fusión como la desaparición del último cristal ocurren a la **misma temperatura** $T_m$, y el *plateau* es completamente plano. En este caso límite, hablar de "la temperatura a la que funde" y "la temperatura a la que desaparece el último cristal" coincide numéricamente en $T_m$.
> - **En cualquier sustancia real (con trazas de impurezas) o en una aleación no eutéctica:** existe un intervalo finito $T_S < T_L$.
>   - La fusión **empieza** en $T_S$ (*solidus*, cuando el sólido con impurezas comienza a licuarse).
>   - La temperatura sube gradualmente a lo largo del *plateau* de fusión conforme la fracción fundida $F$ aumenta de $0 \to 1$.
>   - La fusión **termina** en $T_L$ (*liquidus*), que es exactamente **cuando el último cristal desaparece**.

### 5.3. Por qué el *liquidus* es el punto de referencia en calibración (Relación $T$ vs. $1/F$)

En metrología de temperatura (celdas de punto fijo ITS-90) y análisis de pureza por calorimetría/curvas térmicas, la presencia de una pequeña fracción molar de impurezas solubles en el líquido ($x_{\text{imp}}$) obedece la **ecuación de depresión del punto de congelación (van 't Hoff / Raoult)**:

$$T(F) = T_{\text{puro}} - \frac{R \cdot T_{\text{puro}}^2}{\Delta H_f} \cdot \frac{x_{\text{imp}}}{F} = T_{\text{puro}} - \frac{x_{\text{imp}}}{A \cdot F}$$

Donde:
- $F \in (0, 1]$ es la **fracción fundida** (equivalente a $f_L$).
- $A = \frac{\Delta H_f}{R T_{\text{puro}}^2}$ es la primera constante crioscópica del material.
- $T_{\text{puro}}$ es el punto de fusión teórico del material 100 % puro.

Consecuencias prácticas directas:
1. **Al inicio de la fusión ($F \to 0$):** todas las impurezas están concentradas en la minúscula cantidad de líquido inicial $\implies \frac{x_{\text{imp}}}{F}$ es grande $\implies$ la temperatura medida está fuertemente deprimida (por debajo del valor verdadero).
2. **Al final de la fusión ($F \to 1$, cuando desaparece el último cristal):** las impurezas están completamente diluidas en todo el volumen líquido $\implies \frac{x_{\text{imp}}}{F}$ alcanza su valor mínimo $\implies$ la temperatura alcanza el **punto de *liquidus* ($T_L$)**, que es el punto de la curva más cercano a $T_{\text{puro}}$:
   $$T_L = T(F=1) = T_{\text{puro}} - \frac{x_{\text{imp}}}{A}$$
3. **Al inicio de la solidificación (justo después de la recalescencia, cuando $f_s \to 0$ y $F \to 1$):** el líquido aún tiene su concentración original mínima de impurezas, por lo que el **máximo del *plateau* de enfriamiento** también coincide con el **punto de *liquidus* ($T_L$)**. Conforme avanza la solidificación ($F$ disminuye), la temperatura cae gradualmente porque las impurezas se concentran en el líquido remanente.

Por esta razón física fundamental, **en calibración térmica por puntos fijos el valor de referencia asignado al punto fijo es el punto de *liquidus***:
- En una **curva de congelación**, se toma el valor máximo estable del *plateau* tras la recalescencia (extrapolado a fracción solidificada $f_s = 0$).
- En una **curva de fusión**, se toma el valor al final del *plateau* cuando el último cristal desaparece (fracción fundida $F = 1$, obtenido gráficamente ajustando $T$ vs. $1/F$ en la zona central del *plateau* y evaluando en $1/F = 1$).

---

## 6. Tabla Comparativa: Enfriamiento vs. Calentamiento y Puro vs. Aleación

### 6.1. Enfriamiento (Solidificación) vs. Calentamiento (Fusión)

| Aspecto | Curva de Enfriamiento (Solidificación) | Curva de Calentamiento (Fusión) |
| :--- | :--- | :--- |
| **Dirección de fase** | Líquido $\to$ Sólido ($f_s: 0 \to 1$) | Sólido $\to$ Líquido ($f_L: 0 \to 1$) |
| **Calor latente ($Q_L$)** | **Liberado** (exotérmico); frena la caída de $T$. | **Absorbido** (endotérmico); frena la subida de $T$. |
| **Sobreenfriamiento / Sobrecalentamiento** | El **sobreenfriamiento** es muy común y marcado antes de la nucleación. | El sobrecalentamiento sólido rara vez ocurre; la fusión inicia sin barrera apreciable en la superficie cristalina. |
| **Recalescencia** | Presente (repunte de $T$ al formarse los primeros cristales). | Ausente. |
| **Posición del *Liquidus* ($T_L$)** | Al **inicio** del *plateau* (máximo tras la recalescencia, $f_s \to 0$). | Al **final** del *plateau* (desaparece el último cristal, $f_L \to 1$). |
| **Posición del *Solidus* ($T_S$)** | Al **final** del *plateau* (solidificación completa, $f_s = 1$). | Al **inicio** del *plateau* (empieza a fundir, $f_L \to 0$). |
| **Uso preferido en metrología** | Preferida para metales de punto medio/alto ($\text{In, Sn, Zn, Al, Ag}$) por su gran estabilidad. | Preferida para metales con enorme sobreenfriamiento (ej. **Galio**, punto de fusión 29.7646 °C) o calibración de DSC. |

### 6.2. Sustancia Pura / Eutéctica vs. Aleación No Eutéctica

| Característica | Sustancia Pura o Aleación Eutéctica | Aleación No Eutéctica / Mezcla Multicomponente |
| :--- | :--- | :--- |
| **Relación $T_S$ y $T_L$** | $T_S = T_L = T_m$ (cambio isotérmico). | $T_S < T_L$ (intervalo de solidificación $\Delta T = T_L - T_S$). |
| **Forma del *plateau*** | Meseta horizontal bien definida ($\frac{dT}{dt} \approx 0$). | Cambio de pendiente (meseta inclinada o "arresto parcial") entre $T_L$ y $T_S$; puede presentar un segundo *plateau* plano si existe transformación eutéctica secundaria. |
| **Identificación en $T(t)$** | Directa por meseta horizontal. | Requiere análisis de derivadas ($\frac{dT}{dt}$ y $\frac{d^2T}{dt^2}$) para ubicar los quiebres exactos de $T_L$ y $T_S$. |

---

## 7. Análisis Computacional y Detección de Eventos en Datos $T(t)$

Esta sección detalla cómo procesar numéricamente curvas experimentales de temperatura (por ejemplo, en Python con `numpy` y `scipy`) para extraer el *plateau*, el *liquidus*, el *solidus* y el calor latente de manera reproducible y robusta.

### 7.1. Preprocesamiento y cálculo de derivadas
Las derivadas numéricas amplifican el ruido de medición (ruido electrónico, cuantización ADC). Antes de diferenciar:
1. Verificar uniformidad del paso de tiempo $\Delta t$ (o interpolar a una malla uniforme).
2. Aplicar un **filtro Savitzky–Golay** (`scipy.signal.savgol_filter`) en lugar de una media móvil simple:
   - Ajusta polinomios locales (orden 2 o 3) en ventanas móviles.
   - Preserva mucho mejor la altura de picos (como la recalescencia) y la posición temporal de los codos (*liquidus* / *solidus*) sin desfase.
   - Permite calcular directamente la primera derivada $\frac{dT}{dt}$ (`deriv=1`) y la segunda derivada $\frac{d^2T}{dt^2}$ (`deriv=2`).

### 7.2. Firmas matemáticas de cada evento en $T(t)$, $\frac{dT}{dt}$ y $\frac{d^2T}{dt^2}$

| Evento físico | En $T(t)$ | En $\frac{dT}{dt}$ | En $\frac{d^2T}{dt^2}$ |
| :--- | :--- | :--- | :--- |
| **Mínimo de sobreenfriamiento ($T_{\min}$)** | Mínimo local justo antes de subir. | Cruce por cero de negativo a positivo ($- \to +$). | Positiva ($\frac{d^2T}{dt^2} > 0$). |
| **Recalescencia (enfriamiento)** | Subida rápida de temperatura. | Pico positivo ($\frac{dT}{dt} > 0$). | Cambia de $+$ a $-$ en el punto de inflexión. |
| **Máximo de *plateau* / $T_L$ (enfriamiento)** | Máximo local tras recalescencia. | Cruce por cero de positivo a negativo ($+ \to -$). | Negativa ($\frac{d^2T}{dt^2} < 0$). |
| **Zona de *plateau*** | Temperatura casi constante. | $|\frac{dT}{dt}| < \epsilon$ durante un intervalo sostenido $\Delta t_{\min}$. | Cercana a $0$. |
| **Fin de solidificación / $T_S$ (enfriamiento)** | Codo descendente (salida de meseta). | Caída abrupta hacia valores más negativos (mínimo local en $\frac{dT}{dt}$). | Pico negativo pronunciado (máxima curvatura hacia abajo). |
| **Inicio de fusión / $T_S$ (calentamiento)** | Quiebre hacia arriba más lento (entrada a meseta). | Caída brusca desde pendiente positiva hacia $\approx 0$. | Pico negativo al entrar en la meseta. |
| **Fin de fusión / $T_L$ (calentamiento)** | Codo ascendente (desaparece el último cristal). | Aumento brusco de $\approx 0$ hacia pendiente positiva de líquido. | Pico positivo pronunciado (máxima curvatura hacia arriba) o intersección de tangentes. |

### 7.3. Métodos estándar para determinar $T_L$, *plateau* y calor latente

1. **Detección del *plateau* por umbral en derivada + duración mínima:**
   - Buscar segmentos contiguos donde $\left|\frac{dT}{dt}\right| \le \epsilon$ (donde $\epsilon$ se elige acorde al ruido y a la tasa de enfriamiento base, por ejemplo, 5 %–10 % de la pendiente del líquido).
   - Filtrar falsos positivos exigiendo una duración mínima $\Delta t \ge \Delta t_{\min}$.
   - La temperatura característica del *plateau* en solidificación de sustancia pura suele reportarse como el máximo tras la recalescencia (estimador de $T_L$) o la mediana/promedio del tramo inicial-central estable (ej. entre el 10 % y el 50 % de la duración de la meseta, antes del efecto de segregación de impurezas).

2. **Método de intersección de tangentes (curvas de fusión y DSC/DTA):**
   - Para hallar $T_S$ (*onset* de fusión): intersección entre la recta tangente a la línea base del sólido y la tangente de máxima pendiente de la transición.
   - Para hallar $T_L$ (desaparición del último cristal): intersección entre la tangente de la meseta de fusión y la tangente del tramo lineal del líquido posterior a la fusión (o bien el punto en el que $\frac{dT}{dt}$ recupera la curva base del líquido).

3. **Método de la línea base newtoniana (análisis térmico diferencial / CA-CCTA) para cuantificar calor latente y fracción sólida $f_s(t)$:**
   - Se ajusta una **curva base** $\left(\frac{dT}{dt}\right)_{\text{base}}$ usando únicamente los tramos sin cambio de fase (líquido puro antes del inicio y sólido puro después del final), modelando la pérdida al ambiente:
     $$\left(\frac{dT}{dt}\right)_{\text{base}} = -k (T - T_{\text{amb}})$$
   - A partir del balance energético, la diferencia entre la derivada medida y la línea base es proporcional a la tasa de liberación de calor latente:
     $$\frac{\Delta H_f}{c_p} \cdot \frac{df_s}{dt} = \left(\frac{dT}{dt}\right)_{\text{medida}} - \left(\frac{dT}{dt}\right)_{\text{base}}$$
   - Integrando en el tiempo desde el inicio de solidificación ($t_{\text{inicio}}$) hasta el fin ($t_{\text{fin}}$):
     $$\frac{\Delta H_f}{c_p} = \int_{t_{\text{inicio}}}^{t_{\text{fin}}} \left[ \left(\frac{dT}{dt}\right)_{\text{medida}} - \left(\frac{dT}{dt}\right)_{\text{base}} \right] dt$$
   - Y la fracción sólida acumulada en cualquier instante $t \in [t_{\text{inicio}}, t_{\text{fin}}]$ se obtiene normalizando la integral parcial:
     $$f_s(t) = \frac{\int_{t_{\text{inicio}}}^{t} \left[ \left(\frac{dT}{dt}\right)_{\text{medida}} - \left(\frac{dT}{dt}\right)_{\text{base}} \right] d\tau}{\int_{t_{\text{inicio}}}^{t_{\text{fin}}} \left[ \left(\frac{dT}{dt}\right)_{\text{medida}} - \left(\frac{dT}{dt}\right)_{\text{base}} \right] d\tau}$$

---

## 8. Fuentes de Error Comunes y Buenas Prácticas Experimentales

1. **Confundir el mínimo de sobreenfriamiento con la temperatura de cambio de fase:**
   El mínimo $T_{\min}$ depende de la velocidad de enfriamiento, la rugosidad del crisol y la presencia de núcleos extraños; **no es una propiedad termodinámica de equilibrio**. Siempre debe usarse el *plateau* posterior a la recalescencia.
2. **Velocidad de enfriamiento o calentamiento excesiva:**
   Tasas muy rápidas generan gradientes térmicos severos dentro de la muestra: el exterior ya está sólido mientras el centro sigue líquido (o viceversa), lo que **acorta el *plateau***, redondea las transiciones y desplaza artificialmente $T_L$ (hacia arriba al calentar, hacia abajo al enfriar).
3. **Error de inmersión y conducción por el vástago del sensor:**
   Si el termopar o RTD no está suficientemente sumergido en el centro térmico de la muestra, el calor conducido por los cables metálicos hacia el exterior altera la lectura en el *plateau*.
4. **Confundir *solidus* con *liquidus* en fusión:**
   Durante el calentamiento de un material real con impurezas o de una aleación, el inicio de fusión marca el *solidus* ($T_S$), mientras que el ***liquidus*** ($T_L$) corresponde al **final de la fusión**, cuando el último cristal sólido desaparece.
5. **Contaminación de la muestra o ciclos térmicos repetidos:**
   La oxidación o disolución de impurezas del crisol en el material de referencia deprime el *liquidus* y aumenta la pendiente del *plateau* con el tiempo.
6. **Extrapolación fuera del rango calibrado:**
   Una curva de calibración instrumental ($T_{\text{real}} = f(S)$) es válida únicamente entre el punto fijo o de comparación más bajo y el más alto utilizados; extrapolar polinomios fuera del rango introduce errores que crecen rápidamente.

---

## 9. Glosario Rápido de Referencia

- **Curva de calibración:** Relación matemática entre la lectura de un sensor y la temperatura verdadera de referencia, o bien la curva térmica $T(t)$ de un punto fijo usada para obtener dicha referencia.
- **Calor sensible ($Q_s$):** Calor transferido que provoca cambio de temperatura sin cambio de fase.
- **Calor latente ($Q_L$):** Calor absorbido o liberado durante un cambio de fase para romper o formar la estructura cristalina sin variar la temperatura en equilibrio.
- ***Plateau* (meseta térmica):** Tramo temporal de la curva $T(t)$ donde $\frac{dT}{dt} \approx 0$ durante el cambio de fase (desde la formación de los primeros cristales estables hasta la solidificación completa en enfriamiento, o desde el inicio de fusión hasta la desaparición del último cristal en calentamiento).
- **Sobreenfriamiento (*undercooling* / *supercooling*):** Descenso temporal del líquido por debajo de $T_L$ antes de que comience la nucleación cristalina.
- **Nucleación:** Formación de los primeros núcleos cristalinos estables a partir del líquido.
- **Recalescencia:** Aumento brusco de temperatura desde el mínimo de sobreenfriamiento hasta el *plateau* debido a la liberación súbita de calor latente al iniciar la cristalización.
- ***Liquidus* ($T_L$):** Temperatura por encima de la cual el sistema es 100 % líquido en equilibrio; en calentamiento es cuando **el último cristal desaparece**, y en enfriamiento es la temperatura de equilibrio a la que **comienza a formarse el primer cristal**.
- ***Solidus* ($T_S$):** Temperatura por debajo de la cual el sistema es 100 % sólido en equilibrio; en calentamiento es cuando **empieza a fundir** (aparece el primer líquido), y en enfriamiento es cuando **termina la solidificación completa**.
- **Fracción fundida ($F$ o $f_L$) / Fracción sólida ($f_s$):** Proporción de masa en estado líquido o sólido en un instante dado ($f_L + f_s = 1$).
- **Curva diferencial ($\Delta T$):** Diferencia instantánea entre la temperatura de la sustancia y la del baño María ($\Delta T = T_{\text{sustancia}} - T_{\text{baño}}$); revela con alta sensibilidad los eventos endotérmicos y exotérmicos de calor latente.

---

## 10. Configuración Experimental: ESP32 + 2× RTD Pt100 (Sustancia y Baño María)

En el montaje experimental del proyecto `Analisis_Temperatura`, la adquisición de datos se realiza mediante un microcontrolador **ESP32** conectado a **dos sensores RTD (Resistance Temperature Detector) tipo Pt100**, cuyos registros se exportan a archivos de **Excel (`.xlsx`)** para su análisis posterior.

### 10.1. Disposición física de los dos sensores Pt100

```text
             ┌──────────────────────────────────────┐
             │        ESP32 (Adquisición SPI)       │
             │   2× MAX31865 (Conversor RTD-Digital)│
             └──────────┬────────────────┬──────────┘
                        │ Pt100 #1       │ Pt100 #2
                        ▼                ▼
             ┌──────────────────────────────┐
             │   Baño María (Medio térmico) │
             │      ┌──────────────┐        │
             │      │  Recipiente  │   ●────┼── Pt100 Baño María (T_baño)
             │      │  Sustancia   │        │   Mide la temperatura del medio
             │      │      ●───────┼────────┼── Pt100 Sustancia (T_sustancia)
             │      │              │        │   Mide el cambio de fase interno
             │      └──────────────┘        │
             └──────────────────────────────┘
```

1. **Pt100 #1 — Sensor en la sustancia ($T_{\text{sustancia}}$):**
   - Ubicado en el centro térmico de la muestra de estudio, evitando el contacto directo con las paredes del recipiente.
   - Registra directamente la evolución térmica de la sustancia: sobreenfriamiento, recalescencia, ***plateau*** de cambio de fase, ***solidus*** y ***liquidus***.
2. **Pt100 #2 — Sensor en el baño María ($T_{\text{baño}}$):**
   - Sumergido en el fluido del baño María (agua, aceite térmico o mezcla refrigerante) encargado de calentar o enfriar la sustancia de manera controlada y homogénea.
   - Proporciona la **temperatura real de frontera (entorno térmico)** en cada instante $t$, en lugar de depender de una temperatura ambiente fija supuesta.

### 10.2. Consideraciones de instrumentación (RTD Pt100 + ESP32)
- **Principio del Pt100:** resistencia de platino de 100.0 Ω a 0 °C con coeficiente térmico $\alpha \approx 0.00385\,\Omega/(\Omega \cdot {}^\circ\text{C})$ (norma IEC 60751), gobernado por la ecuación de **Callendar–Van Dusen** (Sección 2.2).
- **Acondicionamiento en ESP32:** habitualmente se utilizan dos módulos **MAX31865** (bus SPI con pines `CS` independientes) en configuración de **3 o 4 hilos** para compensar la resistencia de los cables largos.
- **Filtrado de fallos de lectura:** ante desconexión momentánea, cortocircuito o error SPI en el MAX31865, el registro puede incluir valores atípicos extremos (p. ej. −242 °C, 988 °C o `NaN`). El pipeline de Polars descarta o marca automáticamente valores fuera del rango físico válido del Pt100 (`[-200, 850] °C`).
- **Calibración relativa entre ambos Pt100:** antes de comparar magnitudes absolutas, conviene verificar el *offset* entre ambos sensores sumergiéndolos juntos en un baño isotérmico (p. ej. hielo fundente a 0.0 °C).

### 10.3. Ventaja científica del arreglo dual: Análisis Térmico Diferencial ($\Delta T$)

Medir simultáneamente $T_{\text{sustancia}}(t)$ y $T_{\text{baño}}(t)$ convierte el montaje en un sistema análogo a un **Análisis Térmico Diferencial (DTA)** de bajo costo:

$$\Delta T(t) = T_{\text{sustancia}}(t) - T_{\text{baño}}(t)$$

1. **Durante el calentamiento (fusión):**
   - El baño María está más caliente que la sustancia ($T_{\text{baño}} > T_{\text{sustancia}}$, por lo que $\Delta T < 0$).
   - Al alcanzar el ***solidus*** ($T_S$) y entrar al ***plateau*** de fusión, la sustancia absorbe **calor latente** y frena su subida mientras el baño María sigue calentándose $\implies$ **$\Delta T(t)$ forma un valle endotérmico pronunciado** (se hace mucho más negativo).
   - Al desaparecer el último cristal (**punto de *liquidus*, $T_L$**), cesa la absorción de calor latente y $T_{\text{sustancia}}$ acelera rápidamente para alcanzar a $T_{\text{baño}}$, produciendo un retorno brusco de $\Delta T(t)$ hacia su línea base.
2. **Durante el enfriamiento (solidificación):**
   - El baño María está más frío que la sustancia ($T_{\text{baño}} < T_{\text{sustancia}}$, por lo que $\Delta T > 0$).
   - Tras el sobreenfriamiento y la recalescencia, la liberación de **calor latente** sostiene a la sustancia en el ***plateau*** mientras el baño María continúa enfriándose $\implies$ **$\Delta T(t)$ genera un pico exotérmico positivo bien definido**.
   - Cuando termina la solidificación completa ($f_s = 1$, *solidus* $T_S$), $\Delta T(t)$ decae exponencialmente hacia cero.
3. **Balance térmico exacto con $T_{\text{baño}}(t)$:**
   La ecuación de la línea base newtoniana (Sección 7.3) se vuelve mucho más precisa usando la temperatura medida del baño en lugar de una constante:
   $$\left(\frac{dT_{\text{sustancia}}}{dt}\right)_{\text{base}} = k \cdot \left(T_{\text{baño}}(t) - T_{\text{sustancia}}(t)\right) = -k \cdot \Delta T(t)$$
   Donde $k = \frac{U \cdot A}{m \cdot c_p}$ se ajusta por mínimos cuadrados sobre las regiones puramente líquida y puramente sólida. Integrando la diferencia entre $\frac{dT_{\text{sustancia}}}{dt}$ medida y esta línea base se obtiene la evolución de la **fracción transformada** ($f_s(t)$ o $f_L(t)$) y una medida proporcional al **calor latente** $\frac{\Delta H_f}{c_p}$.

---

## 11. Arquitectura de Software de la Aplicación Web (`Analisis_Temperatura`)

El proyecto transforma los archivos Excel capturados por la ESP32 en un entorno web interactivo dividido en dos servicios desacoplados:

### 11.1. Stack Tecnológico
- **Backend (`backend/`):**
  - **Python 3.13** (compatible con `>=3.12`) + **FastAPI** + **Pydantic v2**.
  - **Polars** (`polars` + `fastexcel` / `openpyxl`): ingesta de archivos Excel (`.xlsx`), detección automática de columnas, normalización temporal a segundos relativos (`time_s`), limpieza vectorizada de valores atípicos de Pt100, cálculo de $\Delta T$ y exportación CSV.
  - **SciPy / NumPy:** filtrado Savitzky–Golay, primera y segunda derivada ($\frac{dT}{dt}$, $\frac{d^2T}{dt^2}$), detección algorítmica del *plateau*, sobreenfriamiento, recalescencia, *liquidus*, *solidus*, línea base newtoniana y fracción de fase.
- **Frontend (`frontend/`):**
  - **Nuxt 4** (Vue 3, TypeScript, arquitectura `app/`).
  - **Apache ECharts:** gráficas interactivas sincronizadas (`echarts.connect`) con zoom/pan, tooltips multi-sensor, sombreado del ***plateau*** (`markArea`), marcadores de ***liquidus***, ***solidus*** y **sobreenfriamiento** (`markPoint` / `markLine`), y exportación a imagen.

### 11.2. Esquema Flexible de Entrada Excel (`.xlsx`)
El cargador en Polars acepta archivos Excel con cualquier nombre de columnas mediante detección heurística y mapeo manual en la interfaz. Esquema recomendado desde la ESP32:

| Columna sugerida | Tipo / Unidad | Descripción |
| :--- | :--- | :--- |
| `tiempo_s` (o `timestamp`, `ms`, `tiempo_min`) | Numérico o `Datetime` | Marca temporal del muestreo de la ESP32 (convertida internamente a `time_s` desde $t=0$). |
| `temp_sustancia` (o `pt100_sustancia`, `t1`) | `Float64` (°C) | Lectura del RTD Pt100 sumergido en la sustancia. |
| `temp_bano` (o `pt100_bano`, `t2`) | `Float64` (°C) | Lectura del RTD Pt100 sumergido en el baño María. |

### 11.3. Endpoints REST Principales (Backend $\leftrightarrow$ Frontend)
- `GET /api/health` — Estado del servidor y versiones activas de Python y Polars.
- `GET /api/samples` — Listado de archivos Excel de ejemplo precargados (enfriamiento/solidificación y calentamiento/fusión).
- `POST /api/excel/inspect` — Inspecciona un `.xlsx`, devuelve hojas disponibles, columnas, mapeo sugerido y vista previa de filas.
- `POST /api/excel/analyze` — Ejecuta el pipeline completo en Polars + SciPy y devuelve series procesadas, métricas del *plateau*, *liquidus*, *solidus*, sobreenfriamiento, diferencial $\Delta T$, fracción de fase y evaluación opcional de calibración contra una $T_{\text{ref}}$.
- `POST /api/excel/export-csv` — Exporta los datos procesados y etiquetados (`in_plateau`, `delta_t`, `dt_dt`, `phase_fraction`) directamente desde Polars en formato CSV.
