# Simulador de Reemplazo de Páginas — SO1

Aplicación de terminal interactiva para explorar los algoritmos FIFO, LRU y Óptimo de reemplazo de páginas. Incluye una simulación paso a paso, la matriz histórica de los marcos y una comparativa de resultados.

## Requisitos

- Python 3.10 o posterior.
- `pip`.

## Instalación y ejecución

Desde la carpeta del proyecto:

```powershell
python -m pip install -r requirements.txt
python main.py
```

También se puede instalar Textual directamente con `python -m pip install textual`.

## Uso

Los valores iniciales son 3 marcos, 6 páginas (0–5), páginas de 512 bytes y la cadena `0, 1, 4, 5, 2, 1, 2, 0, 4, 3, 1, 5`. En la configuración se pueden editar la cadena, los marcos, la cantidad de páginas y su tamaño. La cadena acepta páginas enteras no negativas separadas por comas o espacios; las páginas deben estar dentro del rango del proceso.

- **Iniciar** valida la configuración y calcula los tres algoritmos.
- Selecciona FIFO, LRU u Óptimo en la pestaña de simulación paso a paso.
- **Anterior**, **Siguiente** y la barra espaciadora recorren el historial; **Todo** lleva al último acceso.
- La matriz muestra el contenido de cada marco tras cada referencia. La comparativa presenta fallos, aciertos y sus porcentajes; la eficiencia se expresa como porcentaje de aciertos.
- **R** reinicia el recorrido, **Q** sale.

## Pruebas

```powershell
python -m unittest discover -s tests -v
```

La lógica de simulación está implementada como funciones y modelos independientes de Textual en `main.py`, por lo que también se puede importar `simulate`, `parse_references` y `Algorithm` desde otros programas.
