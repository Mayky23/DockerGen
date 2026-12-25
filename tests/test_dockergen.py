"""
Pruebas de DockerGen.

    python3 -m unittest discover -s tests

Las que necesitan 'docker compose' se omiten si no está instalado. No arrancan
ningún contenedor: solo usan 'docker compose config'.
"""
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import DockerGen as dg  # noqa: E402


def has_compose() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "compose", "version"], capture_output=True).returncode == 0


class Validaciones(unittest.TestCase):
    def comprobar(self, funcion, validos, invalidos):
        for valor in validos:
            with self.subTest(valido=valor):
                self.assertEqual(funcion(valor), valor)
        for valor in invalidos:
            with self.subTest(invalido=valor), self.assertRaises(ValueError):
                funcion(valor)

    def test_nombres(self):
        self.comprobar(dg.validate_service_name, ["web", "web_1", "Api.v2"], ["", "mi web", "-web", "ñu"])
        self.comprobar(dg.validate_project_name, ["mi-proyecto"], ["MiProyecto", "a.b", "_a"])
        self.comprobar(dg.validate_container_name, ["db1"], ["d", "mi db"])
        with self.assertRaises(ValueError):
            dg.validate_service_name("web", {"web": {}})

    def test_imagenes(self):
        self.comprobar(
            dg.validate_image,
            [
                "nginx", "nginx:1.27", "bitnami/redis:7.2", "ghcr.io/org/app:v1", "localhost:5000/app",
                "nginx@sha256:" + "a" * 64, "miapp:${TAG}",
            ],
            ["Nginx", "nginx:", "nginx@", "nginx@sha256:abc", "mi imagen", "a//b"],
        )

    def test_recursos_y_tiempos(self):
        self.comprobar(dg.validate_memory, ["512M", "1.5g", "256MB", "6m"], ["5M", "1Gi", "mucho", "0"])
        self.comprobar(dg.validate_cpus, ["0.5", "2"], ["0", "-1", "0,5"])
        self.comprobar(dg.validate_duration, ["30s", "1m30s", "500ms"], ["30", "30 s", "1d"])
        self.comprobar(dg.validate_positive_int, ["3"], ["0", "-3", "1.5"])

    def test_variables(self):
        self.assertEqual(dg.parse_env_pair("CLAVE=a=b"), ("CLAVE", "a=b"))
        self.assertEqual(dg.parse_env_pair("VACIA="), ("VACIA", ""))
        for texto in ("CLAVE", "=valor", "MI CLAVE=1"):
            with self.subTest(texto), self.assertRaises(ValueError):
                dg.parse_env_pair(texto)

    def test_dolares(self):
        for texto in ("$VAR", "${VAR}", "${VAR:-x}", "$$literal"):
            self.assertIsNone(dg.dollar_issue(texto), texto)
        for texto in ("pa$", "a$1b", "${}"):
            self.assertIsNotNone(dg.dollar_issue(texto), texto)


class PuertosYVolumenes(unittest.TestCase):
    def test_puertos(self):
        self.assertEqual(dg.parse_port("8080:80"), (None, (8080, 8080), (80, 80), "tcp"))
        self.assertIsNone(dg.parse_port("80").host)
        self.assertEqual(dg.parse_port("53:53/udp").proto, "udp")
        for texto in ("0:80", "70000:80", "80:", "8000-8010:80-81", "300.0.0.1:80:80", "9-8:9-8"):
            with self.subTest(texto), self.assertRaises(ValueError):
                dg.parse_port(texto)

    def test_conflictos(self):
        def chocan(a, b):
            return dg.ports_conflict(dg.parse_port(a), dg.parse_port(b))

        self.assertTrue(chocan("8080:80", "8080:81"))
        self.assertTrue(chocan("8000-8010:8000-8010", "8005:80"))
        self.assertTrue(chocan("0.0.0.0:80:80", "127.0.0.1:80:80"))
        self.assertFalse(chocan("127.0.0.1:80:80", "127.0.0.2:80:80"))
        self.assertFalse(chocan("53:53/udp", "53:53/tcp"))
        self.assertFalse(chocan("80", "80"))

    def test_volumenes(self):
        self.assertEqual(dg.parse_volume("datos:/data"), ("datos", "/data", None, True))
        self.assertEqual(dg.parse_volume("./src:/app:ro"), ("./src", "/app", "ro", False))
        self.assertEqual(dg.parse_volume(r"C:\datos:/data").source, r"C:\datos")
        self.assertIsNone(dg.parse_volume("/cache").source)
        for texto in ("datos:data", ":/data", "a:/b:rx", "a:/b:ro,rw", "a:/b:ro:z", "mi dato:/x"):
            with self.subTest(texto), self.assertRaises(ValueError):
                dg.parse_volume(texto)


class Dependencias(unittest.TestCase):
    def test_ciclos(self):
        servicios = {"a": {"depends_on": ["b"]}, "b": {"depends_on": {"c": {"condition": "service_started"}}}}
        self.assertTrue(dg.creates_cycle(servicios, "c", "a"))
        self.assertFalse(dg.creates_cycle(servicios, "a", "c"))

    def test_dependencias_que_faltan(self):
        servicios = {"a": {"depends_on": ["b", "c"]}, "b": {}}
        self.assertEqual(dg.missing_dependencies(servicios), {"c": ["a"]})
        dg.remove_dependency(servicios["a"], "c")
        dg.remove_dependency(servicios["a"], "b")
        self.assertNotIn("depends_on", servicios["a"])

    def test_espera_a_un_servicio_que_perdio_el_healthcheck(self):
        servicios = {
            "web": {"depends_on": {"db": {"condition": "service_healthy"}, "cache": {"condition": "service_healthy"}}},
            "db": {"image": "postgres:16"},
            "cache": {"image": "redis:7", "healthcheck": {"test": ["CMD", "true"]}},
        }
        self.assertEqual(dg.drop_stale_health_conditions(servicios), [("web", "db")])
        self.assertEqual(servicios["web"]["depends_on"]["db"]["condition"], "service_started")
        self.assertEqual(servicios["web"]["depends_on"]["cache"]["condition"], "service_healthy")


def responder(*respuestas):
    """ Simula lo que escribe el usuario y silencia la salida. """
    cola = iter(respuestas)
    return (
        mock.patch.object(dg, "_prompt", lambda *_: next(cola)),
        mock.patch.object(dg, "console", Console(file=io.StringIO())),
    )


class Generacion(unittest.TestCase):
    def compose(self):
        entrada, salida = responder("PASS=1e10", "MODO=0o17", "SI=yes", 'JSON={"a": "b"}', "RUTA=C:\\x", "")
        with entrada, salida:
            entorno = dg.input_env_vars()
        return dg.build_compose("demo", {
            "web": {
                "image": "nginx:1.27",
                "ports": [dg.QuotedStr("22:22")],
                "environment": entorno,
                "volumes": ["datos:/data", "./src:/app:ro"],
                "networks": ["interna"],
            }
        })

    def test_yaml_conserva_los_valores(self):
        texto = dg.to_yaml(self.compose())
        datos = yaml.safe_load(texto)
        self.assertIn('"22:22"', texto)
        self.assertIn('PASS: "1e10"', texto)
        self.assertEqual(datos["services"]["web"]["environment"]["JSON"], '{"a": "b"}')
        self.assertEqual(datos["volumes"], {"datos": {}})
        self.assertEqual(datos["networks"], {"interna": {}})

    @unittest.skipUnless(has_compose(), "necesita 'docker compose'")
    def test_docker_compose_lee_lo_mismo(self):
        compose = self.compose()
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "docker-compose.yml"
            ruta.write_text(dg.to_yaml(compose), encoding="utf-8")
            resultado = subprocess.run(
                ["docker", "compose", "-f", str(ruta), "config", "--format", "json"],
                capture_output=True, encoding="utf-8",
            )
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        web = json.loads(resultado.stdout)["services"]["web"]
        self.assertEqual(web["environment"], dict(compose["services"]["web"]["environment"]))

    def test_recorrido_completo(self):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta) / "compose.yml"
            entrada, salida = responder(
                "demo",                               # proyecto
                "web", "1", "nginx:1.27", "", "", "",  # servicio, imagen, contenedor, comando, reinicio
                "s", "8080:80", "",                   # puertos
                "n", "n", "", "", "n", "n",           # entorno, volúmenes, dependencias, redes, salud, límites
                "4", "s", str(destino),               # guardar
            )
            with entrada, salida, mock.patch.object(dg, "validate_with_docker"):
                self.assertEqual(dg.main(), 0)
            datos = yaml.safe_load(destino.read_text(encoding="utf-8"))
        self.assertEqual(datos, {
            "name": "demo", "services": {"web": {"image": "nginx:1.27", "ports": ["8080:80"]}}
        })


if __name__ == "__main__":
    unittest.main()
