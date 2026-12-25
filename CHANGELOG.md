# Changelog

Todos los cambios notables de este proyecto se documentan en este archivo.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y el proyecto adopta [Versionado Semántico](https://semver.org/lang/es/).

## [1.0.0] - 2026-10-04

### Añadido
- Herramienta interactiva `DockerGen.py` para generar ficheros `docker-compose.yml` de forma guiada y validada.
- Configuración de múltiples servicios: imagen o build, puertos, variables de entorno, volúmenes, redes, healthcheck y límites de CPU/memoria.
- Validación de cada dato con detección de nombres y puertos duplicados y de dependencias circulares.
- Vista previa del YAML con resaltado de sintaxis y validación con `docker compose config`.
- Comprobación e instalación automática de dependencias (`rich`, `PyYAML`), con soporte de entorno virtual (PEP 668).
- Documentación completa (`README.md`) y licencia MIT.

[1.0.0]: https://github.com/Mayky23/DockerGen/releases/tag/v1.0.0
