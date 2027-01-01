"""Generate the animated GAP flow shown in the READMEs (two languages, two themes).

Run from the repository root:

    python docs/assets/architecture/gap_flow.py

The steps come from src/run_platform_pipeline.py, the decision criteria from
src/publication_gate.py and the order from scripts/run_governance_pipeline.py.
The animation is illustrative. It does not show a live or recorded run.
"""

from html import escape
from pathlib import Path

WIDTH, HEIGHT = 960, 812
CARD_W, CARD_H = 168, 92
COLUMNS = [28 + index * 184 for index in range(5)]
PREPARE_Y, CHECK_Y, GATE_Y, RELEASE_Y = 50, 222, 394, 648
GATE_W, GATE_H = 712, 174
ENTRY_X = COLUMNS[0] + 16

SANS = "-apple-system,Segoe UI,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,Consolas,Menlo,monospace"

THEMES = {
    "dark": {
        "background": "#0d1626",
        "band": "#121f33",
        "card": "#1a2b45",
        "line": "#35507a",
        "text": "#f2f6fc",
        "muted": "#a9bad3",
        "flow": "#7fb2ff",
        "ok": "#4cd08d",
        "warn": "#f0bf4f",
        "bad": "#ff8a80",
    },
    "light": {
        "background": "#ffffff",
        "band": "#f3f6fb",
        "card": "#ffffff",
        "line": "#b9c8de",
        "text": "#14233a",
        "muted": "#4c5f7b",
        "flow": "#2563c9",
        "ok": "#137a47",
        "warn": "#8a5a00",
        "bad": "#b3261e",
    },
}

# Same order as evaluate_operational_publication_gate.
DECISIONS = ["BLOCKED", "BLOCKED", "BLOCKED", "APPROVED_WITH_WARNINGS", "APPROVED"]

TEXTS = {
    "pt": {
        "title": "Fluxo do GAP: da origem do dado à decisão de publicar",
        "description": (
            "Os arquivos de origem são conferidos, padronizados e reunidos na tabela "
            "analítica; linhas rejeitadas vão para a quarentena. Na mesma execução, o "
            "pipeline classifica os dados e verifica contratos, regras de negócio, "
            "qualidade e privacidade. O Publication Gate avalia cinco critérios em "
            "ordem, grava a decisão no PostgreSQL e só então libera ou encerra sem "
            "publicar."
        ),
        "bands": [
            "1  Preparar os dados",
            "2  Verificar, na mesma execução",
            "3  Decidir, nesta ordem",
            "4  Liberar ou encerrar",
        ],
        "prepare": [
            ("Bronze", "Arquivos de origem", "CSVs como recebidos"),
            ("inventory", "Conferir", "Os arquivos chegaram?"),
            ("profiling · Silver", "Padronizar", "Formato e perfil"),
            ("build · Gold", "Reunir", "fact_orders_enriched"),
            ("quarentena", "Linhas rejeitadas", "Com a regra violada"),
        ],
        "check": [
            ("classify", "Classificação", "Que dado é este?"),
            ("contracts", "Contratos", "O schema confere?"),
            ("business_rules", "Regras", "O valor faz sentido?"),
            ("quality", "Qualidade", "As checagens passam?"),
            ("privacy_preflight", "Privacidade", "Os controles passam?"),
        ],
        "criteria": [
            "Sem resultado de qualidade, ou contagem inconsistente",
            "Checagem reprovada ou falha crítica",
            "Controle de privacidade reprovado",
            "Só alertas",
            "Tudo aprovado",
        ],
        "record": [
            "A decisão é gravada",
            "antes de qualquer",
            "liberação, com as",
            "contagens que a",
            "sustentam.",
        ],
        "release": [
            ("publish", "Publicar", "Dados minimizados"),
            ("semantic", "Modelos semânticos", "Logística, seller, cohort"),
            ("monitor · lineage", "Acompanhar", "Linhagem e catálogo"),
            ("bi", "Power BI", "Exportação"),
            ("fim", "Encerrar", "Nada é publicado"),
        ],
        "approved": "aprovado",
        "blocked": "bloqueado",
        "rejected": "rejeitadas",
        "legend": ("Execução local. Os nomes técnicos são etapas e camadas do código."),
        "example_ok": (
            "Exemplo ilustrativo 1: linhas com defeito são separadas, "
            "e o restante passa em tudo."
        ),
        "example_bad": (
            "Exemplo ilustrativo 2: uma checagem de qualidade falha, "
            "e nada é publicado."
        ),
    },
    "en": {
        "title": "GAP flow: from the source data to the decision to publish",
        "description": (
            "Source files are checked, standardized and joined into the analytical "
            "table; rejected rows go to quarantine. In the same run, the pipeline "
            "classifies the data and checks contracts, business rules, quality and "
            "privacy. The Publication Gate evaluates five criteria in order, records "
            "the decision in PostgreSQL and only then releases the data or ends "
            "without publishing."
        ),
        "bands": [
            "1  Prepare the data",
            "2  Check, in the same run",
            "3  Decide, in this order",
            "4  Release or stop",
        ],
        "prepare": [
            ("Bronze", "Source files", "CSVs as received"),
            ("inventory", "Check", "Did the files arrive?"),
            ("profiling · Silver", "Standardize", "Format and profile"),
            ("build · Gold", "Join", "fact_orders_enriched"),
            ("quarantine", "Rejected rows", "With the broken rule"),
        ],
        "check": [
            ("classify", "Classification", "What data is this?"),
            ("contracts", "Contracts", "Does the schema match?"),
            ("business_rules", "Rules", "Is the value plausible?"),
            ("quality", "Quality", "Do the checks pass?"),
            ("privacy_preflight", "Privacy", "Do the controls pass?"),
        ],
        "criteria": [
            "No quality result, or inconsistent counts",
            "Failed check or critical failure",
            "Failed privacy control",
            "Warnings only",
            "Everything passed",
        ],
        "record": [
            "The decision is",
            "recorded before any",
            "release, with the",
            "counts that",
            "support it.",
        ],
        "release": [
            ("publish", "Publish", "Minimized data"),
            ("semantic", "Semantic models", "Logistics, seller, cohort"),
            ("monitor · lineage", "Follow up", "Lineage and catalog"),
            ("bi", "Power BI", "Export"),
            ("end", "Stop", "Nothing is published"),
        ],
        "approved": "approved",
        "blocked": "blocked",
        "rejected": "rejected",
        "legend": "Runs locally. The technical names are steps and layers in the code.",
        "example_ok": (
            "Illustrative example 1: defective rows are set aside, "
            "and the rest passes every check."
        ),
        "example_bad": (
            "Illustrative example 2: one quality check fails, and nothing is published."
        ),
    },
}


def edge_paths() -> dict[str, tuple[str, str]]:
    """Return every connector as {id: (path, color name)}."""
    edges: dict[str, tuple[str, str]] = {}
    rows = [
        ("prepare", PREPARE_Y, 3, "flow"),
        ("check", CHECK_Y, 4, "flow"),
        ("release", RELEASE_Y, 3, "ok"),
    ]
    for name, top, count, color in rows:
        for index in range(count):
            start, end = COLUMNS[index] + CARD_W, COLUMNS[index + 1] - 2
            edges[f"{name}-edge{index}"] = (f"M{start} {top + 46}H{end}", color)
    last = COLUMNS[4]
    edges["to-quarantine"] = (
        f"M{COLUMNS[3] + CARD_W} {PREPARE_Y + 46}H{last - 2}",
        "bad",
    )
    edges["to-check"] = (
        f"M{COLUMNS[3] + 84} {PREPARE_Y + CARD_H}V170H{ENTRY_X}V{CHECK_Y - 2}",
        "flow",
    )
    edges["to-gate"] = (
        f"M{last + 84} {CHECK_Y + CARD_H}V342H{ENTRY_X}V{GATE_Y - 2}",
        "flow",
    )
    edges["to-record"] = (f"M{28 + GATE_W} {GATE_Y + 87}H{last - 2}", "flow")
    edges["to-release"] = (
        f"M{last + 50} {GATE_Y + GATE_H}V596H{ENTRY_X}V{RELEASE_Y - 2}",
        "ok",
    )
    edges["to-end"] = (f"M{last + 118} {GATE_Y + GATE_H}V{RELEASE_Y - 2}", "bad")
    return edges


EDGES = edge_paths()


class Canvas:
    """Collect SVG elements for one theme."""

    def __init__(self, colors: dict[str, str]) -> None:
        self.colors = colors
        self.parts: list[str] = []

    def add(self, markup: str) -> None:
        self.parts.append(markup)

    def text(
        self,
        x: float,
        y: float,
        value: str,
        size: float,
        color: str = "text",
        weight: int = 400,
        font: str = SANS,
        anchor: str = "start",
    ) -> None:
        self.add(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{self.colors[color]}" text-anchor="{anchor}" '
            f'font-family="{font}">{escape(value)}</text>'
        )

    def box(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        fill: str = "card",
        stroke: str | None = None,
        stroke_width: float = 1.2,
        radius: float = 10,
        extra: str = "",
    ) -> None:
        paint = "none" if fill == "none" else self.colors[fill]
        border = (
            f' stroke="{self.colors[stroke]}" stroke-width="{stroke_width}"'
            if stroke
            else ""
        )
        self.add(
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
            f'rx="{radius}" fill="{paint}"{border}{extra}/>'
        )

    def card(
        self, x: int, y: int, content: tuple[str, str, str], accent: str | None = None
    ) -> None:
        name, heading, detail = content
        dashed = ' stroke-dasharray="6 4"' if accent == "bad" and y == PREPARE_Y else ""
        self.box(
            x,
            y,
            CARD_W,
            CARD_H,
            stroke=accent or "line",
            stroke_width=1.8 if accent else 1.2,
            extra=dashed,
        )
        self.text(x + 13, y + 24, name, 12, accent or "flow", 600, MONO)
        self.text(x + 13, y + 49, heading, 15.5, weight=700)
        font = MONO if detail == "fact_orders_enriched" else SANS
        self.text(x + 13, y + 72, detail, 12.5, "muted", font=font)


def draw_gate(canvas: Canvas, criteria: list[str]) -> None:
    canvas.box(28, GATE_Y, GATE_W, GATE_H, stroke="flow", stroke_width=1.8)
    right = 28 + GATE_W - 14
    for index, (question, decision) in enumerate(zip(criteria, DECISIONS, strict=True)):
        y = GATE_Y + 27 + index * 32
        if index:
            canvas.add(
                f'<path d="M40 {y - 21}H{right + 2}" '
                f'stroke="{canvas.colors["line"]}" stroke-width=".8"/>'
            )
        color = {"BLOCKED": "bad", "APPROVED": "ok"}.get(decision, "warn")
        width = 196 if color == "warn" else 92
        canvas.text(44, y, str(index + 1), 14, "flow", 700)
        canvas.text(68, y, question, 14.5)
        canvas.box(right - width, y - 16, width, 23, "none", color, 1.4, 11.5)
        canvas.text(right - width / 2, y, decision, 12, color, 700, MONO, "middle")


def draw_static(canvas: Canvas, text: dict) -> None:
    for name in ("flow", "ok", "bad"):
        canvas.add(
            f'<defs><marker id="arrow-{name}" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto">'
            f'<path d="M0 0L10 5L0 10z" fill="{canvas.colors[name]}"/></marker></defs>'
        )
    canvas.box(0, 0, WIDTH, HEIGHT, "background", radius=16)
    bands = [(12, 144), (184, 144), (356, 226), (610, 144)]
    for (top, height), heading in zip(bands, text["bands"], strict=True):
        canvas.box(12, top, 936, height, "band", radius=14)
        canvas.text(62, top + 25, heading, 15, weight=700)

    for index, x in enumerate(COLUMNS):
        is_last = index == 4
        canvas.card(x, PREPARE_Y, text["prepare"][index], "bad" if is_last else None)
        canvas.card(x, CHECK_Y, text["check"][index])
        canvas.card(x, RELEASE_Y, text["release"][index], "bad" if is_last else "ok")

    draw_gate(canvas, text["criteria"])
    last = COLUMNS[4]
    canvas.box(last, GATE_Y, CARD_W, GATE_H, stroke="line")
    canvas.text(last + 13, GATE_Y + 28, "PostgreSQL", 15.5, weight=700)
    for index, line in enumerate(text["record"]):
        canvas.text(last + 13, GATE_Y + 56 + index * 21, line, 13, "muted")

    for name, (path, color) in EDGES.items():
        dashed = ' stroke-dasharray="6 4"' if name == "to-quarantine" else ""
        canvas.add(
            f'<path d="{path}" fill="none" stroke="{canvas.colors[color]}" '
            f'stroke-width="2.2" stroke-linejoin="round" '
            f'marker-end="url(#arrow-{color})"{dashed}/>'
        )
    canvas.text(last + CARD_W, 37, text["rejected"], 12.5, "bad", 600, anchor="end")
    canvas.box(434, 586, 92, 20, "background")
    canvas.text(480, 601, text["approved"], 13, "ok", 700, anchor="middle")
    canvas.text(last + 108, 635, text["blocked"], 13, "bad", 700, anchor="end")


def draw_highlights(canvas: Canvas, text: dict) -> None:
    """Add the layer that only becomes visible during the animation."""
    canvas.add('<g class="legend">')
    canvas.text(28, 786, text["legend"], 13.5, "muted")
    canvas.add("</g>")
    for name in ("example_ok", "example_bad"):
        canvas.add(f'<g class="hidden" id="{name}">')
        canvas.text(28, 786, text[name], 14, weight=600)
        canvas.add("</g>")

    def outline(name: str, x: int, y: int, width: int, height: int) -> None:
        extra = f' class="hidden" id="{name}"'
        canvas.box(x, y, width, height, "none", "flow", 3.4, extra=extra)

    rows = {"prepare": PREPARE_Y, "check": CHECK_Y, "release": RELEASE_Y}
    for name, top in rows.items():
        for index, x in enumerate(COLUMNS):
            outline(f"{name}{index}", x, top, CARD_W, CARD_H)
    for index in range(5):
        outline(f"criterion{index}", 36, GATE_Y + 6 + index * 32, GATE_W - 16, 31)
    outline("record", COLUMNS[4], GATE_Y, CARD_W, GATE_H)
    for name, (path, _color) in EDGES.items():
        canvas.add(
            f'<path class="hidden" id="{name}" d="{path}" pathLength="100" '
            f'fill="none" stroke="{canvas.colors["text"]}" stroke-width="5" '
            f'stroke-linecap="round" stroke-dasharray="12 200"/>'
        )


Step = tuple[str, float, str]


def row_steps(name: str, count: int, color: str, failed: int = -1) -> list[Step]:
    steps: list[Step] = []
    for index in range(count):
        steps.append((f"{name}{index}", 0.45, "bad" if index == failed else color))
        if index < count - 1:
            steps.append((f"{name}-edge{index}", 0.35, color))
    return steps


def approved_example() -> list[Step]:
    return [
        *row_steps("prepare", 4, "flow"),
        ("to-quarantine", 0.4, "bad"),
        ("prepare4", 0.5, "bad"),
        ("to-check", 0.7, "flow"),
        *row_steps("check", 5, "flow"),
        ("to-gate", 0.7, "flow"),
        *[(f"criterion{index}", 0.45, "line") for index in range(4)],
        ("criterion4", 0.45, "ok"),
        ("to-record", 0.35, "flow"),
        ("record", 0.8, "flow"),
        ("to-release", 0.9, "ok"),
        *row_steps("release", 4, "ok"),
    ]


def blocked_example() -> list[Step]:
    # The privacy preflight still runs after a failed quality check.
    return [
        *row_steps("prepare", 4, "flow"),
        ("to-check", 0.7, "flow"),
        *row_steps("check", 5, "flow", failed=3),
        ("to-gate", 0.7, "flow"),
        ("criterion0", 0.45, "line"),
        ("criterion1", 0.8, "bad"),
        ("to-record", 0.35, "flow"),
        ("record", 0.8, "flow"),
        ("to-end", 0.5, "bad"),
        ("release4", 0.6, "bad"),
    ]


def animation_css(colors: dict[str, str]) -> str:
    """Turn both examples into CSS. Cards stay lit until their example ends."""
    frames: dict[str, list[tuple[float, float, str]]] = {}
    clock = 0.0
    examples = [
        ("example_ok", approved_example(), 2.6),
        ("example_bad", blocked_example(), 3.0),
    ]
    for caption, steps, pause in examples:
        began = clock
        end = began + sum(duration for _name, duration, _color in steps) + pause
        for name, duration, color in steps:
            until = clock + duration if name in EDGES else end
            frames.setdefault(name, []).append((clock, until, color))
            clock += duration
        frames[caption] = [(began, end, "text")]
        clock = end + 0.9
    total = clock

    def at(moment: float) -> str:
        return f"{min(100.0, moment / total * 100):.2f}%"

    rules = [".legend{opacity:0}"]
    for name, windows in frames.items():
        is_edge = name in EDGES
        keys = ["0%{opacity:0}"]
        for start, end, color in windows:
            if is_edge:
                keys += [
                    f"{at(start)}{{opacity:0;stroke-dashoffset:14}}",
                    f"{at(start + 0.04)}{{opacity:1;stroke-dashoffset:12}}",
                    f"{at(end - 0.04)}{{opacity:1;stroke-dashoffset:-92}}",
                    f"{at(end)}{{opacity:0;stroke-dashoffset:-100}}",
                ]
            else:
                paint = f"stroke:{colors[color]}" if color != "text" else ""
                keys += [
                    f"{at(start)}{{opacity:0;{paint}}}",
                    f"{at(start + 0.25)}{{opacity:1;{paint}}}",
                    f"{at(end)}{{opacity:1;{paint}}}",
                    f"{at(end + 0.6)}{{opacity:0;{paint}}}",
                ]
        keys.append("100%{opacity:0}")
        rules.append(
            f"@keyframes k-{name}{{{''.join(keys)}}}"
            f"#{name}{{animation:k-{name} {total:.2f}s linear infinite}}"
        )
    motion = "".join(rules)
    return (
        f".hidden{{opacity:0}}@media (prefers-reduced-motion:no-preference){{{motion}}}"
    )


def render(text: dict, colors: dict[str, str]) -> str:
    canvas = Canvas(colors)
    canvas.add(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" aria-labelledby="t d">'
        f'<title id="t">{escape(text["title"])}</title>'
        f'<desc id="d">{escape(text["description"])}</desc>'
    )
    draw_static(canvas, text)
    draw_highlights(canvas, text)
    canvas.add(f"<style>{animation_css(colors)}</style></svg>")
    return "\n".join(canvas.parts) + "\n"


def main() -> None:
    folder = Path(__file__).resolve().parent
    for language, text in TEXTS.items():
        for theme, colors in THEMES.items():
            target = folder / f"gap-flow-{language}-{theme}.svg"
            target.write_text(render(text, colors), encoding="utf-8", newline="\n")
            print(target.name)


if __name__ == "__main__":
    main()
