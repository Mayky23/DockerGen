# Changelog

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [2.1] - 2026-12-25

### Corregido
- Variables de entorno con aspecto de número: una contraseña como `1e10` se guardaba sin comillas y Docker Compose la entregaba al contenedor como `1e+10`. Ahora los valores van siempre entre comillas.
- Si se rehacía un servicio sin healthcheck, los que esperaban a que estuviera `healthy` conservaban esa condición y Compose no podía arrancarlos. Ahora pasan a esperar solo a que arranque, y se avisa.
- Las imágenes terminadas en `@` sin digest (`nginx@`) se daban por buenas.

### Añadido
- Pruebas automáticas en `tests/`. Si `docker compose` está instalado, comprueban también que lee los mismos valores que se escribieron.

## 2.0 - 2026-10-01

Este archivo empieza en la versión 2.0. Qué incluye:

- Herramienta interactiva `DockerGen.py` para generar ficheros `docker-compose.yml` de forma guiada y validada.
- Configuración de múltiples servicios: imagen o build, puertos, variables de entorno, volúmenes, redes, healthcheck y límites de CPU/memoria.
- Validación de cada dato con detección de nombres y puertos duplicados y de dependencias circulares.
- Vista previa del YAML con resaltado de sintaxis y validación con `docker compose config`.
- Comprobación e instalación automática de dependencias (`rich`, `PyYAML`), con soporte de entorno virtual (PEP 668).

## Versiones anteriores

Sus cambios están en el [historial de commits](https://github.com/Mayky23/DockerGen/commits/main).

| Versión | Fecha |
| --- | --- |
| 1.2 | 2025-03-13 |
| 1.1 | 2025-03-08 |
| 1.0 | 2025-03-08 |

[2.1]: https://github.com/Mayky23/DockerGen/releases/tag/v2.1.0
