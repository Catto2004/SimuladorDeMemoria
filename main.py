"""Simulador interactivo de algoritmos de reemplazo de páginas."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Sequence

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Select,
    Static,
    TabbedContent,
    TabPane,
)
from rich.text import Text


DEFAULT_REFERENCES = (0, 1, 4, 5, 2, 1, 2, 0, 4, 3, 1, 5)
DEFAULT_FRAME_COUNT = 3
DEFAULT_PAGE_COUNT = 6
DEFAULT_PAGE_SIZE = 512


class Algorithm(str, Enum):
    """Algoritmos disponibles para decidir qué página reemplazar."""

    FIFO = "FIFO"
    LRU = "LRU"
    OPTIMAL = "Óptimo"


@dataclass(frozen=True)
class SimulationStep:
    """Estado de la memoria después de procesar una referencia."""

    index: int
    page: int
    frames: tuple[Optional[int], ...]
    hit: bool
    evicted: Optional[int]


@dataclass(frozen=True)
class SimulationResult:
    """Traza completa y métricas de una ejecución."""

    algorithm: Algorithm
    references: tuple[int, ...]
    frame_count: int
    steps: tuple[SimulationStep, ...]

    @property
    def hits(self) -> int:
        return sum(step.hit for step in self.steps)

    @property
    def faults(self) -> int:
        return len(self.steps) - self.hits

    @property
    def hit_rate(self) -> float:
        return self.hits * 100 / len(self.steps) if self.steps else 0.0

    @property
    def fault_rate(self) -> float:
        return self.faults * 100 / len(self.steps) if self.steps else 0.0


def parse_references(value: str) -> tuple[int, ...]:
    """Parsea una cadena de páginas separadas por espacios y/o comas."""
    value = value.strip()
    if not value:
        raise ValueError("Ingresa al menos una referencia de página.")
    if not re.fullmatch(r"\d+(?:[\s,]+\d+)*", value):
        raise ValueError("Las referencias deben ser enteros no negativos separados por espacios o comas.")
    return tuple(int(item) for item in re.findall(r"\d+", value))


def simulate(
    references: Sequence[int], frame_count: int, algorithm: Algorithm | str
) -> SimulationResult:
    """Ejecuta FIFO, LRU u Óptimo y conserva el estado de cada acceso."""
    if not isinstance(frame_count, int) or isinstance(frame_count, bool) or frame_count < 1:
        raise ValueError("El número de marcos debe ser un entero mayor que cero.")
    if any(not isinstance(page, int) or isinstance(page, bool) or page < 0 for page in references):
        raise ValueError("Las páginas deben ser enteros no negativos.")
    try:
        selected_algorithm = algorithm if isinstance(algorithm, Algorithm) else Algorithm(algorithm)
    except ValueError as error:
        raise ValueError(f"Algoritmo no reconocido: {algorithm}") from error

    pages = tuple(references)
    frames: list[Optional[int]] = [None] * frame_count
    steps: list[SimulationStep] = []
    fifo_next = 0
    lru_order: list[int] = []

    for index, page in enumerate(pages):
        evicted: Optional[int] = None
        hit = page in frames

        if not hit:
            empty_slot = next((slot for slot, value in enumerate(frames) if value is None), None)
            if empty_slot is not None:
                slot = empty_slot
            elif selected_algorithm is Algorithm.FIFO:
                slot = fifo_next
                fifo_next = (fifo_next + 1) % frame_count
            elif selected_algorithm is Algorithm.LRU:
                slot = frames.index(lru_order[0])
            else:
                next_use: list[float] = []
                for resident in frames:
                    if resident is None:
                        next_use.append(float("inf"))
                        continue
                    try:
                        next_use.append(pages.index(resident, index + 1))
                    except ValueError:
                        next_use.append(float("inf"))
                slot = next_use.index(max(next_use))

            evicted = frames[slot]
            frames[slot] = page

        if selected_algorithm is Algorithm.LRU:
            if evicted is not None:
                lru_order.remove(evicted)
            if page in lru_order:
                lru_order.remove(page)
            lru_order.append(page)

        steps.append(
            SimulationStep(
                index=index,
                page=page,
                frames=tuple(frames),
                hit=hit,
                evicted=evicted,
            )
        )

    return SimulationResult(
        algorithm=selected_algorithm,
        references=pages,
        frame_count=frame_count,
        steps=tuple(steps),
    )


class MemorySimulatorApp(App[None]):
    """Interfaz Textual para ejecutar y comparar trazas de reemplazo."""

    TITLE = "Simulador de Reemplazo de Páginas — SO1"
    CSS = """
    Screen {
        background: $surface;
    }
    #workspace {
        layout: horizontal;
        height: 1fr;
        padding: 0 1;
    }
    #workspace.narrow {
        layout: vertical;
    }
    #controls {
        width: 36%;
        min-width: 34;
        height: 1fr;
        border: round $primary;
        padding: 1 2;
        margin-right: 1;
    }
    #control-form {
        height: 1fr;
    }
    #controls-title {
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }
    .field-label {
        color: $text-muted;
        margin-top: 1;
    }
    #control-buttons {
        height: auto;
        margin-top: 1;
    }
    #control-buttons Button {
        width: 1fr;
        min-width: 10;
        margin-right: 1;
    }
    #views {
        width: 1fr;
        height: 1fr;
    }
    #step-summary, #comparison-summary {
        height: auto;
        padding: 1 1 0 1;
    }
    DataTable {
        height: 1fr;
        margin: 0 1 1 1;
    }
    #step-controls {
        height: auto;
        padding: 0 1 1 1;
    }
    #step-controls Button {
        width: 12;
        margin-right: 1;
    }
    #algorithm-select {
        width: 24;
    }
    #progress-label {
        width: 1fr;
        padding: 1 2;
    }
    #status {
        height: auto;
        padding: 0 2;
        color: $warning;
    }
    #workspace.narrow #controls {
        width: 1fr;
        min-width: 0;
        height: auto;
        max-height: 16;
        margin-right: 0;
        margin-bottom: 1;
    }
    #workspace.narrow #views {
        height: 1fr;
    }
    """
    BINDINGS = [
        ("q", "quit", "Salir"),
        ("r", "restart_simulation", "Reiniciar"),
        ("space", "next_step", "Paso siguiente"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.references = DEFAULT_REFERENCES
        self.frame_count = DEFAULT_FRAME_COUNT
        self.results: dict[Algorithm, SimulationResult] = {}
        self.current_index = 0

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="workspace"):
            with Vertical(id="controls"):
                with VerticalScroll(id="control-form"):
                    yield Static("Configuración", id="controls-title")
                    yield Static("Cadena de referencias", classes="field-label")
                    yield Input(
                        value=", ".join(map(str, DEFAULT_REFERENCES)),
                        placeholder="Ej.: 0, 1, 4, 5, 2",
                        id="references-input",
                    )
                    yield Static("Marcos de memoria", classes="field-label")
                    yield Input(value=str(DEFAULT_FRAME_COUNT), id="frames-input")
                    yield Static("Páginas del proceso (0 a N−1)", classes="field-label")
                    yield Input(value=str(DEFAULT_PAGE_COUNT), id="pages-input")
                    yield Static("Tamaño de página (bytes)", classes="field-label")
                    yield Input(value=str(DEFAULT_PAGE_SIZE), id="page-size-input")
                    yield Static(
                        "Valores iniciales: 3 marcos · 6 páginas · 512 bytes/página",
                        classes="field-label",
                    )
                with Horizontal(id="control-buttons"):
                    yield Button("Iniciar", variant="primary", id="start-button")
                    yield Button("Todo", variant="success", id="run-button")
            with TabbedContent(id="views"):
                with TabPane("Simulación Paso a Paso", id="step-tab"):
                    yield Static("Configura la ejecución y pulsa Iniciar.", id="step-summary")
                    with Vertical(id="step-controls"):
                        with Horizontal():
                            yield Select(
                                [(algorithm.value, algorithm.value) for algorithm in Algorithm],
                                value=Algorithm.FIFO.value,
                                allow_blank=False,
                                id="algorithm-select",
                            )
                            yield Static("Paso 0 de 0", id="progress-label")
                        with Horizontal():
                            yield Button("Anterior", id="previous-button")
                            yield Button("Siguiente", id="next-button")
                    yield DataTable(id="step-table")
                with TabPane("Matriz General de Memoria", id="matrix-tab"):
                    yield Static("Cada columna representa una referencia.", classes="field-label")
                    yield Static("", id="matrix-summary")
                    yield DataTable(id="matrix-table")
                with TabPane("Comparativa de Algoritmos", id="comparison-tab"):
                    yield Static("Eficiencia = porcentaje de aciertos.", id="comparison-summary")
                    yield DataTable(id="comparison-table")
        yield Static("", id="status")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#step-table", DataTable).add_columns(
            "Paso", "Página", "Resultado", "Estado de los marcos", "Expulsada"
        )
        self.query_one("#comparison-table", DataTable).add_columns(
            "Algoritmo", "Fallos", "Aciertos", "% Fallos", "% Aciertos"
        )
        self._apply_responsive_layout(self.size.width)
        self._load_simulation()

    def on_resize(self, event: Resize) -> None:
        self._apply_responsive_layout(event.size.width)

    def _apply_responsive_layout(self, width: int) -> None:
        workspace = self.query_one("#workspace", Horizontal)
        if width <= 65:
            workspace.add_class("narrow")
        else:
            workspace.remove_class("narrow")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        actions = {
            "start-button": self._start_simulation,
            "run-button": self._run_all,
            "next-button": self._next_step,
            "previous-button": self._previous_step,
        }
        action = actions.get(event.button.id or "")
        if action is not None:
            action()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "algorithm-select" and event.value is not Select.BLANK:
            self.current_index = 0
            self._render_matrix()
            self._render_step()

    def action_next_step(self) -> None:
        self._next_step()

    def action_restart_simulation(self) -> None:
        self.current_index = 0
        self._render_step()
        self._set_status("Simulación reiniciada.")

    def _start_simulation(self) -> None:
        try:
            references = parse_references(self.query_one("#references-input", Input).value)
            frame_count = self._positive_integer("#frames-input", "marcos")
            page_count = self._positive_integer("#pages-input", "páginas")
            self._positive_integer("#page-size-input", "tamaño de página")
            invalid_pages = [page for page in references if page >= page_count]
            if invalid_pages:
                raise ValueError(
                    f"Las páginas deben estar entre 0 y {page_count - 1}; "
                    f"fuera de rango: {', '.join(map(str, sorted(set(invalid_pages))))}."
                )
        except ValueError as error:
            self._set_status(str(error))
            return

        self.references = references
        self.frame_count = frame_count
        self._load_simulation()
        self._set_status("Simulación iniciada correctamente.")

    def _positive_integer(self, selector: str, label: str) -> int:
        value = self.query_one(selector, Input).value.strip()
        try:
            parsed = int(value)
        except ValueError as error:
            raise ValueError(f"El número de {label} debe ser un entero.") from error
        if parsed < 1:
            raise ValueError(f"El número de {label} debe ser mayor que cero.")
        return parsed

    def _load_simulation(self) -> None:
        self.results = {
            algorithm: simulate(self.references, self.frame_count, algorithm)
            for algorithm in Algorithm
        }
        self.current_index = 0
        self._render_matrix()
        self._render_comparison()
        self._render_step()

    def _selected_result(self) -> SimulationResult:
        selected = self.query_one("#algorithm-select", Select).value
        return self.results[Algorithm(str(selected))]

    def _render_step(self) -> None:
        if not self.results:
            return
        result = self._selected_result()
        table = self.query_one("#step-table", DataTable)
        table.clear()
        for step in result.steps:
            frames = "  ·  ".join(
                f"M{slot}: {'—' if page is None else page}"
                for slot, page in enumerate(step.frames)
            )
            table.add_row(
                str(step.index + 1),
                str(step.page),
                Text("HIT", style="green") if step.hit else Text("MISS", style="red"),
                frames,
                "—" if step.evicted is None else str(step.evicted),
                key=str(step.index),
            )
        if result.steps:
            self.current_index = min(self.current_index, len(result.steps) - 1)
            table.move_cursor(row=self.current_index, column=0)
            step = result.steps[self.current_index]
            outcome = "HIT" if step.hit else "MISS / Fallo de página"
            color = "green" if step.hit else "red"
            self.query_one("#step-summary", Static).update(
                f"[{color}]{result.algorithm.value}: referencia {step.page} → {outcome}[/]"
                f" · Fallos: {result.faults} · Aciertos: {result.hits}"
            )
            self.query_one("#progress-label", Static).update(
                f"Paso {self.current_index + 1} de {len(result.steps)}"
            )
        else:
            self.query_one("#step-summary", Static).update("La cadena no contiene referencias.")
            self.query_one("#progress-label", Static).update("Paso 0 de 0")

    def _render_matrix(self) -> None:
        table = self.query_one("#matrix-table", DataTable)
        result = self._selected_result()
        self.query_one("#matrix-summary", Static).update(
            f"Matriz para {result.algorithm.value} · cada columna representa una referencia."
        )
        table.clear(columns=True)
        table.add_column("Marco", key="frame")
        for step in result.steps:
            table.add_column(f"{step.index + 1}: P{step.page}", key=f"t{step.index}")
        for frame in range(self.frame_count):
            values = [
                "—" if step.frames[frame] is None else str(step.frames[frame])
                for step in result.steps
            ]
            table.add_row(f"Marco {frame}", *values, key=f"frame{frame}")

    def _render_comparison(self) -> None:
        table = self.query_one("#comparison-table", DataTable)
        table.clear()
        best_faults = min(result.faults for result in self.results.values())
        winners = [
            result.algorithm.value
            for result in self.results.values()
            if result.faults == best_faults
        ]
        for algorithm, result in self.results.items():
            table.add_row(
                algorithm.value,
                str(result.faults),
                str(result.hits),
                f"{result.fault_rate:.1f}%",
                f"{result.hit_rate:.1f}%",
                key=algorithm.name,
            )
        winner_text = ", ".join(winners)
        self.query_one("#comparison-summary", Static).update(
            f"Más eficiente (menos fallos): {winner_text} · "
            f"{len(self.references)} accesos · {self.frame_count} marcos"
        )

    def _next_step(self) -> None:
        result = self._selected_result()
        if self.current_index < len(result.steps) - 1:
            self.current_index += 1
            self._render_step()

    def _previous_step(self) -> None:
        if self.current_index > 0:
            self.current_index -= 1
            self._render_step()

    def _run_all(self) -> None:
        result = self._selected_result()
        if result.steps:
            self.current_index = len(result.steps) - 1
            self._render_step()
            self._set_status(f"Ejecución completa: {result.algorithm.value}.")

    def _set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)


if __name__ == "__main__":
    MemorySimulatorApp().run()
