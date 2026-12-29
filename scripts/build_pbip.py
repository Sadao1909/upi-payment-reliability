"""Build the checked-in, source-controlled PBIR and TMDL definitions."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1] / "dashboard"
REPORT = ROOT / "UPI.Report"
DEFINITION = REPORT / "definition"
MODEL = ROOT / "UPI.SemanticModel"
TMDL = MODEL / "definition"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
NAVY = "#172B4D"
BLUE = "#2563EB"
AMBER = "#B45309"
SLATE = "#64748B"
BORDER = "#DDE4ED"
TEXT = {"s": ("string", "type text"), "i": ("int64", "Int64.Type"),
        "d": ("dateTime", "type date"), "dt": ("dateTime", "type datetime")}
INR = '"₹"#,0.00'
COUNT = "#,0"
PCT = "0.00%"
TABLES = {
    "FactAttempt": {
        "merchant_id": "i", "date_key": "i", "hour": "i", "bank_name": "s",
        "failure_reason": "s", "amount_paise": "i", "payment_terminal": "i",
        "recovery_paise": "i",
    },
    "DimDate": {"date_key": "i", "date": "d", "week_start": "d"},
    "DimMerchant": {"merchant_id": "i", "city": "s", "category": "s", "size_tier": "s"},
    "DimBank": {"bank_name": "s"},
    "DimReason": {"failure_reason": "s", "failure_class": "s"},
    "FactRisk": {
        "merchant_id": "i", "date_key": "i", "mature": "i", "quiet": "i", "last_seen": "dt",
    },
    "MatchedPairs": {
        "size_tier": "s", "week": "i", "pair_rank": "i", "merchant_id_exposed": "i",
        "merchant_id_control": "i", "quiet_exposed": "i", "quiet_control": "i",
    },
    "Scenario": {"Rate": "i"},
}
MEASURES = {
    "FactAttempt": {
        "Attempts": ("COUNTROWS(FactAttempt)", COUNT),
        "Successful Attempts": ('CALCULATE([Attempts], KEEPFILTERS(DimReason[failure_class] = "Approved"))', COUNT),
        "Attempt Success Rate": (
            'DIVIDE(CALCULATE([Successful Attempts], REMOVEFILTERS(DimReason)), CALCULATE([Attempts], REMOVEFILTERS(DimReason)))', PCT
        ),
        "Failed Attempts": ('CALCULATE([Attempts], KEEPFILTERS(DimReason[failure_class] <> "Approved"))', COUNT),
        "Failed Attempt INR": (
            'DIVIDE(CALCULATE(SUM(FactAttempt[amount_paise]), KEEPFILTERS(DimReason[failure_class] <> "Approved")), 100)', INR
        ),
        "Payments": ("SUM(FactAttempt[payment_terminal])", COUNT),
        "Successful Payments": (
            'CALCULATE([Payments], KEEPFILTERS(DimReason[failure_class] = "Approved"))', COUNT
        ),
        "Route Eligible INR": ("DIVIDE(SUM(FactAttempt[recovery_paise]), 100)", INR),
        "Recovery Rate": (
            "IF(ISFILTERED(Scenario[Rate]), DIVIDE(MAX(Scenario[Rate]), 100), 0.35)", PCT
        ),
        "Recoverable INR": ("ROUND([Route Eligible INR] * [Recovery Rate], 2)", INR),
        "Route Principal for Flagged Merchant": (
            "CALCULATE([Route Eligible INR], KEEPFILTERS(TREATAS(VALUES(FactRisk[merchant_id]), DimMerchant[merchant_id])))",
            INR,
        ),
        "Technical Decline Rate": (
            'DIVIDE(CALCULATE([Attempts], DimReason[failure_class] = "Technical"), [Attempts])', PCT
        ),
    },
    "FactRisk": {
        "Failure Runs": ("COUNTROWS(FactRisk)", COUNT),
        "Flagged Merchants": ("DISTINCTCOUNT(FactRisk[merchant_id])", COUNT),
        "Mature Runs": ("SUM(FactRisk[mature])", COUNT),
        "Quiet Runs": ("SUM(FactRisk[quiet])", COUNT),
        "Quiet Run Rate": ("DIVIDE([Quiet Runs], [Mature Runs])", PCT),
        "Last Seen IST": ("MAX(FactRisk[last_seen])", "dd MMM yyyy HH:mm"),
    },
    "MatchedPairs": {
        "Matched Pair Count": ("COUNTROWS(MatchedPairs)", COUNT),
        "Exposed Quiet Rate": ("DIVIDE(SUM(MatchedPairs[quiet_exposed]), [Matched Pair Count])", PCT),
        "Control Quiet Rate": ("DIVIDE(SUM(MatchedPairs[quiet_control]), [Matched Pair Count])", PCT),
    },
}


def write(path: Path, value: str) -> None:
    """Write a UTF-8 project definition."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + "\n", encoding="utf-8")


def dump(path: Path, value: dict) -> None:
    """Write a readable JSON definition."""
    write(path, json.dumps(value, indent=2, ensure_ascii=False))


def semantic_model() -> None:
    """Write typed import partitions, one-way dimension links and measures."""
    dump(MODEL / "definition.pbism", {"version": "4.2", "settings": {}})
    write(TMDL / "database.tmdl", "database\n\tcompatibilityLevel: 1606")
    write(
        TMDL / "model.tmdl",
        "model Model\n\tculture: en-IN\n\tdefaultPowerBIDataSourceVersion: powerBI_V3"
        "\n\tsourceQueryCulture: en-IN\n\tvalueFilterBehavior: independent"
        "\n\nannotation __PBI_TimeIntelligenceEnabled = 0"
        "\n\nannotation PBI_ProTooling = [\"DevMode\"]\n\n"
        + "\n".join(f"ref table {name}" for name in TABLES),
    )
    parameter = TMDL / "expressions.tmdl"
    if not parameter.exists():
        write(
            parameter,
            'expression DataFolder = "C:\\UPI\\data" meta '
            '[IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        )
    for name, columns in TABLES.items():
        lines = [f"table {name}"]
        if name == "DimDate":
            lines.append("\tdataCategory: Time")
        if name in {"FactAttempt", "FactRisk", "MatchedPairs"}:
            lines.append("\tisHidden")
        for measure, (dax, fmt) in MEASURES.get(name, {}).items():
            lines.extend(["", f"\tmeasure '{measure}' = {dax}"])
            if fmt:
                lines.append(f"\t\tformatString: {fmt}")
        for column, kind in columns.items():
            lines.extend(
                ["", f"\tcolumn {column}", f"\t\tdataType: {TEXT[kind][0]}",
                 "\t\tsummarizeBy: none", f"\t\tsourceColumn: {column}"]
            )
            if kind in {"d", "dt"}:
                display = "dd MMM" if kind == "d" else "dd MMM yyyy HH:mm"
                lines.append(f"\t\tformatString: {display}")
            if name == "DimDate" and column == "date":
                lines.append("\t\tisKey")
        if name == "Scenario":
            source = "Table.FromColumns({{20..50}}, type table [Rate=Int64.Type])"
        else:
            types = ", ".join(f'{{"{col}", {TEXT[kind][1]}}}' for col, kind in columns.items())
            source = (
                f'let Source = Csv.Document(File.Contents(DataFolder & "\\{name}.csv"), '
                '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]), '
                'Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]), '
                'Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, '
                f'Table.ColumnNames(Headers)), Typed = Table.TransformColumnTypes(Nulls, {{{types}}}, "en-US") in Typed'
            )
        lines.extend(["", f"\tpartition {name} = m", "\t\tmode: import", f"\t\tsource = {source}"])
        write(TMDL / "tables" / f"{name}.tmdl", "\n".join(lines))
    links = [
        ("FactAttempt", "DimDate", "date_key"),
        ("FactAttempt", "DimMerchant", "merchant_id"),
        ("FactAttempt", "DimBank", "bank_name"),
        ("FactAttempt", "DimReason", "failure_reason"),
        ("FactRisk", "DimDate", "date_key"),
        ("FactRisk", "DimMerchant", "merchant_id"),
    ]
    write(
        TMDL / "relationships.tmdl",
        "\n\n".join(
            f"relationship {uuid5(NAMESPACE_URL, fact + dim + column)}\n"
            f"\tfromColumn: {fact}.{column}\n\ttoColumn: {dim}.{column}"
            for fact, dim, column in links
        ),
    )


def literal(value: str | int | bool) -> dict:
    """Encode a report-format literal."""
    if isinstance(value, bool):
        serialized = str(value).lower()
    elif isinstance(value, int):
        serialized = f"{value}D"
    else:
        serialized = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": serialized}}}


def color(value: str) -> dict:
    return {"solid": {"color": literal(value)}}


def style(**properties: object) -> list[dict]:
    return [{"properties": properties}]


def projection(entity: str, prop: str, measure: bool = False) -> dict:
    """Build a semantic projection without auto-aggregation."""
    field = {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}
    return {
        "field": {"Measure" if measure else "Column": field},
        "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop, "active": True,
    }


def measure(name: str, table: str = "FactAttempt") -> dict:
    return projection(table, name, measure=True)


def visual(
    page: str, key: str, kind: str, title: str, box: tuple[int, int, int, int],
    wells: dict[str, list[dict]] | None = None, objects: dict | None = None,
    sort: tuple[dict, str] | None = None,
) -> None:
    """Write one native visual with explicit layout and query bindings."""
    vid = uuid5(NAMESPACE_URL, page + key).hex[:20]
    x, y, width, height = box
    body = {
        "visualType": kind,
        "visualContainerObjects": {
            "title": style(
                show=literal(bool(title)), text=literal(title), bold=literal(True),
                fontSize=literal(15), fontFamily=literal("Segoe UI"), fontColor=color(NAVY),
            ),
            "subTitle": style(show=literal(False)),
            "background": style(show=literal(kind != "textbox"), color=color("#FFFFFF"), transparency=literal(0)),
            "border": style(show=literal(kind != "textbox"), color=color(BORDER), radius=literal(5)),
        },
    }
    if wells:
        body["query"] = {"queryState": {role: {"projections": fields} for role, fields in wells.items()}}
    if sort:
        body["query"]["sortDefinition"] = {
            "sort": [{"field": sort[0]["field"], "direction": sort[1]}],
            "isDefaultSort": False,
        }
    if objects:
        body["objects"] = objects
    dump(
        DEFINITION / "pages" / page / "visuals" / vid / "visual.json",
        {
            "$schema": SCHEMA + "visualContainer/2.5.0/schema.json",
            "name": vid,
            "position": {"x": x, "y": y, "width": width, "height": height,
                         "z": y * 2000 + x, "tabOrder": y * 2000 + x},
            "visual": body,
        },
    )


def text_block(page: str, key: str, lines: list[tuple[str, int, str]], box: tuple) -> None:
    paragraphs = [
        {
            "textRuns": [{"value": text, "textStyle": {
                "fontFamily": "Segoe UI", "fontSize": f"{size}pt", "color": tone,
                "fontWeight": "bold" if size >= 20 else "normal",
            }}],
        }
        for text, size, tone in lines
    ]
    visual(page, key, "textbox", "", box, objects={"general": style(paragraphs=paragraphs)})


def slicer(page: str, title: str, x: int, field: dict, numeric: bool = False) -> None:
    visual(
        page, title, "slicer", title, (x, 204, 318, 108 if numeric else 76), {"Values": [field]},
        {"data": style(mode=literal("Between" if numeric else "Dropdown")),
         "header": style(show=literal(False))},
    )


def cards(page: str, definitions: list[tuple[str, str, str]]) -> None:
    for index, (title, name, table) in enumerate(definitions):
        visual(
            page, name, "card", title, (24 + index * 332, 88, 318, 104),
            {"Data": [measure(name, table)]},
            {"labels": style(fontSize=literal(25), labelDisplayUnits=literal(1), color=color(NAVY)),
             "categoryLabels": style(show=literal(False))},
        )


def report_pages() -> None:
    """Compose the two pages and use one amber warning scale."""
    reliability, risk = "reliability", "merchantrisk"
    for page, title in ((reliability, "Reliability"), (risk, "Merchant risk")):
        dump(
            DEFINITION / "pages" / page / "page.json",
            {"$schema": SCHEMA + "page/2.2.0/schema.json", "name": page,
             "displayName": title, "displayOption": "FitToPage", "height": 860, "width": 1360},
        )
    dump(DEFINITION / "pages" / "pages.json", {
        "$schema": SCHEMA + "pagesMetadata/1.0.0/schema.json",
        "pageOrder": [reliability, risk], "activePageName": reliability,
    })
    text_block(reliability, "header", [
        ("UPI payment reliability", 25, NAVY),
        ("SIMULATED TRANSACTIONS  •  JAN–MAR 2026  •  IST  •  INR", 11, SLATE),
    ], (24, 12, 1314, 67))
    cards(reliability, [
        ("Payment attempts", "Attempts", "FactAttempt"),
        ("Attempt success rate", "Attempt Success Rate", "FactAttempt"),
        ("Failed attempt value", "Failed Attempt INR", "FactAttempt"),
        ("Route-eligible principal", "Route Eligible INR", "FactAttempt"),
    ])
    for index, (title, table, column) in enumerate([
        ("Week starting", "DimDate", "week_start"), ("City", "DimMerchant", "city"),
        ("Merchant category", "DimMerchant", "category"), ("Route", "DimBank", "bank_name"),
    ]):
        slicer(reliability, title, 24 + index * 332, projection(table, column))
    week = projection("DimDate", "week_start")
    visual(
        reliability, "trend", "lineChart", "How did attempt success change by week?",
        (24, 293, 650, 223), {"Category": [week], "Y": [measure("Attempt Success Rate")]},
        {"dataPoint": style(fill=color(BLUE))}, (week, "Ascending"),
    )
    city = projection("DimMerchant", "city")
    visual(
        reliability, "city", "barChart", "Which cities had lower attempt success?",
        (688, 293, 650, 223), {"Category": [city], "Y": [measure("Attempt Success Rate")]},
        {"dataPoint": style(fill=color(BLUE))}, (measure("Attempt Success Rate"), "Ascending"),
    )
    heat_measure = measure("Technical Decline Rate")
    heat_objects = {
        "grid": style(rowPadding=literal(4)), "columnHeaders": style(fontSize=literal(10)),
        "rowHeaders": style(fontSize=literal(11)),
        "subTotals": style(rowSubtotals=literal(False), columnSubtotals=literal(False)),
        "totals": style(rowGrandTotals=literal(False), columnGrandTotals=literal(False)),
        "values": style(fontSize=literal(10)) + [{
            "properties": {"backColor": {"solid": {"color": {"expr": {
                "FillRule": {
                    "Input": {"SelectRef": {"ExpressionName": heat_measure["queryRef"]}},
                    "FillRule": {"linearGradient2": {
                        "min": {"color": literal("#F4F7FB")["expr"]},
                        "max": {"color": literal("#EAA656")["expr"]},
                        "nullColoringStrategy": {"strategy": literal("noColor")["expr"]},
                    }},
                },
            }}}}},
            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                         "metadata": heat_measure["queryRef"]},
        }],
    }
    visual(
        reliability, "heatmap", "pivotTable", "When did technical declines cluster?  •  IST hour",
        (24, 530, 832, 266),
        {"Rows": [projection("DimBank", "bank_name")],
         "Columns": [projection("FactAttempt", "hour")], "Values": [heat_measure]},
        heat_objects,
    )
    visual(
        reliability, "failure_reasons", "tableEx", "What drove failed count and value?",
        (870, 530, 468, 266),
        {"Values": [projection("DimReason", "failure_reason"),
                    measure("Failed Attempts"), measure("Failed Attempt INR")]},
        {"grid": style(rowPadding=literal(4))}, (measure("Failed Attempts"), "Descending"),
    )
    text_block(reliability, "scope", [
        ("Review route-hour cells alongside attempt volume. Failed attempt value can include retries. Darker amber marks higher technical decline rates.", 11, SLATE),
    ], (24, 811, 1314, 33))

    text_block(risk, "header", [
        ("Merchant risk and fallback routing", 25, NAVY),
        ("SIMULATED OUTCOMES  •  SEVEN-DAY FOLLOW-UP  •  INR", 11, SLATE),
    ], (24, 12, 1314, 67))
    cards(risk, [
        ("Merchants flagged", "Flagged Merchants", "FactRisk"),
        ("Quiet rate in mature runs", "Quiet Run Rate", "FactRisk"),
        ("Selected recovery rate", "Recovery Rate", "FactAttempt"),
        ("Scenario recoverable value", "Recoverable INR", "FactAttempt"),
    ])
    for index, (title, table, column, numeric) in enumerate([
        ("Index week / terminal week", "DimDate", "week_start", False),
        ("Merchant city", "DimMerchant", "city", False),
        ("Merchant size", "DimMerchant", "size_tier", False),
        ("Recovery rate cap (%)", "Scenario", "Rate", True),
    ]):
        slicer(risk, title, 24 + index * 332, projection(table, column), numeric)
    risk_measure = lambda name: measure(name, "FactRisk")
    visual(
        risk, "watchlist", "tableEx", "Which merchants should operations review?",
        (24, 324, 1314, 270),
        {"Values": [
            projection("DimMerchant", "merchant_id"), projection("DimMerchant", "city"),
            projection("DimMerchant", "size_tier"), risk_measure("Failure Runs"),
            risk_measure("Mature Runs"), risk_measure("Quiet Runs"),
            risk_measure("Last Seen IST"), measure("Route Principal for Flagged Merchant"),
        ]}, {"grid": style(rowPadding=literal(6))},
        (risk_measure("Failure Runs"), "Descending"),
    )
    paired = [
        ("Matched merchants per group", "Matched Pair Count"),
        ("Exposed merchants went quiet", "Exposed Quiet Rate"),
        ("Comparison merchants went quiet", "Control Quiet Rate"),
    ]
    for index, (title, name) in enumerate(paired):
        visual(
            risk, name, "card", title, (24 + index * 443, 606, 428, 101),
            {"Data": [measure(name, "MatchedPairs")]},
            {"labels": style(fontSize=literal(27), labelDisplayUnits=literal(1), color=color(NAVY)),
             "categoryLabels": style(show=literal(False))},
        )
    text_block(risk, "scope", [
        ("Watchlist. A flag fires at the third consecutive failed attempt. The quiet rate excludes runs without seven days of follow-up.", 12, NAVY),
        ("Matched comparison. Fixed full-period snapshot. It measures a planted association in synthetic data.", 12, NAVY),
        ("Routing scenario. The upper slider handle sets the rate. Clearing the filter restores 35%. Eligible value uses each terminal payment once.", 12, SLATE),
    ], (24, 714, 1314, 116))


def report() -> None:
    """Write the project manifest, consultant palette and report definitions."""
    dump(ROOT / "UPI.pbip", {"version": "1.0", "artifacts": [{"report": {"path": "UPI.Report"}}],
                            "settings": {"enableAutoRecovery": True}})
    dump(REPORT / "definition.pbir", {"version": "4.0",
         "datasetReference": {"byPath": {"path": "../UPI.SemanticModel"}}})
    dump(DEFINITION / "version.json", {"$schema": SCHEMA + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    theme = "UPI-Minimalist-Consulting.json"
    dump(REPORT / "StaticResources" / "RegisteredResources" / theme, {
        "name": "UPI Minimalist Consulting", "dataColors": [BLUE, SLATE, "#8BA6CC", AMBER],
        "foreground": NAVY, "background": "#FFFFFF", "tableAccent": BLUE,
        "good": BLUE, "neutral": SLATE, "bad": AMBER,
        "textClasses": {
            "label": {"fontFace": "Segoe UI", "fontSize": 11, "color": SLATE},
            "title": {"fontFace": "Segoe UI", "fontSize": 15, "color": NAVY},
            "callout": {"fontFace": "Segoe UI", "fontSize": 28, "color": NAVY},
            "header": {"fontFace": "Segoe UI", "fontSize": 12, "color": NAVY},
        },
    })
    dump(DEFINITION / "report.json", {
        "$schema": SCHEMA + "report/3.5.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "Fluent2-CY26SU12", "type": "SharedResources",
                          "reportVersionAtImport": {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"}},
            "customTheme": {"name": theme, "type": "RegisteredResources",
                            "reportVersionAtImport": {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"}},
        },
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources", "items": [
                {"name": "Fluent2-CY26SU12", "path": "BaseThemes/Fluent2-CY26SU12.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": [
                {"name": theme, "path": theme, "type": "CustomTheme"}]},
        ],
        "settings": {"useEnhancedTooltips": True, "exportDataMode": "AllowSummarized"},
    })
    report_pages()


if __name__ == "__main__":
    semantic_model()
    report()
