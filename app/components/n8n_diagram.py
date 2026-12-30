"""Animated diagram of the local n8n workflow, drawn from recorded steps.

The model below produces the SVGs shown on the page (wide and narrow, light and
dark) and the editable Draw.io file. Run ``python -m app.components.n8n_diagram``
to regenerate the Draw.io file.
"""

from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.i18n import LOCALE_EN_US, LOCALE_PT_BR, Locale

DRAWIO_PATH = Path("docs/assets/architecture/n8n-local-workflow.drawio")
_STEP_SECONDS, _MOVE_SECONDS, _HOLD_SECONDS = 1.1, 0.5, 2.0


@dataclass(frozen=True)
class StepRun:
    step: str
    duration_ms: int
    succeeded: bool = True


@dataclass(frozen=True)
class _Step:
    label_pt: str
    label_en: str
    # Line icon on a 24 x 24 grid.
    icon: str
    # Column and lane in the wide drawing.
    column: int
    lane: int
    # The same step in plain language, for the legend.
    plain_pt: str
    plain_en: str

    def label(self, locale: Locale) -> str:
        return self.label_en if locale == LOCALE_EN_US else self.label_pt


@dataclass(frozen=True)
class _Box:
    x: int
    y: int
    width: int
    height: int

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.width // 2, self.y + self.height // 2


@dataclass(frozen=True)
class _State:
    fill: str
    stroke: str
    ink: str


@dataclass(frozen=True)
class _Palette:
    canvas: str
    border: str
    lane: str
    muted: str
    on_badge: str
    done: _State
    held: _State
    failed: _State
    idle: _State


ERROR_LOG = "Register Error Log"
STOP = "Stop on Quality Failure"
_GATE = "Quality Approved?"
_BUILD = "Build Analytical Table"
# Part of the build step, not an n8n node: the build sets the invalid rows aside.
QUARANTINE = "Quarantine"
STEPS: Mapping[str, _Step] = {
    "Schedule Trigger": _Step(
        "Schedule Trigger", "Schedule Trigger", "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 7v5l3 2", 0, 1,
        "Inicia o fluxo no horário marcado.",
        "Starts the workflow on schedule.",
    ),
    "Check Input Files": _Step(
        "Validar landing", "Validate landing", "M3 6h6l2 2h10v11H3zM9 13.5l2 2l4-4", 1, 1,
        "Confere se todos os arquivos de origem chegaram.",
        "Checks that every source file has arrived.",
    ),
    "Build Analytical Table": _Step(
        "Build da fato", "Build fact table", "M3 5h18v14H3zM3 10h18M9 10v9M15 10v9", 2, 1,
        "Junta pedidos, itens, clientes e vendedores em uma tabela.",
        "Joins orders, items, customers and sellers into one table.",
    ),
    "Run Data Quality Checks": _Step(
        "Data Quality", "Data Quality",
        "M4 6l1.5 1.5L8 5M11 6.5h9M4 12l1.5 1.5L8 11M11 12.5h9M4 18l1.5 1.5L8 17M11 18.5h9",
        3, 1,
        "Aplica 25 checagens à tabela pronta.",
        "Runs 25 checks on the finished table.",
    ),
    _GATE: _Step(
        "Quality gate", "Quality gate", "M12 3l9 9l-9 9l-9-9zM12 8.5v4M12 15.4v.2", 4, 1,
        "Decide se o fluxo segue ou para.",
        "Decides whether the workflow goes on or stops.",
    ),
    "Run LGPD Classification": _Step(
        "Classificação LGPD", "LGPD classifier",
        "M12 3l8 3v6c0 5-3.5 7.8-8 9c-4.5-1.2-8-4-8-9V6zM9 12l2 2l4-4", 4, 2,
        "Identifica colunas com dados pessoais.",
        "Finds the columns with personal data.",
    ),
    "Run Privacy Risk Scoring": _Step(
        "Privacy Risk Score", "Privacy Risk Score", "M4 18a9 9 0 1 1 16 0M12 15l4-5M12 15v.1", 3, 2,
        "Dá uma nota ao risco de identificar alguém.",
        "Scores the risk of identifying someone.",
    ),
    "Generate Governance Docs": _Step(
        "Docs de governança", "Governance docs", "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6", 2, 2,
        "Escreve os documentos sobre a tabela.",
        "Writes the documents about the table.",
    ),
    "Register Execution Log": _Step(
        "Execution log", "Execution log", "M4 4h16v16H4zM8 12l3 3l5-6", 1, 2,
        "Anota que a execução terminou bem.",
        "Records that the execution finished well.",
    ),
    ERROR_LOG: _Step(
        "Error handler", "Error handler", "M4 4h16v16H4zM8 9h8M8 13h8M8 17h4", 1, 0,
        "Anota a falha em um fluxo separado.",
        "Records the failure in a separate workflow.",
    ),
    STOP: _Step(
        "Stop and Error", "Stop and Error", "M8 3h8l5 5v8l-5 5H8l-5-5V8zM9 9l6 6M15 9l-6 6", 4, 0,
        "Encerra o fluxo quando a qualidade reprova.",
        "Ends the workflow when quality fails.",
    ),
    QUARANTINE: _Step(
        "Quarantine", "Quarantine", "M3 5h18v5H3zM5 10v10h14V10M10 14h4", 2, 0,
        "Separa as linhas inválidas e anota a regra que cada uma violou.",
        "Sets invalid rows aside and records the rule each one broke.",
    ),
}
_MAIN = tuple(step for step in STEPS if step not in {ERROR_LOG, STOP, QUARANTINE})
EDGES = tuple(zip(_MAIN, _MAIN[1:], strict=False)) + (
    ("Check Input Files", ERROR_LOG),
    (_GATE, STOP),
    (STOP, ERROR_LOG),
    (_BUILD, QUARANTINE),
)

_CARD_WIDTH, _CARD_HEIGHT, _CARD_GAP = 200, 96, 44
_LANE_HEIGHT, _LANE_GAP = 152, 12
_LANES = (
    ("Exceções", "Exceptions"),
    ("Preparação e qualidade", "Preparation and quality"),
    ("Governança e registro", "Governance and log"),
)
WIDE = {
    step: _Box(
        32 + item.column * (_CARD_WIDTH + _CARD_GAP),
        12 + item.lane * (_LANE_HEIGHT + _LANE_GAP) + 42,
        _CARD_WIDTH,
        _CARD_HEIGHT,
    )
    for step, item in STEPS.items()
}
WIDE_SIZE = (5 * _CARD_WIDTH + 4 * _CARD_GAP + 64, 3 * _LANE_HEIGHT + 2 * _LANE_GAP + 24)
NARROW = {step: _Box(24, 20 + row * 80, 272, 56) for row, step in enumerate(_MAIN)} | {
    ERROR_LOG: _Box(352, 100, 216, 56),
    QUARANTINE: _Box(352, 180, 216, 56),
    STOP: _Box(352, 340, 216, 56),
}
NARROW_SIZE = (608, 736)

_LIGHT = _Palette(
    canvas="#ffffff", border="#d3deea", lane="#f5f8fb", muted="#52647a", on_badge="#ffffff",
    done=_State("#e8f3fa", "#005d91", "#15293e"),
    held=_State("#fff4dc", "#8a5300", "#5c3700"),
    failed=_State("#fdecea", "#b3261e", "#7a1a14"),
    idle=_State("#ffffff", "#94a3b5", "#52647a"),
)
_DARK = _Palette(
    canvas="#111c2b", border="#2b3d53", lane="#172538", muted="#a9b8c9", on_badge="#111c2b",
    done=_State("#153a52", "#72d4f4", "#edf4ff"),
    held=_State("#3d2e12", "#f2b84b", "#ffe9bf"),
    failed=_State("#47242a", "#ff9d94", "#ffe3e0"),
    idle=_State("#172538", "#6d8299", "#a9b8c9"),
)


def _points(boxes: Mapping[str, _Box], source: str, target: str) -> list[tuple[int, int]]:
    """Return the edge corners, from border to border."""
    a, b = boxes[source], boxes[target]
    (ax, ay), (bx, by) = a.center, b.center
    if (source, target) == (STOP, ERROR_LOG):
        # Go around the quarantine card, which sits between the two.
        if ax == bx:
            side = a.x + a.width + 20
            return [(a.x + a.width, ay), (side, ay), (side, by), (b.x + b.width, by)]
        return [(ax, a.y), (ax, a.y - 22), (bx, b.y - 22), (bx, b.y)]
    if ax == bx:
        return [(ax, a.y + a.height), (bx, b.y)] if by > ay else [(ax, a.y), (bx, b.y + b.height)]
    if ay == by:
        return [(a.x + a.width, ay), (b.x, by)] if bx > ax else [(a.x, ay), (b.x + b.width, by)]
    return [(a.x + a.width, ay), (bx, ay), (bx, b.y)]


def _duration(milliseconds: int, locale: Locale) -> str:
    if milliseconds < 1_000:
        return f"{milliseconds} ms"
    seconds = f"{milliseconds / 1_000:.1f} s"
    return seconds if locale == LOCALE_EN_US else seconds.replace(".", ",")


def _animation(boxes: Mapping[str, _Box], path: Sequence[str]) -> str:
    """Move the marker along the executed path and highlight each step in turn."""
    total = (len(path) - 1) * _STEP_SECONDS + _HOLD_SECONDS
    frames: list[str] = []
    rules: list[str] = []

    def percent(seconds: float) -> str:
        return f"{100 * min(max(seconds, 0), total) / total:.2f}%"

    def stop(seconds: float, point: tuple[int, int]) -> None:
        frames.append(f"{percent(seconds)}{{transform:translate({point[0]}px,{point[1]}px)}}")

    for index, step in enumerate(path):
        start = index * _STEP_SECONDS
        stop(start, boxes[step].center)
        last = index == len(path) - 1
        leave = total if last else start + _STEP_SECONDS - _MOVE_SECONDS
        stop(leave, boxes[step].center)
        if not last:
            corners = _points(boxes, step, path[index + 1])
            lengths = [
                abs(a[0] - b[0]) + abs(a[1] - b[1])
                for a, b in zip(corners, corners[1:], strict=False)
            ]
            travelled = 0
            # The marker is hidden behind the cards, so it only shows on the edges.
            for corner, length in zip(corners, [*lengths, 0], strict=True):
                stop(leave + 0.05 + (_MOVE_SECONDS - 0.1) * travelled / sum(lengths), corner)
                travelled += length
        rules.append(
            f"@keyframes on{index}{{0%,{percent(start - 0.15)}{{opacity:{int(index == 0)}}}"
            f"{percent(start)},{percent(leave)}{{opacity:1}}"
            f"{percent(leave + 0.2)},100%{{opacity:{int(last)}}}}}"
            f".on{index}{{animation:on{index} {total:g}s linear infinite}}"
        )
    return (
        f"@keyframes move{{{''.join(frames)}}}"
        f".marker{{animation:move {total:g}s linear infinite}}"
        "@keyframes flow{to{stroke-dashoffset:-28}}"
        ".done{stroke-dasharray:9 5;animation:flow 1.4s linear infinite}"
        f"{''.join(rules)}"
        "@media(prefers-reduced-motion:reduce){.marker,.ring{display:none}"
        ".done{animation:none;stroke-dasharray:none}}"
    )


def workflow_svg(
    steps: Sequence[StepRun],
    locale: Locale,
    *,
    animated: bool,
    dark: bool = False,
    narrow: bool = False,
    quarantined: int | None = None,
) -> str:
    """Draw the workflow with the recorded result of each step.

    ``quarantined`` is the number of rows set aside, or None if the build did not run.
    """
    is_en = locale == LOCALE_EN_US
    colors = _DARK if dark else _LIGHT
    boxes, (width, height) = (NARROW, NARROW_SIZE) if narrow else (WIDE, WIDE_SIZE)
    runs = {run.step: run for run in steps}
    path = [run.step for run in steps]
    if not steps[-1].succeeded:
        path.append(ERROR_LOG)
    executed = set(zip(path, path[1:], strict=False))
    if quarantined:
        executed.add((_BUILD, QUARANTINE))
    style = ".ring{opacity:0}" + (_animation(boxes, path) if animated else "")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Roboto, Arial, sans-serif">',
        f"<style>{style}</style><defs>",
    ]
    for name, state in (
        ("idle", colors.idle), ("ok", colors.done),
        ("held", colors.held), ("error", colors.failed),
    ):
        parts.append(
            f'<marker id="{name}" markerWidth="13" markerHeight="13" refX="7" refY="4" '
            'orient="auto" markerUnits="userSpaceOnUse" viewBox="0 0 8 8">'
            f'<path d="M0 0L8 4L0 8Z" fill="{state.stroke}"/></marker>'
        )
    parts.append(
        f'</defs><rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="16" '
        f'fill="{colors.canvas}" stroke="{colors.border}"/>'
    )
    if not narrow:
        for index, names in enumerate(_LANES):
            top = 12 + index * (_LANE_HEIGHT + _LANE_GAP)
            parts.append(
                f'<rect x="12" y="{top}" width="{width - 24}" height="{_LANE_HEIGHT}" rx="12" '
                f'fill="{colors.lane}"/><text x="32" y="{top + 27}" font-size="16" '
                f'font-weight="600" fill="{colors.muted}">{names[int(is_en)]}</text>'
            )
    for edge in EDGES:
        done = edge in executed
        error = edge[1] in {ERROR_LOG, STOP}
        state, arrow = (
            (colors.idle, "idle") if not done
            else (colors.held, "held") if edge[1] == QUARANTINE
            else (colors.failed, "error") if error else (colors.done, "ok")
        )
        points = " ".join(f"{x},{y}" for x, y in _points(boxes, *edge))
        line = 'class="done"' if done else 'stroke-dasharray="2 6" stroke-linecap="round"'
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{state.stroke}" '
            f'stroke-width="{3 if done else 2}" stroke-linejoin="round" '
            f'marker-end="url(#{arrow})" {line}/>'
        )
        if edge[0] == _GATE:
            answer = ("no" if is_en else "não") if edge[1] == STOP else ("yes" if is_en else "sim")
            (x1, y1), (x2, y2) = _points(boxes, *edge)
            x, y = ((x1 + x2) // 2 - 14, y1 - 8) if y1 == y2 else (x1 + 14, (y1 + y2) // 2 + 5)
            parts.append(
                f'<text x="{x}" y="{y}" font-size="16" fill="{colors.muted}">{answer}</text>'
            )
    if animated:
        parts.append(
            '<g class="marker"><circle r="13" fill="#f59e0b" opacity=".3"/>'
            '<circle r="7" fill="#f59e0b"/></g>'
        )
    for step, box in boxes.items():
        run = runs.get(step)
        ran = step in path
        run_failed = run is not None and not run.succeeded
        state = (
            colors.idle if not ran
            else colors.failed if run_failed or step == ERROR_LOG else colors.done
        )
        held = step == QUARANTINE and bool(quarantined)
        if held:
            state = colors.held
        if step == QUARANTINE and quarantined is not None:
            noun = "row" if is_en else "linha"
            detail = f"{quarantined} {noun}{'' if quarantined == 1 else 's'}"
        elif run is not None:
            detail = _duration(run.duration_ms, locale)
        elif ran:
            detail = "executed" if is_en else "executada"
        else:
            detail = "not executed" if is_en else "não executada"
        rect = (
            f'x="{box.x}" y="{box.y}" width="{box.width}" height="{box.height}" rx="12" '
            f'stroke="{state.stroke}"'
        )
        parts.append(f'<rect {rect} fill="{state.fill}" stroke-width="1.5"/>')
        if ran:
            parts.append(
                f'<rect class="ring on{path.index(step)}" {rect} fill="none" stroke-width="4"/>'
            )
        # The badge shape and the text carry the state, so it does not depend on color.
        bx = box.x + box.width - 24
        by = box.center[1] if narrow else box.y + 26
        badge = (
            f"M{bx - 3} {by - 5}v10m6-10v10" if held
            else f"M{bx - 4} {by}h8" if not ran
            else f"M{bx - 4} {by - 4}l8 8m0-8l-8 8" if run_failed
            else f"M{bx - 5} {by}l3.5 4l6-7"
        )
        ix, iy = (box.x + 14, box.y + 15) if narrow else (box.x + 15, box.y + 13)
        tx, ty = (box.x + 52, box.y + 25) if narrow else (box.x + 16, box.y + 62)
        parts.append(
            f'<g transform="translate({ix} {iy}) scale(1.1)"><path d="{STEPS[step].icon}" '
            f'fill="none" stroke="{state.stroke}" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round"/></g>'
            f'<circle cx="{bx}" cy="{by}" r="10" fill="{state.stroke}"/>'
            f'<path d="{badge}" fill="none" stroke="{colors.on_badge}" stroke-width="2.2" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<text x="{tx}" y="{ty}" font-size="18" font-weight="600" fill="{state.ink}">'
            f"{html.escape(STEPS[step].label(locale))}</text>"
            f'<text x="{tx}" y="{ty + 21}" font-size="16" fill="{state.ink}">{detail}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _drawio_colors(step: str) -> tuple[str, str]:
    state = (
        _LIGHT.held if step == QUARANTINE
        else _LIGHT.failed if step in {ERROR_LOG, STOP} else _LIGHT.done
    )
    return state.fill, state.stroke


def legend(locale: Locale) -> list[tuple[str, list[tuple[str, str]]]]:
    """Return each lane with its steps: technical name and plain-language meaning."""
    is_en = locale == LOCALE_EN_US
    return [
        (
            _LANES[lane][int(is_en)],
            [
                (item.label(locale), item.plain_en if is_en else item.plain_pt)
                for item in STEPS.values() if item.lane == lane
            ],
        )
        for lane in (1, 2, 0)
    ]


def workflow_drawio(locale: Locale) -> str:
    """Return the same workflow as an editable Draw.io file with animated edges."""
    mx = ET.Element("mxfile", host="app.diagrams.net")
    diagram = ET.SubElement(mx, "diagram", name="n8n local workflow", id="n8n-local")
    model = ET.SubElement(
        diagram, "mxGraphModel", page="1", pageWidth=str(WIDE_SIZE[0]), pageHeight=str(WIDE_SIZE[1])
    )
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})

    def vertex(name: str, value: str, box: _Box, style: str) -> None:
        cell = ET.SubElement(
            root, "mxCell", {"parent": "1"}, id=name, value=value, vertex="1",
            style=f"rounded=1;whiteSpace=wrap;html=0;fontColor=#15293e;fontSize=16;{style}",
        )
        ET.SubElement(
            cell, "mxGeometry", {"as": "geometry"}, x=str(box.x), y=str(box.y),
            width=str(box.width), height=str(box.height),
        )

    for index, names in enumerate(_LANES):
        top = 12 + index * (_LANE_HEIGHT + _LANE_GAP)
        vertex(
            f"lane-{index}", names[int(locale == LOCALE_EN_US)],
            _Box(12, top, WIDE_SIZE[0] - 24, _LANE_HEIGHT),
            "arcSize=8;fillColor=#f5f8fb;strokeColor=none;align=left;verticalAlign=top;"
            "spacingLeft=16;spacingTop=6;fontStyle=1;",
        )
    ids = {step: f"node-{index}" for index, step in enumerate(STEPS)}
    for step, item in STEPS.items():
        fill, stroke = _drawio_colors(step)
        vertex(ids[step], item.label(locale), WIDE[step], f"fillColor={fill};strokeColor={stroke};")
    for index, (source, target) in enumerate(EDGES):
        color = _drawio_colors(target)[1]
        anchors = "exitX=0.5;exitY=0;entryX=0.5;entryY=0;" if source == STOP else ""
        cell = ET.SubElement(
            root, "mxCell", {"parent": "1"}, id=f"edge-{index}", edge="1",
            source=ids[source], target=ids[target],
            style="edgeStyle=orthogonalEdgeStyle;rounded=0;endArrow=block;strokeWidth=2;"
            f"strokeColor={color};flowAnimation=1;{anchors}",
        )
        ET.SubElement(cell, "mxGeometry", {"as": "geometry"}, relative="1")
    ET.indent(mx)
    return ET.tostring(mx, encoding="unicode") + "\n"


if __name__ == "__main__":
    DRAWIO_PATH.write_text(workflow_drawio(LOCALE_PT_BR), encoding="utf-8", newline="\n")
