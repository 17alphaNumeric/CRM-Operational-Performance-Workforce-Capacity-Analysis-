"""Write the Tableau extract (one flat CSV) and a packaged workbook (.twbx) that reads it.

The workbook XML is generated here, so the dashboard is versioned like code.
Open the .twbx in Tableau Desktop or Tableau Public Desktop 2026.1 or newer.
"""
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr as qa
import uuid
import zipfile
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DS = "federated.crmsupport"
NAVY, BLUE, GREY, RED = "#1f3a5f", "#2a78d6", "#aab2bd", "#d03b3b"

# name: (caption, tableau type, role, viz type)
COLS = {
    "ticket_id": ("Ticket ID", "string", "dimension", "nominal"),
    "created_at": ("Created", "datetime", "dimension", "ordinal"),
    "department": ("Department", "string", "dimension", "nominal"),
    "agent_name": ("Agent", "string", "dimension", "nominal"),
    "priority": ("Priority", "string", "dimension", "nominal"),
    "status": ("Status", "string", "dimension", "nominal"),
    "sla_status": ("SLA status", "string", "dimension", "nominal"),
    "industry": ("Industry", "string", "dimension", "nominal"),
    "customer_tier": ("Customer tier", "string", "dimension", "nominal"),
    "recent_period": ("Recent period", "string", "dimension", "nominal"),
    "customer_id": ("Customer ID", "string", "dimension", "nominal"),
    "priority_rank": ("Priority rank", "integer", "measure", "quantitative"),
    "resolution_hours": ("Resolution hours", "real", "measure", "quantitative"),
    "target_resolution_hours": ("Target hours", "real", "measure", "quantitative"),
    "compliance_goal": ("SLA goal", "real", "measure", "quantitative"),
    "assigned_workload": ("Planned tickets a month", "integer", "measure", "quantitative"),
    "is_open": ("Open ticket", "integer", "measure", "quantitative"),
    "csat_score": ("CSAT", "integer", "measure", "quantitative"),
}
# name: (caption, type, role, viz type, formula, number format)
CALCS = {
    "calc_sla": ("SLA compliance", "real", "measure", "quantitative",
                 "SUM(IF [sla_status] = 'Met' THEN 1 ELSE 0 END) / SUM(IF [sla_status] <> 'Pending' THEN 1 ELSE 0 END)", "p0%"),
    "calc_tickets": ("Tickets", "integer", "measure", "quantitative", "COUNT([ticket_id])", "n#,##0;-#,##0"),
    "calc_load": ("Load against plan", "real", "measure", "quantitative",
                  "COUNT([ticket_id]) / (MAX([assigned_workload]) * COUNTD(DATETRUNC('month', [created_at])))", "p0%"),
    "calc_late": ("Open and past target", "integer", "measure", "quantitative",
                  "SUM(IF [is_open] = 1 AND [sla_status] = 'Breached' THEN 1 ELSE 0 END)", "n#,##0;-#,##0"),
    "calc_team": ("Team group", "string", "dimension", "nominal",
                  "IF [department] = 'CRM & Integrations' THEN 'CRM & Integrations' ELSE 'All other teams' END", None),
}
FILTERS = ["department", "priority", "industry", "customer_tier"]


def uid(name):
    return "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, "veltrona/" + name)).upper() + "}"


def ref(inst):
    return f"[{DS}].[{inst}]"


def column(name):
    if name in CALCS:
        cap, t, role, viz, formula, fmt = CALCS[name]
        f = f" default-format={qa(fmt)}" if fmt else ""
        return (f"<column caption={qa(cap)} datatype='{t}'{f} name='[{name}]' role='{role}' type='{viz}'>"
                f"<calculation class='tableau' formula={qa(formula)}/></column>")
    cap, t, role, viz = COLS[name]
    f = " default-format='p0%'" if name == "compliance_goal" else ""
    return f"<column caption={qa(cap)} datatype='{t}'{f} name='[{name}]' role='{role}' type='{viz}'/>"


DERIV = {"none": "None", "sum": "Sum", "avg": "Avg", "usr": "User", "tmn": "Month-Trunc"}


def instance(inst):
    d, name, k = inst.split(":")
    kind = {"nk": "nominal", "ok": "ordinal", "qk": "quantitative"}[k]
    return f"<column-instance column='[{name}]' derivation='{DERIV[d]}' name='[{inst}]' pivot='key' type='{kind}'/>"


def uses(formula):
    return [c for c in list(COLS) if f"[{c}]" in formula]


def sheet(name, title, mark, rows="", cols="", enc=(), sort="", extra_filter="", style="", refline="",
          pane_style="", used=(), labels=False):
    """One worksheet. `used` lists every column instance on it; the filters are added to all sheets."""
    insts = list(dict.fromkeys([*used, *[f"none:{f}:nk" for f in FILTERS]]))
    base = []
    for i in insts:
        n = i.split(":")[1]
        base += [n] + (uses(CALCS[n][4]) if n in CALCS else [])
    deps = "".join(column(c) for c in sorted(set(base))) + "".join(instance(i) for i in sorted(insts))
    flt = "".join(f"<filter class='categorical' column={qa(ref(f'none:{f}:nk'))} filter-group='{g}'>"
                  f"<groupfilter function='level-members' level='[none:{f}:nk]'/></filter>" for g, f in enumerate(FILTERS, 2))
    sliced = [f"none:{f}:nk" for f in FILTERS]
    if extra_filter:
        f, v = extra_filter
        flt += (f"<filter class='categorical' column={qa(ref(f'none:{f}:nk'))}>"
                f"<groupfilter function='member' level='[none:{f}:nk]' member={qa(chr(34) + v + chr(34))}/></filter>")
        sliced.append(f"none:{f}:nk")
    slices = "".join(f"<column>{ref(i)}</column>" for i in sliced)
    encx = "".join(f"<{k} column={qa(ref(i))}/>" for k, i in enc)
    encx = f"<encodings>{encx}</encodings>" if encx else ""
    lab = ("<style-rule element='mark'><format attr='mark-labels-show' value='true'/>"
           "<format attr='mark-labels-cull' value='true'/></style-rule>") if labels else ""
    ps = f"<style>{lab}{pane_style}</style>" if lab or pane_style else ""
    return f"""<worksheet name={qa(name)}>
<layout-options><title><formatted-text><run bold='true' fontcolor='{NAVY}' fontsize='11'>{escape(title)}</run></formatted-text></title></layout-options>
<table><view><datasources><datasource caption='Support tickets' name='{DS}'/></datasources>
<datasource-dependencies datasource='{DS}'>{deps}</datasource-dependencies>
{flt}{sort}<slices>{slices}</slices><aggregation value='true'/></view>
<style>{style}</style>
<panes><pane selection-relaxation-option='selection-relaxation-allow'><view><breakdown value='auto'/></view><mark class='{mark}'/>{encx}{refline}{ps}</pane></panes>
<rows>{rows}</rows><cols>{cols}</cols></table>
<simple-id uuid='{uid("ws/" + name)}'/></worksheet>"""


def kpi(name, inst):
    big = "<style-rule element='cell'><format attr='font-size' value='26'/><format attr='font-weight' value='bold'/>" \
          f"<format attr='color' value='{NAVY}'/><format attr='text-align' value='center'/></style-rule>"
    return sheet(name, name, "Text", enc=[("text", inst)], used=[inst], style=big)


def constant_line(axis, value, label):
    return (f"<reference-line axis-column={qa(ref(axis))} enable-instant-analytics='true' formula='constant' id='refline0' "
            f"label={qa(label)} label-type='custom' scope='per-table' value='{value}' value-column={qa(ref(axis))} z-order='1'/>")


def color_map(inst, pairs):
    m = "".join(f"<map to='{c}'><bucket>{escape(chr(34) + v + chr(34))}</bucket></map>" for v, c in pairs)
    return f"<style-rule element='mark'><encoding attr='color' field={qa('[' + inst + ']')} type='palette'>{m}</encoding></style-rule>"


def sort_by(col, using, direction):
    return f"<computed-sort column={qa(ref(col))} direction='{direction}' using={qa(ref(using))}/>"


def worksheets():
    sla, team = "usr:calc_sla:qk", "none:calc_team:nk"
    by_rank = sort_by("none:priority:nk", "avg:priority_rank:qk", "ASC")
    return [
        kpi("Tickets", "usr:calc_tickets:qk"), kpi("SLA compliance", sla),
        kpi("Open tickets", "sum:is_open:qk"), kpi("Open and past target", "usr:calc_late:qk"),
        sheet("SLA trend", "SLA compliance by month: CRM & Integrations against all other teams", "Line",
              rows=ref(sla), cols=ref("tmn:created_at:qk"), enc=[("color", team)], used=[sla, team, "tmn:created_at:qk"]),
        sheet("SLA by priority", "SLA compliance by priority (line = goal)", "Bar",
              rows=ref("none:priority:nk"), cols=ref(sla), enc=[("lod", "avg:compliance_goal:qk")],
              used=[sla, "none:priority:nk", "avg:priority_rank:qk", "avg:compliance_goal:qk"], sort=by_rank, labels=True,
              refline=(f"<reference-line axis-column={qa(ref(sla))} enable-instant-analytics='true' formula='average' id='refline0' "
                       f"label-type='none' scope='per-cell' value-column={qa(ref('avg:compliance_goal:qk'))} z-order='1'/>")),
        sheet("Department by priority", "Where SLAs are missed", "Square",
              rows=ref("none:department:nk"), cols=ref("none:priority:nk"), enc=[("color", sla), ("text", sla)],
              used=[sla, "none:priority:nk", "none:department:nk", "avg:priority_rank:qk"], sort=by_rank, labels=True),
        sheet("Agent load", "Agent load, last 3 months (100% = planned workload)", "Bar",
              rows=ref("none:agent_name:nk"), cols=ref("usr:calc_load:qk"), enc=[("color", team), ("tooltip", sla)],
              used=["usr:calc_load:qk", "none:agent_name:nk", team, sla, "none:recent_period:nk"],
              sort=sort_by("none:agent_name:nk", "usr:calc_load:qk", "DESC"),
              extra_filter=("recent_period", "Last 3 months"), refline=constant_line("usr:calc_load:qk", "1.0", "Plan")),
        sheet("Open backlog", "Open tickets by department", "Bar",
              rows=ref("none:department:nk"), cols=ref("sum:is_open:qk"), enc=[("color", "none:sla_status:nk")],
              used=["sum:is_open:qk", "none:department:nk", "none:sla_status:nk"],
              sort=sort_by("none:department:nk", "sum:is_open:qk", "DESC")),
    ]


def dashboard(names):
    W, H, n = 1300, 900, [2]
    X, Y = lambda v: round(v * 100000 / W), lambda v: round(v * 100000 / H)

    def zone(x, y, w, h, attrs, inner=""):
        n[0] += 1
        return f"<zone h='{Y(h)}' id='{n[0]}' w='{X(w)}' x='{X(x)}' y='{Y(y)}' {attrs}>{inner}</zone>"
    pad = "<zone-style><format attr='margin' value='6'/></zone-style>"
    z = [zone(0, 0, 1300, 60, "type-v2='text'",
              f"<formatted-text><run bold='true' fontcolor='{NAVY}' fontsize='18'>Veltrona Digital: support operations</run>"
              "<run fontcolor='#5f6b7a' fontsize='10'>   Fictional company, synthetic data</run></formatted-text>")]
    z += [zone(i * 270, 60, 270, 110, f"name={qa(k)}", pad) for i, k in enumerate(names[:4])]
    z += [zone(0, 170, 700, 330, f"name={qa('SLA trend')}", pad), zone(700, 170, 380, 330, f"name={qa('SLA by priority')}", pad),
          zone(0, 500, 540, 220, f"name={qa('Department by priority')}", pad), zone(0, 720, 540, 180, f"name={qa('Open backlog')}", pad),
          zone(540, 500, 540, 400, f"name={qa('Agent load')}", pad)]
    z += [zone(1090, 70 + i * 130, 200, 120, f"mode='checkdropdown' name={qa('SLA trend')} param={qa(ref(f'none:{f}:nk'))} type-v2='filter'")
          for i, f in enumerate(FILTERS)]
    z += [zone(1090, 600, 200, 90, f"name={qa('SLA trend')} param={qa(ref('none:calc_team:nk'))} type-v2='color'"),
          zone(1090, 700, 200, 110, f"name={qa('Open backlog')} param={qa(ref('none:sla_status:nk'))} type-v2='color'")]
    deps = "".join(column(c) for c in sorted([*FILTERS, "calc_team", "sla_status"])) + \
           "".join(instance(f"none:{f}:nk") for f in sorted([*FILTERS, "calc_team", "sla_status"]))
    return f"""<dashboard name='Support operations'><style/>
<size maxheight='{H}' maxwidth='{W}' minheight='{H}' minwidth='{W}' sizing-mode='fixed'/>
<datasources><datasource caption='Support tickets' name='{DS}'/></datasources>
<datasource-dependencies datasource='{DS}'>{deps}</datasource-dependencies>
<zones><zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>{''.join(z)}</zone></zones>
<simple-id uuid='{uid("db")}'/></dashboard>"""


def workbook(columns):
    phys = "".join(f"<column datatype='{COLS[c][1]}' name='{c}' ordinal='{i}'/>" for i, c in enumerate(columns))
    palette = color_map("none:calc_team:nk", [("CRM & Integrations", BLUE), ("All other teams", GREY)]) + \
        color_map("none:sla_status:nk", [("Breached", RED), ("Pending", GREY), ("Met", BLUE)])
    names = ["Tickets", "SLA compliance", "Open tickets", "Open and past target", "SLA trend", "SLA by priority",
             "Department by priority", "Agent load", "Open backlog"]
    cards = ("<cards><edge name='left'><strip size='160'><card type='pages'/><card type='filters'/><card type='marks'/></strip></edge>"
             "<edge name='top'><strip size='2147483647'><card type='columns'/></strip><strip size='2147483647'><card type='rows'/></strip>"
             "<strip size='31'><card type='title'/></strip></edge></cards>")
    win = f"<window class='dashboard' maximized='true' name='Support operations'><viewpoints>" + "".join(
        f"<viewpoint name={qa(k)}><zoom type='entire-view'/></viewpoint>" for k in names) + \
        f"</viewpoints><active id='-1'/><simple-id uuid='{uid('win/db')}'/></window>"
    win += "".join(f"<window class='worksheet' name={qa(k)}>{cards}<simple-id uuid='{uid('win/' + k)}'/></window>" for k in names)
    return f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2026.1.0 (20261.26.0101.0000)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
<preferences/>
<datasources><datasource caption='Support tickets' inline='true' name='{DS}' version='18.1'>
<connection class='federated'><named-connections><named-connection caption='ticket_facts' name='textscan.crm'>
<connection class='textscan' directory='Data/crm' filename='ticket_facts.csv' password='' server=''/></named-connection></named-connections>
<relation connection='textscan.crm' name='ticket_facts.csv' table='[ticket_facts#csv]' type='table'>
<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>{phys}</columns></relation></connection>
<aliases enabled='yes'/>
{''.join(column(c) for c in [*columns, *CALCS])}
{instance('none:calc_team:nk')}{instance('none:sla_status:nk')}
<layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true'/>
<style>{palette}</style>
</datasource></datasources>
<worksheets>{''.join(worksheets())}</worksheets>
<dashboards>{dashboard(names)}</dashboards>
<windows source-height='30'>{win}</windows>
</workbook>"""


def build(con, out_dir=ROOT / "tableau"):
    out_dir.mkdir(exist_ok=True)
    df = pd.read_sql(f"""SELECT {', '.join(c for c in COLS if c != 'recent_period')},
        CASE WHEN created_month >= (SELECT strftime('%Y-%m', as_of, 'start of month', '-2 months') FROM snapshot)
             THEN 'Last 3 months' ELSE 'Earlier' END AS recent_period
        FROM v_ticket_facts ORDER BY ticket_id""", con)[list(COLS)]
    df["csat_score"] = df.csat_score.astype("Int64")
    df["created_at"] += ":00"
    csv, twb = out_dir / "ticket_facts.csv", workbook(list(COLS))
    df.to_csv(csv, index=False)
    path = out_dir / "support_operations.twbx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("support_operations.twb", twb)
        z.write(csv, "Data/crm/ticket_facts.csv")
    return path
