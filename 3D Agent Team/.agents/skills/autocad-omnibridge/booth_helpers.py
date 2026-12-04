# Booth drawing helpers for AutoCAD through OmniBridge. Owner: Agent Upgrade.
# Load at the top of every cad_read / cad_modify script (each call starts fresh):
#
#   exec(open(r"C:\Users\YOUR-NAME\Desktop\agent-teams\3D Agent Team\.agents\skills\autocad-omnibridge\booth_helpers.py", encoding="utf-8").read())
#   B = make_booth(doc=doc, ms=ms, point=point, doubles=doubles, ints=ints, variants=variants)
#
# Then: B.setup() once per drawing; B.rect / B.line / B.circ / B.txt / B.mtxt / B.dim to draw;
# B.readback() to check; B.save(dwg_path) to save DWG + DXF. Never call command() for
# system variables: a prompt that waits for input hangs the whole call.

LAYERS = [  # name, colour, linetype (booth-spec skill layer list)
    ("BOOTH-SITE", 8, "Continuous"), ("BOOTH-WALL", 7, "Continuous"),
    ("BOOTH-FASCIA", 7, "Continuous"), ("BOOTH-FLOOR", 9, "Continuous"),
    ("BOOTH-COUNTER", 30, "Continuous"), ("BOOTH-FURNITURE", 3, "Continuous"),
    ("BOOTH-AV", 5, "Continuous"), ("BOOTH-LIGHT", 2, "Continuous"),
    ("BOOTH-GRAPHIC", 6, "DASHED"), ("BOOTH-DIM", 1, "Continuous"),
    ("BOOTH-TEXT", 7, "Continuous"), ("BOOTH-ELEV", 7, "Continuous"),
]
# Dimension settings set as system variables. DIMBLK is deliberately absent: SetVariable
# raises an error for it and command('_.DIMBLK ...') can hang. Arrowheads are set on each
# dimension in dim() instead (Arrowhead type 4 = architectural tick).
DIMVARS = [("DIMDEC", 0), ("DIMTXT", 70.0), ("DIMASZ", 50.0), ("DIMEXO", 20.0),
           ("DIMEXE", 30.0), ("DIMTAD", 1), ("DIMGAP", 20.0), ("DIMTIH", 0), ("DIMTOH", 0),
           ("DIMSCALE", 1.0), ("DIMLUNIT", 2), ("DIMZIN", 8), ("DIMTXSTY", "BOOTH"),
           ("DIMPOST", "")]
ARCH_TICK = 4


def make_booth(doc, ms, point, doubles, ints, variants):
    import math
    from types import SimpleNamespace
    state = {"tagged": 0, "warnings": []}

    def _try(label, fn):
        try:
            fn()
        except Exception as ex:  # record, do not stop the script
            state["warnings"].append("%s: %s" % (label, ex))

    def setup():
        """Units mm, BOOTH-* layers, BOOTH text style, BOOTH-MM dim style, BOOTH_ID xdata app."""
        _try("INSUNITS", lambda: doc.SetVariable("INSUNITS", 4))
        _try("DASHED", lambda: doc.Linetypes.Load("DASHED", "acadiso.lin"))
        for name, col, lt in LAYERS:
            lay = doc.Layers.Add(name)
            lay.color = col
            _try(name + " linetype", lambda: setattr(lay, "Linetype", lt))
        for k, v in [("LTSCALE", 20.0), ("LUNITS", 2), ("LUPREC", 0)]:
            _try(k, lambda: doc.SetVariable(k, v))
        ts = doc.TextStyles.Add("BOOTH")
        _try("font", lambda: ts.SetFont("Arial", False, False, 0, 34))
        doc.ActiveTextStyle = ts
        for k, v in DIMVARS:
            _try(k, lambda: doc.SetVariable(k, v))
        ds = doc.DimStyles.Add("BOOTH-MM")
        ds.CopyFrom(doc)
        doc.ActiveDimStyle = ds
        doc.RegisteredApplications.Add("BOOTH_ID")
        return {"layers": [doc.Layers.Item(i).Name for i in range(doc.Layers.Count)],
                "dimstyle": doc.ActiveDimStyle.Name, "warnings": list(state["warnings"])}

    def tag(e, eid, view="PLAN"):
        """Attach the spec element id (and view) as BOOTH_ID xdata."""
        e.SetXData(ints([1001, 1000, 1000]), variants(["BOOTH_ID", eid, view]))
        state["tagged"] += 1
        return e

    def _finish(e, layer, eid, view, lt):
        e.Layer = layer
        if lt:
            e.Linetype = lt
        if eid:
            tag(e, eid, view)
        return e

    def rect(x1, y1, x2, y2, layer, eid=None, view="PLAN", lt=None):
        p = ms.AddLightWeightPolyline(doubles([x1, y1, x2, y1, x2, y2, x1, y2]))
        p.Closed = True
        return _finish(p, layer, eid, view, lt)

    def poly(pts, layer, eid=None, view="PLAN", lt=None, closed=True):
        """pts: [(x, y), ...]"""
        p = ms.AddLightWeightPolyline(doubles([c for xy in pts for c in xy]))
        p.Closed = closed
        return _finish(p, layer, eid, view, lt)

    def line(x1, y1, x2, y2, layer, eid=None, view="PLAN", lt=None):
        return _finish(ms.AddLine(point(x1, y1), point(x2, y2)), layer, eid, view, lt)

    def circ(x, y, r, layer, eid=None, view="PLAN"):
        return _finish(ms.AddCircle(point(x, y), r), layer, eid, view, None)

    def txt(s, x, y, h=100, center=False):
        t = ms.AddText(s, point(x, y), h)
        t.Layer = "BOOTH-TEXT"
        t.StyleName = "BOOTH"
        if center:
            t.Alignment = 10  # middle centre
            t.TextAlignmentPoint = point(x, y)
        return t

    def mtxt(s, x, y, w, h=100):
        m = ms.AddMText(point(x, y), w, s)
        m.Layer = "BOOTH-TEXT"
        m.StyleName = "BOOTH"
        m.Height = h
        return m

    def dim(x1, y1, x2, y2, lx, ly, vert=False, ov=None):
        """Linear dimension; vert=True measures along y. Arrowheads set here, not via DIMBLK."""
        d = ms.AddDimRotated(point(x1, y1), point(x2, y2), point(lx, ly),
                             math.pi / 2 if vert else 0.0)
        d.Layer = "BOOTH-DIM"
        d.Arrowhead1Type = ARCH_TICK
        d.Arrowhead2Type = ARCH_TICK
        d.ArrowheadSize = 50
        if ov:
            d.TextOverride = ov
        return d

    def ids():
        """Map BOOTH_ID -> list of views, read from xdata of every entity."""
        found = {}
        for i in range(ms.Count):
            e = ms.Item(i)
            try:
                _, vals = e.GetXData("BOOTH_ID")
            except Exception:
                continue
            if vals and len(vals) >= 3:
                found.setdefault(vals[1], []).append(vals[2])
        return found

    def readback():
        """Text check: entity count per layer, tagged ids, extents, warnings."""
        per = {}
        for i in range(ms.Count):
            lay = ms.Item(i).Layer
            per[lay] = per.get(lay, 0) + 1
        out = {"count": ms.Count, "per_layer": per, "ids": sorted(ids()),
               "tagged_this_call": state["tagged"], "warnings": list(state["warnings"])}
        _try("extents", lambda: out.update(extmin=list(doc.GetVariable("EXTMIN"))[:2],
                                           extmax=list(doc.GetVariable("EXTMAX"))[:2]))
        return out

    def show():
        """Zoom to everything and redraw so Nina sees the result of this call live."""
        _try("zoom", lambda: doc.Application.ZoomExtents())
        _try("regen", lambda: doc.Regen(1))  # 1 = all viewports
        return True

    def save(dwg_path):
        """Save DWG, export DXF beside it, return to the DWG. Returns both paths and sizes."""
        import os
        dxf_path = os.path.splitext(dwg_path)[0] + ".dxf"
        doc.SaveAs(dwg_path)
        doc.SaveAs(dxf_path, 61)   # AutoCAD 2018 DXF
        doc.SaveAs(dwg_path, 60)   # back to the DWG master (AutoCAD 2018 DWG)
        out = {p: (os.path.getsize(p) if os.path.exists(p) else None)
               for p in (dwg_path, dxf_path)}
        out["current"] = doc.FullName
        return out

    return SimpleNamespace(setup=setup, tag=tag, rect=rect, poly=poly, line=line,
                           circ=circ, txt=txt, mtxt=mtxt, dim=dim, ids=ids,
                           readback=readback, show=show, save=save, state=state)
