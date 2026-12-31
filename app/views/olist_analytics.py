"""Public analytics pages built from the authorized Olist totals."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.components.recorded_run import format_number as _format_number
from app.i18n import LOCALE_EN_US, Locale

_BLUE, _ORANGE = "#467fb1", "#b75b16"
_REGIONS_EN = {
    "Sudeste": "Southeast",
    "Sul": "South",
    "Nordeste": "Northeast",
    "Centro-Oeste": "Central-West",
    "Norte": "North",
}
_TIERS = {
    "long_tail": ("Até 25 pedidos", "Up to 25 orders"),
    "scaled": ("26 a 100", "26 to 100"),
    "core": ("101 a 500", "101 to 500"),
    "strategic": ("Mais de 500", "Over 500"),
}

# The source has no accents. Only the largest categories are shown.
_CATEGORIES_PT = {
    "beleza_saude": "Beleza e saúde",
    "relogios_presentes": "Relógios e presentes",
    "cama_mesa_banho": "Cama, mesa e banho",
    "esporte_lazer": "Esporte e lazer",
    "informatica_acessorios": "Informática e acessórios",
    "moveis_decoracao": "Móveis e decoração",
    "utilidades_domesticas": "Utilidades domésticas",
    "ferramentas_jardim": "Ferramentas e jardim",
}


def format_number(value: float, locale: Locale, *, decimals: int = 0) -> str:
    return _format_number(value, locale == LOCALE_EN_US, decimals)


def format_brl(value: float, locale: Locale) -> str:
    return f"R$ {format_number(value, locale, decimals=2)}"


def _percent(part: float, whole: float, locale: Locale, decimals: int = 1) -> str:
    if not whole:
        return "N/D"
    return f"{format_number(100 * part / whole, locale, decimals=decimals)}%"


def _short_brl(value: float, locale: Locale) -> str:
    unit = "M" if locale == LOCALE_EN_US else " mi"
    return f"R$ {format_number(value / 1e6, locale, decimals=2)}{unit}"


def _month(value: str, locale: Locale) -> str:
    return value if locale == LOCALE_EN_US else f"{value[5:]}/{value[:4]}"


def _source(totals: dict[str, Any], locale: Locale) -> None:
    source, period = totals["source"], totals["period"]
    first, last = _month(period["first"], locale), _month(period["last"], locale)
    st.caption(
        f"Real public data from [Olist]({source['url']}), {first} to {last}, summed for this "
        f"dashboard. License [{source['license']}]({source['license_url']}). "
        f"No individual rows, and no group with fewer than {totals['min_group']}."
        if locale == LOCALE_EN_US
        else f"Dados reais e públicos do [Olist]({source['url']}), de {first} a {last}, somados "
        f"para este painel. Licença [{source['license']}]({source['license_url']}). "
        f"Sem linhas individuais e sem grupos com menos de {totals['min_group']}."
    )


def _show(figure: go.Figure, locale: Locale, *, height: int = 390) -> None:
    figure.update_layout(
        margin=dict(l=12, r=12, t=12, b=12),
        height=height,
        separators=".," if locale == LOCALE_EN_US else ",.",
        legend=dict(orientation="h", yanchor="top", y=-0.16, title=None),
    )
    figure.update_xaxes(fixedrange=True)
    figure.update_yaxes(fixedrange=True)
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})


def _bars(
    frame: pd.DataFrame,
    value: str,
    label: str,
    text: pd.Series,
    locale: Locale,
    color: str = _BLUE,
) -> None:
    figure = go.Figure(
        go.Bar(
            x=frame[value],
            y=frame[label],
            orientation="h",
            text=text,
            textposition="auto",
            marker_color=color,
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    figure.update_yaxes(autorange="reversed", automargin=True)
    figure.update_xaxes(visible=False)
    _show(figure, locale, height=60 + 30 * len(frame))


def _select_monthly(
    totals: dict[str, Any], locale: Locale
) -> tuple[pd.DataFrame, bool]:
    is_en = locale == LOCALE_EN_US
    monthly = pd.DataFrame(totals["monthly"])
    months = sorted(monthly["month"].unique())
    period, region = st.columns([3, 2])
    # The language is part of the key: otherwise the old label stays after a switch.
    first, last = period.select_slider(
        "Period" if is_en else "Período",
        months,
        value=(months[0], months[-1]),
        format_func=lambda value: _month(value, locale),
        key=f"olist_period_{locale}",
    )
    regions = region.multiselect(
        "Customer region" if is_en else "Região do cliente",
        list(_REGIONS_EN),
        format_func=lambda value: _REGIONS_EN[value] if is_en else value,
        placeholder="All" if is_en else "Todas",
        key=f"olist_regions_{locale}",
    )
    selected = monthly[monthly["month"].between(first, last)]
    if regions:
        selected = selected[selected["region"].isin(regions)]
    return selected, len(selected) < len(monthly)


def render_olist_revenue(totals: dict[str, Any], locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    st.title("Revenue and deliveries" if is_en else "Receita e entregas")
    selected, filtered = _select_monthly(totals, locale)
    measures = selected.drop(columns=["month", "region"]).sum()
    orders, gmv = int(measures["orders"]), float(measures["gmv"])
    columns = st.columns(4)
    for column, label, value in zip(
        columns,
        ("GMV", "Orders", "Average order", "Late deliveries")
        if is_en
        else ("GMV", "Pedidos", "Valor médio por pedido", "Entregas em atraso"),
        (
            _short_brl(gmv, locale),
            format_number(orders, locale),
            format_brl(gmv / orders, locale),
            _percent(measures["late"], measures["evaluable"], locale),
        ),
        strict=True,
    ):
        column.metric(label, value)
    _source(totals, locale)

    by_month = selected.groupby("month").sum(numeric_only=True)
    x = by_month.index + "-01"
    labels = [_month(value, locale) for value in by_month.index]
    st.header("Monthly GMV" if is_en else "GMV por mês")
    peak = by_month["gmv"].idxmax()
    st.write(
        f"The highest month was {_month(peak, locale)}, with "
        f"{_short_brl(by_month.loc[peak, 'gmv'], locale)}."
        if is_en
        else f"O maior mês foi {_month(peak, locale)}, com "
        f"{_short_brl(by_month.loc[peak, 'gmv'], locale)}."
    )
    figure = go.Figure(
        go.Bar(
            x=x,
            y=by_month["gmv"],
            marker_color=_BLUE,
            customdata=list(
                zip(
                    labels,
                    by_month["gmv"].map(lambda v: format_brl(v, locale)),
                    strict=True,
                )
            ),
            hovertemplate="%{customdata[0]}: %{customdata[1]}<extra></extra>",
        )
    )
    figure.update_xaxes(tickformat="%m/%Y", nticks=8)
    figure.update_yaxes(tickprefix="R$ ", nticks=5)
    _show(figure, locale)

    st.header("Late deliveries by month" if is_en else "Atraso nas entregas por mês")
    rates = by_month[by_month["evaluable"].gt(0)]
    rate = 100 * rates["late"] / rates["evaluable"]
    st.write(
        f"The worst month was {_month(rate.idxmax(), locale)}, with "
        f"{format_number(rate.max(), locale, decimals=1)}% of deliveries late."
        if is_en
        else f"O pior mês foi {_month(rate.idxmax(), locale)}, com "
        f"{format_number(rate.max(), locale, decimals=1)}% das entregas em atraso."
    )
    figure = go.Figure(
        go.Scatter(
            x=rates.index + "-01",
            y=rate,
            mode="lines+markers",
            line=dict(color=_ORANGE, width=3),
            customdata=[_month(value, locale) for value in rates.index],
            hovertemplate="%{customdata}: %{y:.1f}%<extra></extra>",
        )
    )
    figure.update_xaxes(tickformat="%m/%Y", nticks=8)
    figure.update_yaxes(ticksuffix="%", rangemode="tozero", nticks=5)
    _show(figure, locale, height=320)

    if filtered:
        st.caption(
            "The next sections cover the whole period and all regions."
            if is_en
            else "As próximas seções consideram todo o período e todas as regiões."
        )
    _render_states_and_categories(totals, locale)
    _render_ratings(totals, locale)
    st.caption(
        "GMV = item price + freight, for all order statuses. Late: delivered after the estimated "
        "date. The rate uses delivered orders with valid dates. "
        f"{format_number(totals['totals']['orders_outside_period'], locale)} orders outside the "
        "period are not included."
        if is_en
        else "GMV = preço dos itens + frete, em todos os status de pedido. Atraso: entrega depois "
        "da data estimada. A taxa usa pedidos entregues com datas válidas. "
        f"{format_number(totals['totals']['orders_outside_period'], locale)} pedidos fora do "
        "período não entram."
    )


def _render_states_and_categories(totals: dict[str, Any], locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    left, right = st.columns(2, gap="large")
    categories = pd.DataFrame(totals["categories"])
    total = categories["gmv"].sum()
    share = categories["gmv"].cumsum() / total
    needed = int((share < 0.8).sum()) + 1
    names = categories["category"] if is_en else categories["label_pt"]
    categories["label"] = names.map(
        lambda name: _CATEGORIES_PT.get(name, name.replace("_", " ").capitalize())
    )
    with left:
        st.header("Categories" if is_en else "Categorias")
        st.write(
            f"{needed} of {len(categories)} categories make up 80% of GMV."
            if is_en
            else f"{needed} das {len(categories)} categorias somam 80% do GMV."
        )
        top = categories.head(10)
        _bars(
            top, "gmv", "label", top["gmv"].map(lambda v: _short_brl(v, locale)), locale
        )
    states = pd.DataFrame(totals["customer_states"])
    states["rate"] = states["late"] / states["evaluable"]
    states = states[states["evaluable"] >= 300].sort_values("rate", ascending=False)
    with right:
        st.header("Delays by state" if is_en else "Atraso por estado")
        if states.empty:
            st.info(
                "No state has 300 deliveries."
                if is_en
                else "Nenhum estado tem 300 entregas."
            )
            return
        st.write(
            f"{states.iloc[0]['state']} has the highest rate among states with at least 300 deliveries."
            if is_en
            else f"{states.iloc[0]['state']} tem a maior taxa entre os estados com pelo menos 300 entregas."
        )
        top = states.head(10)
        _bars(
            top,
            "rate",
            "state",
            top.apply(
                lambda row: _percent(row["late"], row["evaluable"], locale), axis=1
            ),
            locale,
            _ORANGE,
        )


def _render_ratings(totals: dict[str, Any], locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    counts = [row["orders"] for row in totals["ratings"]]
    rated = sum(counts)
    st.header("Order ratings" if is_en else "Notas dos pedidos")
    st.write(
        f"{_percent(counts[4], rated, locale)} of the {format_number(rated, locale)} rated orders "
        f"received 5, and {_percent(counts[0], rated, locale)} received 1."
        if is_en
        else f"{_percent(counts[4], rated, locale)} dos {format_number(rated, locale)} pedidos "
        f"avaliados receberam nota 5, e {_percent(counts[0], rated, locale)}, nota 1."
    )
    frame = pd.DataFrame(
        {
            "label": [
                f"{'Rating' if is_en else 'Nota'} {score}" for score in range(5, 0, -1)
            ],
            "count": counts[::-1],
        }
    )
    _bars(
        frame,
        "count",
        "label",
        frame["count"].map(lambda v: _percent(v, rated, locale)),
        locale,
    )


def render_olist_sellers(totals: dict[str, Any], locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    st.title("Seller performance" if is_en else "Desempenho de vendedores")
    deciles = pd.DataFrame(totals["seller_deciles"])
    tiers = pd.DataFrame(totals["seller_tiers"])
    gmv = float(deciles["gmv"].sum())
    pairs = tiers.sum(numeric_only=True)
    columns = st.columns(3)
    columns[0].metric(
        "Active sellers" if is_en else "Vendedores ativos",
        format_number(totals["totals"]["sellers"], locale),
    )
    columns[1].metric(
        "GMV of the top 10%" if is_en else "GMV dos 10% maiores",
        _percent(deciles["gmv"].iloc[0], gmv, locale),
    )
    columns[2].metric(
        "Late deliveries" if is_en else "Entregas em atraso",
        _percent(pairs["late"], pairs["evaluable"], locale),
    )
    _source(totals, locale)

    st.header("Concentration" if is_en else "Concentração")
    st.write(
        f"The top 10% of sellers account for {_percent(deciles['gmv'].iloc[0], gmv, locale)} of "
        f"GMV. The bottom half accounts for {_percent(deciles['gmv'].iloc[5:].sum(), gmv, locale)}."
        if is_en
        else f"Os 10% maiores vendedores concentram {_percent(deciles['gmv'].iloc[0], gmv, locale)} "
        f"do GMV. A metade menor soma {_percent(deciles['gmv'].iloc[5:].sum(), gmv, locale)}."
    )
    deciles["label"] = [
        (f"Top {10 * n}%" if is_en else f"{10 * n}% maiores")
        if n == 1
        else (f"{10 * n - 10}–{10 * n}%")
        for n in deciles["decile"]
    ]
    _bars(
        deciles,
        "gmv",
        "label",
        deciles["gmv"].map(lambda v: _percent(v, gmv, locale)),
        locale,
    )

    st.header("Size and delays" if is_en else "Porte e atraso")
    tiers["label"] = tiers["tier"].map(
        lambda tier: _TIERS.get(tier, ("Outros", "Other"))[int(is_en)]
    )
    rates = tiers["late"] / tiers["evaluable"]
    st.write(
        f"The delay rate goes from {format_number(100 * rates.min(), locale, decimals=1)}% to "
        f"{format_number(100 * rates.max(), locale, decimals=1)}% across the four sizes, so seller "
        "size alone explains little."
        if is_en
        else f"A taxa de atraso vai de {format_number(100 * rates.min(), locale, decimals=1)}% a "
        f"{format_number(100 * rates.max(), locale, decimals=1)}% entre os portes. O porte, "
        "sozinho, explica pouco."
    )
    st.table(
        pd.DataFrame(
            {
                ("Orders per seller" if is_en else "Pedidos por vendedor"): tiers[
                    "label"
                ],
                ("Sellers" if is_en else "Vendedores"): tiers["sellers"].map(
                    lambda v: format_number(v, locale)
                ),
                ("Share of GMV" if is_en else "Parte do GMV"): tiers["gmv"].map(
                    lambda v: _percent(v, gmv, locale)
                ),
                ("Late deliveries" if is_en else "Entregas em atraso"): tiers.apply(
                    lambda row: _percent(row["late"], row["evaluable"], locale), axis=1
                ),
            }
        ),
        hide_index=True,
    )

    st.header("Where the sellers are" if is_en else "Onde estão os vendedores")
    states = pd.DataFrame(totals["seller_states"])
    states["label"] = states["state"].replace("other", "Other" if is_en else "Outros")
    leader = states.iloc[0]
    st.write(
        f"{leader['label']} has {_percent(leader['sellers'], states['sellers'].sum(), locale)} of "
        f"sellers and {_percent(leader['gmv'], gmv, locale)} of GMV."
        if is_en
        else f"{leader['label']} reúne {_percent(leader['sellers'], states['sellers'].sum(), locale)} "
        f"dos vendedores e {_percent(leader['gmv'], gmv, locale)} do GMV."
    )
    _bars(
        states,
        "gmv",
        "label",
        states["gmv"].map(lambda v: _percent(v, gmv, locale)),
        locale,
    )
    st.caption(
        "An order with items from two sellers counts once for each. No seller is shown individually."
        if is_en
        else "Um pedido com itens de dois vendedores conta uma vez para cada um. Nenhum vendedor "
        "aparece individualmente."
    )


def render_olist_retention(totals: dict[str, Any], locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    st.title("Customer retention" if is_en else "Retenção de clientes")
    frame = pd.DataFrame(totals["repurchase"])
    if not is_en:
        frame["quarter"] = frame["quarter"].map(
            lambda value: f"{value[5]}º tri. {value[:4]}"
        )
    limits = [int(name.split("_")[1]) for name in frame if name.startswith("within_")]
    metrics = st.columns(len(limits))
    for column, limit in zip(metrics, limits, strict=True):
        observed = frame.dropna(subset=[f"within_{limit}"])
        column.metric(
            f"Bought again within {limit} days"
            if is_en
            else f"Compraram de novo em {limit} dias",
            _percent(
                observed[f"within_{limit}"].sum(), observed["customers"].sum(), locale
            ),
        )
    _source(totals, locale)

    st.header("Repeat purchases by quarter" if is_en else "Recompra por trimestre")
    st.write(
        "Most customers bought only once. Each line shows the share of new customers of the "
        "quarter who placed another order on a later day."
        if is_en
        else "A maioria dos clientes comprou uma única vez. Cada linha mostra a parte dos novos "
        "clientes do trimestre que fez outro pedido em um dia posterior."
    )
    long = frame.melt(
        id_vars=["quarter", "customers"],
        value_vars=[f"within_{limit}" for limit in limits],
        var_name="window",
        value_name="returned",
    ).dropna(subset=["returned"])
    long["rate"] = 100 * long["returned"].astype(float) / long["customers"]
    suffix = "days" if is_en else "dias"
    long["window"] = long["window"].map(
        {f"within_{n}": f"{n} {suffix}" for n in limits}
    )
    figure = px.line(
        long,
        x="quarter",
        y="rate",
        color="window",
        markers=True,
        color_discrete_sequence=[_BLUE, _ORANGE, "#157568"],
        labels={"quarter": "", "rate": "", "window": ""},
    )
    figure.update_traces(
        line_width=3, hovertemplate="%{x}: %{y:.1f}%<extra>%{fullData.name}</extra>"
    )
    figure.update_yaxes(ticksuffix="%", rangemode="tozero", nticks=6)
    figure.update_xaxes(
        type="category", categoryorder="array", categoryarray=list(frame["quarter"])
    )
    _show(figure, locale)

    pending = "Not complete" if is_en else "Prazo incompleto"
    table = {
        ("First purchase" if is_en else "Primeira compra"): frame["quarter"],
        ("New customers" if is_en else "Novos clientes"): frame["customers"].map(
            lambda v: format_number(v, locale)
        ),
    }
    for limit in limits:
        table[f"{limit} {suffix}"] = [
            pending if pd.isna(value) else _percent(value, customers, locale)
            for value, customers in zip(
                frame[f"within_{limit}"], frame["customers"], strict=True
            )
        ]
    st.table(pd.DataFrame(table), hide_index=True)
    st.caption(
        "A rate appears only when every customer of the quarter had the full window until the "
        "end of the data."
        if is_en
        else "A taxa só aparece quando todos os clientes do trimestre tiveram o prazo completo "
        "até o fim dos dados."
    )
