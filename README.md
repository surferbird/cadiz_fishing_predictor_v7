# 🎣 Pesca Cádiz

Predicción semanal de jornadas de pesca desde playa para **lubina, dorada, sargo y herrera** en 21 playas y espigones de la provincia de Cádiz (Cádiz, San Fernando, Puerto Real, Chiclana y El Puerto de Santa María).

App web instalable (PWA) sin compilación: la interfaz está en `index.html` y un workflow de GitHub descarga cada 3 horas las mareas oficiales y los avisos de AEMET.

**La app no usa datos simulados.** Si no puede cargar los datos reales, muestra un error con el botón *Reintentar* en lugar de inventar una predicción.

## Fuentes de datos

| Dato | Fuente | Cómo llega a la app |
|---|---|---|
| Viento, rachas, presión | [Open-Meteo](https://open-meteo.com) (previsión) | El navegador la pide directamente (sin clave) |
| Oleaje, periodo, dirección, temperatura del agua | Open-Meteo Marine | Directo desde el navegador |
| Mareas (pleamar/bajamar y alturas) | **IHM** (Instituto Hidrográfico de la Marina), puerto de Cádiz | El workflow las guarda en `data/mareas.json` (el IHM publica en UTC; la app convierte a hora local) |
| Mareas, si falla el IHM | Open-Meteo `sea_level_height_msl` (modelo, no oficial) | La app lo indica en *Fuentes* |
| Avisos meteorológicos y costeros | **AEMET OpenData** (zonas «Litoral gaditano» y «Costa - Litoral gaditano») | El workflow los guarda en `data/avisos.json` (necesita clave gratuita) |
| Fase lunar, amanecer/atardecer y solunar | Cálculo astronómico en la propia app | — |

Cualquier aviso vigente de viento, costeros o tormentas en esas zonas marca como **No recomendable** las horas afectadas.

## Publicar en GitHub Pages

1. Crea un repositorio y sube **todos** los archivos respetando las carpetas (`scripts/` y `.github/workflows/`). Si usas la web de GitHub: *Add file → Create new file* y escribe la ruta completa en el nombre, por ejemplo `.github/workflows/deploy.yml`.
2. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
3. Opcional, para los avisos de AEMET: pide una clave gratuita en <https://opendata.aemet.es/centrodedescargas/altaUsuario> y guárdala en **Settings → Secrets and variables → Actions → New repository secret** con el nombre `AEMET_API_KEY`.
4. En la pestaña **Actions**, ejecuta *Datos y despliegue* con **Run workflow** (se ejecutará también en cada push a `main` y cada 3 horas).
5. La app quedará en `https://TU_USUARIO.github.io/NOMBRE_REPO/`. En el iPhone: Safari → Compartir → *Añadir a pantalla de inicio*.

### Comprobar que funciona

- Abre `…/data/mareas.json`: debe mostrar `"ok": true` y una lista de eventos. En la sección *Fuentes* de la app debe poner «IHM (Armada)».
- Abre `…/data/avisos.json`: con clave debe mostrar `"ok": true`; sin clave, `"ok": false` y la app avisa de que no puede vetar por avisos.
- Si alguno sale `"ok": false`, mira el registro del paso *Preparar sitio y descargar mareas*: el script imprime el motivo.

El script `scripts/fetch_data.py` se escribió a partir de la documentación pública del IHM y de AEMET y no se ha podido probar contra los servicios reales desde donde se generó. Los campos del IHM (`hora`, `altura`, `tipo`) y el formato del archivo de avisos de AEMET son lo primero que habría que ajustar si algo falla.

## Algoritmo

`S = 0,35·M + 0,25·V + 0,15·O + 0,10·P + 0,10·T + 0,05·L` (función `calc()` en `index.html`).
Veto: viento > 40 km/h, ola > 2 m o aviso AEMET vigente.
Parámetros por especie en `SPC`; playas (coordenadas, orientación y tipo de fondo) en `S`.

## Limitaciones conocidas

- **Coeficiente de marea estimado**, no oficial: `C = 20 + 100·A/AREF` con `AREF = 3,7 m` (constante `AREF` en `index.html`; es una aproximación a ajustar). Pendiente leer el coeficiente oficial del IHM.
- Las mareas del puerto de Cádiz se aplican a todas las playas; en la costa atlántica y en el interior de la bahía pueden diferir unos minutos.
- El viento y el oleaje son los de un **punto de referencia** (modelos de 5–25 km), no de cada playa; la orientación de la playa se usa para estimar la exposición. Las coordenadas y orientaciones son aproximadas: revisa el array `S`.
- El mapa es un esquema del litoral, sin batimetría real. Pendiente EMODnet y cartas náuticas.
- El diario se guarda solo en el navegador (`localStorage`).
- Los datos de oleaje y nivel del mar de Open-Meteo no sirven para navegación.

## Ejecutar en local

```bash
mkdir -p _site/data && cp index.html manifest.webmanifest sw.js icon-*.png _site/
AEMET_API_KEY=tu_clave python3 scripts/fetch_data.py   # opcional
cd _site && python3 -m http.server 8000                 # http://localhost:8000
```

## Atribución

Datos meteorológicos y marinos: [Open-Meteo.com](https://open-meteo.com) (CC BY 4.0). Mareas: © Instituto Hidrográfico de la Marina. Avisos: AEMET. Es una ayuda para planificar, no una garantía de capturas ni de seguridad: comprueba siempre los avisos oficiales, el estado del mar y el acceso antes de salir.
