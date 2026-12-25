"""Build the management report (Excel) from the database.

The Summary, SLA, Department and Trend tabs hold live formulas over the 'Ticket data'
tab. Agent, backlog and customer tabs are the output of the numbered SQL queries.
"""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

ROOT = Path(__file__).resolve().parents[1]
INK, BLUE, RED = "1F2933", "2A78D6", "B42318"
HEAD = PatternFill("solid", start_color="1F3A5F")
BAD, OK = PatternFill("solid", bgColor="FBD5D0"), PatternFill("solid", bgColor="D3EFDC")
LINE = Border(bottom=Side(style="thin", color="D9DEE4"))


def q(con, name):
    return pd.read_sql(next((ROOT / "sql").glob(f"{name}_*.sql")).read_text(), con)


def f(size=10, bold=False, color=INK):
    return Font(name="Arial", size=size, bold=bold, color=color)


def title(ws, text, note):
    ws.sheet_view.showGridLines = False
    ws["A1"], ws["A2"] = text, note
    ws["A1"].font, ws["A2"].font = f(15, True), f(9, color="5F6B7A")


def table(ws, row, headers, rows, formats, widths=None):
    for j, h in enumerate(headers, 1):
        c = ws.cell(row, j, h)
        c.font, c.fill = f(10, True, "FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if formats[j - 1] is None else "right")
    ws.row_dimensions[row].height = 45
    for i, r in enumerate(rows, row + 1):
        for j, v in enumerate(r, 1):
            c = ws.cell(i, j, None if v is None or v != v else v)
            c.font, c.border = f(), LINE
            if formats[j - 1]:
                c.number_format = formats[j - 1]
    for j, w in enumerate(widths or [], 1):
        ws.column_dimensions[L(j)].width = w


def chart_defaults(ch, t, w=17, h=8.5):
    ch.title, ch.width, ch.height, ch.roundedCorners = t, w, h, False
    ch.title.overlay = False
    ch.x_axis.delete = ch.y_axis.delete = False
    if ch.legend:
        ch.legend.position, ch.legend.overlay = "b", False


def management_flags(con):
    """Turn query results into plain decisions. Thresholds are listed on the Summary tab."""
    out = []
    dep, cap, pri, back = q(con, "06"), q(con, "11"), q(con, "04"), q(con, "09")
    cap = cap.set_index("department")
    for r in dep[(dep.last_utilisation_pct > 100)].itertuples():
        c = cap.loc[r.department]
        out.append(("Capacity", f"{r.department}: ticket volume changed {r.volume_change_pct:+.0f}% in six months with the same "
                    f"{r.agents} agents. Load is {r.last_utilisation_pct:.0f}% of plan and SLA moved from {r.prior_sla_pct:.0f}% to "
                    f"{r.last_sla_pct:.0f}%. Reaching a 90% load needs capacity for about {c.capacity_gap_tickets:.0f} more tickets a month "
                    f"(about {c.capacity_gap_agents:.0f} agents)."))
    lend = cap[cap.utilisation_pct < 70]
    for d, r in lend.iterrows():
        out.append(("Reallocation", f"{d} runs at {r.utilisation_pct:.0f}% of plan, with room for about "
                    f"{-r.capacity_gap_tickets:.0f} tickets a month. Check whether its agents have the skills to help elsewhere."))
    for r in pri[pri.gap_pts < -10].itertuples():
        out.append(("SLA", f"{r.priority} tickets meet target {r.sla_pct:.0f}% of the time against a {r.goal_pct:.0f}% goal."))
    late = back[back.sla_status == "Breached"]
    stuck = int((late.status == "Pending Customer").sum())
    out.append(("Backlog", f"{len(late)} of {len(back)} open tickets are past target, and {stuck} of those are waiting on the customer. "
                "Decide whether the SLA clock should pause while a ticket waits on a customer."))
    return out


def build(con, out_dir=ROOT / "reports"):
    as_of = pd.Timestamp(con.execute("SELECT as_of FROM snapshot").fetchone()[0])
    facts = pd.read_sql("""SELECT ticket_id, created_month, department, agent_name, priority, status, sla_status,
        resolution_hours, target_resolution_hours, csat_score, is_open FROM v_ticket_facts ORDER BY ticket_id""", con)
    facts["created_month"] = pd.to_datetime(facts.created_month).dt.date   # real dates: safe to compare in Excel
    wb = Workbook()
    s = wb.active
    s.title = "Summary"
    tabs = {n: wb.create_sheet(n) for n in ["SLA by priority", "Departments", "Monthly trend", "Agent workload",
                                            "Open backlog", "Customers at risk", "Ticket data"]}
    n = len(facts) + 1
    rng = {c: f"'Ticket data'!${L(i)}$2:${L(i)}${n}" for i, c in enumerate(facts.columns, 1)}
    d = tabs["Ticket data"]
    table(d, 1, list(facts.columns), facts.astype(object).where(facts.notna(), None).itertuples(index=False),
          [None, "mmm yyyy"] + [None] * 5 + ["0.0", "0", "0", "0"], [11, 14, 24, 18, 10, 18, 12, 12, 12, 9, 9])
    d.freeze_panes, d.auto_filter.ref = "A2", f"A1:{L(len(facts.columns))}{n}"

    months = sorted(facts.created_month.unique())
    cur, prev = months[-1], months[-2]
    first6, prior6 = months[-6], months[-12]
    nice = lambda m: f"{m:%b %Y}"

    def sla(*crit):
        c = "".join(f",{rng[k]},{v}" for k, v in crit)
        met = f'COUNTIFS({rng["sla_status"]},"Met"{c})'
        return f'=IFERROR({met}/({met}+COUNTIFS({rng["sla_status"]},"Breached"{c})),"")'

    # Summary
    title(s, "Support operations report", f"Veltrona Digital (fictional company, synthetic data). Data as of {as_of:%d %B %Y}.")
    s["A4"], s["B4"], s["C4"], s["D4"] = "Measure", cur, prev, "Change"
    s["A5"], s["A6"], s["A7"], s["A8"] = "Tickets created", "SLA compliance", "Average resolution (hours)", "Average CSAT (1 to 5)"
    for col in "BC":
        m = f"{col}$4"
        s[f"{col}5"] = f'=COUNTIFS({rng["created_month"]},{m})'
        s[f"{col}6"] = sla(("created_month", m))
        s[f"{col}7"] = f'=AVERAGEIFS({rng["resolution_hours"]},{rng["created_month"]},{m})'
        s[f"{col}8"] = f'=AVERAGEIFS({rng["csat_score"]},{rng["created_month"]},{m})'
    for r, fmt in {5: "#,##0", 6: "0.0%", 7: "0.0", 8: "0.00"}.items():
        s[f"D{r}"] = f"=B{r}-C{r}"
        for col in "BCD":
            s[f"{col}{r}"].number_format = fmt
        s[f"D{r}"].number_format = f"+{fmt};-{fmt};{fmt}"
    s["A9"], s["B9"] = "Open tickets now", f'=SUM({rng["is_open"]})'
    s["A10"], s["B10"] = "Open and past target", f'=COUNTIFS({rng["is_open"]},1,{rng["sla_status"]},"Breached")'
    s["B4"].number_format = s["C4"].number_format = "mmm yyyy"
    for row in s["A4:D4"]:
        for c in row:
            c.font, c.fill = f(10, True, "FFFFFF"), HEAD
            c.alignment = Alignment(horizontal="left" if c.column == 1 else "right")
    for row in s["A5:D10"]:
        for c in row:
            c.font, c.border = f(11, c.column == 2), LINE
    s["A12"] = "Decisions for management"
    s["A12"].font = f(12, True)
    r = 13
    for kind, text in management_flags(con):
        s.cell(r, 1, kind).font = f(10, True)
        s.cell(r, 2, text).font = f()
        s.merge_cells(start_row=r, start_column=2, end_row=r, end_column=9)
        s.cell(r, 2).alignment, s.cell(r, 1).alignment = Alignment(wrap_text=True, vertical="top"), Alignment(vertical="top")
        s.row_dimensions[r].height = 15 * (len(text) // 105 + 1) + 4
        r += 1
    r += 1
    for t in ["How to read this",
              "SLA compliance = resolved within target / (resolved + open past target). Open tickets still inside target are left out.",
              "Average resolution counts resolved tickets only, so the newest month looks faster than it is until its slow tickets close.",
              "Hours are elapsed clock hours. The average is pulled up by a few very old tickets; see the median on the priority tab.",
              "Flags: load over 100% of plan, load under 70% of plan, or SLA more than 10 points under goal."]:
        s.cell(r, 1, t).font = f(9, t == "How to read this", "5F6B7A")
        r += 1
    s.column_dimensions["A"].width = 30
    for col in "BCDEFGHI":
        s.column_dimensions[col].width = 13

    # SLA by priority
    ws, p = tabs["SLA by priority"], q(con, "04")
    title(ws, "SLA by priority", "All months. Goal and target come from the SLA targets table.")
    rows = [[x.priority, x.target_resolution_hours, f'=COUNTIFS({rng["priority"]},A{i})',
             f'=COUNTIFS({rng["priority"]},A{i},{rng["sla_status"]},"Breached")', sla(("priority", f"A{i}")),
             x.goal_pct / 100, f"=(E{i}-F{i})*100", f'=AVERAGEIFS({rng["resolution_hours"]},{rng["priority"]},A{i})', x.median_hours]
            for i, x in enumerate(p.itertuples(), 5)]
    table(ws, 4, ["Priority", "Target (hours)", "Tickets", "Breached", "SLA compliance", "Goal", "Gap (points)", "Mean hours", "Median hours"],
          rows, [None, "0", "#,##0", "#,##0", "0.0%", "0%", "+0.0;-0.0", "0.0", "0.0"], [14] + [13] * 8)
    ws.conditional_formatting.add("G5:G8", CellIsRule(operator="lessThan", formula=["0"], fill=BAD))
    ws.conditional_formatting.add("G5:G8", CellIsRule(operator="greaterThanOrEqual", formula=["0"], fill=OK))
    ch = BarChart()
    ch.add_data(Reference(ws, min_col=5, max_col=6, min_row=4, max_row=8), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=8))
    chart_defaults(ch, "SLA compliance against goal")
    ch.y_axis.scaling.min, ch.y_axis.scaling.max, ch.y_axis.number_format = 0, 1, "0%"
    ch.series[0].graphicalProperties.solidFill, ch.series[1].graphicalProperties.solidFill = BLUE, "B8C0CA"
    ws.add_chart(ch, "A11")

    # Departments
    ws, dep = tabs["Departments"], q(con, "06")
    title(ws, "Departments: last six months against the six before", f"{nice(first6)} to {nice(cur)} compared with {nice(prior6)} to {nice(months[-7])}. Load = tickets / planned workload.")
    rows = []
    for i, x in enumerate(dep.itertuples(), 5):
        day = lambda m: f"DATE({m.year},{m.month},1)"
        cnt = lambda lo, hi, extra="": (f'COUNTIFS({rng["department"]},$A{i},{rng["created_month"]},">="&{day(lo)},'
                                        f'{rng["created_month"]},"<="&{day(hi)}{extra})')
        only = lambda op: f',{rng["sla_status"]},"{op}"'
        rate = lambda *w: f'=IFERROR({cnt(*w, only("Met"))}/{cnt(*w, only("<>Pending"))},"")'
        a, b = (prior6, months[-7]), (first6, cur)
        rows.append([x.department, x.agents, x.monthly_plan, "=" + cnt(*a), "=" + cnt(*b), f"=E{i}/D{i}-1",
                     f"=D{i}/(C{i}*6)", f"=E{i}/(C{i}*6)", rate(*a), rate(*b), f"=(J{i}-I{i})*100"])
    table(ws, 4, ["Department", "Agents", "Planned tickets a month", "Tickets, prior 6m", "Tickets, last 6m", "Volume change",
                  "Load, prior 6m", "Load, last 6m", "SLA, prior 6m", "SLA, last 6m", "SLA change (points)"], rows,
          [None, "0", "0", "#,##0", "#,##0", "+0%;-0%", "0%", "0%", "0.0%", "0.0%", "+0.0;-0.0"], [25] + [12] * 10)
    ws.conditional_formatting.add("H5:H9", CellIsRule(operator="greaterThan", formula=["1"], fill=BAD))
    ws.conditional_formatting.add("K5:K9", CellIsRule(operator="lessThan", formula=["-10"], fill=BAD))
    b8 = q(con, "08")
    ws["A12"] = "Does overload go with missed SLAs? Every agent-month, grouped by load"
    ws["A12"].font = f(12, True)
    table(ws, 13, ["Load band", "Agent-months", "Tickets", "SLA compliance"],
          [[x.load_band[3:], x.agent_months, x.tickets, x.sla_pct / 100] for x in b8.itertuples()], [None, "0", "#,##0", "0.0%"])

    # Trend
    ws = tabs["Monthly trend"]
    title(ws, "Monthly trend", "By month the ticket was created.")
    rows = [[m, f'=COUNTIFS({rng["created_month"]},A{i})', sla(("created_month", f"A{i}")),
             sla(("created_month", f"A{i}"), ("department", '"CRM & Integrations"')),
             sla(("created_month", f"A{i}"), ("department", '"<>CRM & Integrations"'))] for i, m in enumerate(months, 5)]
    table(ws, 4, ["Month", "Tickets", "All teams", "CRM & Integrations", "All other teams"], rows,
          ["mmm yyyy", "#,##0", "0.0%", "0.0%", "0.0%"], [12, 12, 14, 16, 16])
    ch = LineChart()
    ch.add_data(Reference(ws, min_col=4, max_col=5, min_row=4, max_row=4 + len(months)), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=4 + len(months)))
    chart_defaults(ch, "SLA compliance by month", 22, 10)
    ch.x_axis.number_format = "mmm yy"
    ch.y_axis.scaling.min, ch.y_axis.scaling.max, ch.y_axis.number_format = 0, 1, "0%"
    for ser, col in zip(ch.series, (BLUE, "8A94A0")):
        ser.graphicalProperties.line.solidFill, ser.graphicalProperties.line.width, ser.smooth = col, 25400, False
    ws.add_chart(ch, "G4")

    # Query-backed lists
    def listing(tab, num, heading, note, cols, fmts, widths, frame=None):
        ws, df = tabs[tab], q(con, num) if frame is None else frame
        title(ws, heading, note)
        table(ws, 4, list(cols.values()), df[list(cols)].astype(object).where(df[list(cols)].notna(), None).itertuples(index=False), fmts, widths)
        ws.freeze_panes, ws.auto_filter.ref = "A5", f"A4:{L(len(cols))}{4 + len(df)}"
        return ws, len(df)

    w = q(con, "07")
    w[["utilisation_pct", "sla_pct"]] /= 100
    ws, k = listing("Agent workload", "07", "Agent workload, last three months", "Load over 100% means more tickets than planned. Source: sql/07.",
                    {"agent_name": "Agent", "department": "Department", "seniority": "Level", "monthly_plan": "Planned a month",
                     "avg_monthly_tickets": "Handled a month", "utilisation_pct": "Load", "sla_pct": "SLA compliance"},
                    [None, None, None, "0", "0.0", "0%", "0.0%"], [20, 25, 12, 12, 12, 10, 13], w)
    ws.conditional_formatting.add(f"F5:F{4 + k}", CellIsRule(operator="greaterThan", formula=["1"], fill=BAD))
    ws, k = listing("Open backlog", "09", "Open backlog, most urgent first", "Work from the top. Source: sql/09.",
                    {"ticket_id": "Ticket", "priority": "Priority", "status": "Status", "department": "Department", "agent_name": "Agent",
                     "customer_id": "Customer", "customer_tier": "Tier", "age_days": "Age (days)", "hours_past_target": "Hours past target", "sla_status": "SLA"},
                    [None] * 7 + ["0.0", "#,##0;-#,##0", None], [10, 10, 18, 24, 18, 11, 16, 11, 13, 11])
    ws.conditional_formatting.add(f"I5:I{4 + k}", FormulaRule(formula=["$I5>0"], fill=BAD))
    c = q(con, "10")
    c["breach_pct"] /= 100
    listing("Customers at risk", "10", "Customers at risk", "Last six months, customers with at least 10 decided tickets. Small counts, so read as a call list, not a ranking of quality. Source: sql/10.",
            {"customer_id": "Customer", "industry": "Industry", "customer_tier": "Tier", "tickets": "Tickets", "breached": "Breached",
             "breach_pct": "Breach rate", "avg_csat": "Average CSAT", "open_tickets": "Open now"},
            [None, None, None, "0", "0", "0%", "0.00", "0"], [12, 20, 16, 10, 10, 12, 13, 10], c)

    for ws in wb.worksheets:
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"support_report_{as_of:%Y-%m}.xlsx"
    wb.save(path)
    return path
