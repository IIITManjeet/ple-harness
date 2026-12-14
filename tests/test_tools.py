"""Offline regression tests for the harness's own tools (no model, no task container).

Each test pins a behaviour that once broke or that a run depends on. Run before every batch:
  uv run --no-project --with pytest --with pillow --with numpy --with scipy \
    --with-requirements requirements.txt pytest -q tests
"""
import asyncio
import io
import os
import re
import string
import subprocess
import sys
import zipfile

import numpy as np
import pytest
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
sys.path.insert(0, SRC)
os.environ.setdefault("MODEL", "gpt-oss-120b")
import harness as serve  # noqa: E402
import symbols  # noqa: E402


# ---------- symbols.py: counting drawing symbols ----------

def symbol_patch():
  """A receptacle-like symbol (a circle with a bar under it) on a 44x44 white patch."""
  im = Image.new("L", (44, 44), 255)
  d = ImageDraw.Draw(im)
  d.ellipse((8, 4, 32, 28), outline=0, width=3)
  d.rectangle((4, 34, 36, 38), fill=0)
  return np.asarray(im)


@pytest.fixture
def plan(tmp_path):
  im = Image.new("L", (1200, 800), 255)
  patch = symbol_patch()
  im.paste(Image.fromarray(patch), (32, 32))  # the "legend" copy
  # plan copies, rotated as drawings do (k quarter-turns counter-clockwise)
  places = [(300, 100, 0), (600, 100, 0), (300, 400, 1), (600, 400, 2), (900, 600, 3)]
  for x, y, k in places:
    im.paste(Image.fromarray(np.ascontiguousarray(np.rot90(patch, k))), (x, y))
  ImageDraw.Draw(im).rectangle((150, 700, 1100, 702), fill=0)  # a wall line, not a symbol
  p = tmp_path / "plan.png"
  im.save(p)
  return p, 1 + len(places)


def run_symbols(*args):
  r = subprocess.run([sys.executable, os.path.join(SRC, "symbols.py"), *map(str, args)],
                     capture_output=True, text=True, timeout=120)
  return r.returncode, r.stdout + r.stderr


def test_symbols_counts_all_rotations(plan, tmp_path):
  p, n = plan
  t = tmp_path / "sym.png"
  assert run_symbols("crop", p, "30,30,80,80", t)[0] == 0
  code, out = run_symbols("count", t, p, "0.8")
  assert code == 0, out
  assert re.search(r"^(\d+) matches", out, re.M).group(1) == str(n), out


def test_symbols_no_rotate_finds_only_upright(plan, tmp_path):
  p, _ = plan
  t = tmp_path / "sym.png"
  run_symbols("crop", p, "30,30,80,80", t)
  code, out = run_symbols("count", t, p, "0.8", "--no-rotate")
  assert code == 0 and out.startswith("3 matches"), out


def test_symbols_big_template_does_not_crash_or_match_paper(plan, tmp_path):
  # regression: bytes(t.shape) crashed for sizes > 255; blank paper gave hundreds of matches
  p, _ = plan
  t = tmp_path / "big.png"
  run_symbols("crop", p, "20,20,320,200", t)
  code, out = run_symbols("count", t, p, "0.8")
  assert code == 0, out
  # a few real near-matches are fine; hundreds (matching blank paper) are not
  assert int(re.search(r"^(\d+) matches", out, re.M).group(1)) <= 5, out
  assert "too big for one symbol" in out


def test_symbols_warns_on_oversized_template(tmp_path):
  im = Image.new("L", (900, 600), 255)
  d = ImageDraw.Draw(im)
  d.rectangle((50, 50, 400, 300), outline=0, width=4)
  p = tmp_path / "p.png"
  im.save(p)
  t = tmp_path / "t.png"
  run_symbols("crop", p, "40,40,410,310", t)
  assert "too big for one symbol" in run_symbols("count", t, p)[1]


def test_symbols_ascii_runs(plan):
  code, out = run_symbols("ascii", plan[0], "0,0,600,400", "60")
  assert code == 0 and "#" in out


# ---------- VALIDATE_SCRIPT: the output check ----------

VALIDATE = re.search(r"VALIDATE_SCRIPT = r'''(.*?)'''",
                     open(os.path.join(SRC, "harness.py"), encoding="utf-8").read(), re.S).group(1)


def validate(folder):
  r = subprocess.run([sys.executable, "-c", VALIDATE, str(folder)], capture_output=True,
                     text=True, timeout=300)
  return [l for l in r.stdout.splitlines() if l.startswith("INVALID")]


@pytest.mark.parametrize("name,content,expect", [
    ("good.csv", "type_mark,description,quantity\nR1,Duplex,13\n", None),
    ("header_only.csv", "type_mark,description,quantity\n", "no data rows"),
    ("zeros.csv", "item,quantity\nA,0\nB,0\n", "is 0"),
    ("ragged.csv", "a,b\n1,2,3\n", "column counts"),
    ("memo.md", "Load: TBD\n", "placeholder"),
    ("ok.md", "All loads computed.\n", None),
    ("basis.md", "Design narrative goes here.\n", "placeholder"),
    ("bad.json", "{not json", "cannot be read"),
    ("broken.py", "def f(:\n", "does not compile"),
    ("undef.py", "import sys\nprint(totl)\n", "never defined"),
    ("good.py", "import sys\nx = 1\nprint(x, sys.argv)\n", None),
])
def test_validate_single_files(tmp_path, name, content, expect):
  (tmp_path / name).write_text(content, encoding="utf-8")
  found = validate(tmp_path)
  if expect is None:
    assert found == [], found
  else:
    assert len(found) == 1 and expect in found[0], found


def test_validate_checks_zip_members(tmp_path):
  with zipfile.ZipFile(tmp_path / "submission.zip", "w") as z:
    z.writestr("takeoff.csv", "type_mark,description,quantity\n")
    z.writestr("basis.md", "Prices to be determined.\n")
    z.writestr("run.py", "print(y)\n")
  found = "\n".join(validate(tmp_path))
  assert "takeoff.csv: has a header row but no data rows" in found
  assert "basis.md: contains placeholder" in found
  assert "run.py: uses names that are never defined" in found


def test_validate_flags_stale_zip(tmp_path):
  # the zip was built, then takeoff.csv was edited: the grader would read the old copy
  out, other = tmp_path / "output", tmp_path / "work_output"
  out.mkdir(); other.mkdir()
  rows = "type_mark,description,quantity\nR1,Duplex,13\n"
  with zipfile.ZipFile(out / "submission.zip", "w") as z:
    z.writestr("takeoff.csv", rows.replace("13", "12"))
    z.writestr("basis.md", "Counted per C1.\n")
  old = os.path.getmtime(out / "submission.zip") - 60
  os.utime(out / "submission.zip", (old, old))
  (out / "takeoff.csv").write_text(rows, encoding="utf-8")
  (other / "basis.md").write_text("Counted per C1 and C2.\n", encoding="utf-8")
  r = subprocess.run([sys.executable, "-c", VALIDATE, str(out), str(other)],
                     capture_output=True, text=True, timeout=300)
  found = [l for l in r.stdout.splitlines() if "out-of-date" in l]
  assert len(found) == 1 and "takeoff.csv (older than" in found[0] and "basis.md" in found[0]


def test_validate_fresh_zip_is_not_stale(tmp_path):
  # loose files identical to the members (line endings aside) are fine even if newer
  (tmp_path / "takeoff.csv").write_bytes(b"type_mark,quantity\r\nR1,13\r\n")
  with zipfile.ZipFile(tmp_path / "submission.zip", "w") as z:
    z.writestr("takeoff.csv", "type_mark,quantity\nR1,13\n")
  old = os.path.getmtime(tmp_path / "submission.zip") - 60
  os.utime(tmp_path / "submission.zip", (old, old))
  assert [l for l in validate(tmp_path) if "out-of-date" in l] == []


def test_validate_scope_aware_names(tmp_path):
  # names bound by args, comprehensions, except, global and nested defs are not flagged
  (tmp_path / "s.py").write_text(
      "import math\nG = 1\n"
      "def f(a, *b, k=2, **kw):\n"
      "    try:\n        r = [i * a for i in b]\n"
      "    except ValueError as e:\n        r = str(e)\n"
      "    def g():\n        nonlocal r\n        return r, G, k, kw, math.pi\n"
      "    return g()\n"
      "class C:\n    z = 3\n    def m(self):\n        return self.z\n",
      encoding="utf-8")
  assert validate(tmp_path) == []


def test_validate_runs_ifc_script(tmp_path):
  # a deliverable script that writes an IFC is run; a crash is reported with its error
  pytest.importorskip("ifcopenshell")
  out = tmp_path / "output"
  out.mkdir()
  (out / "solution.py").write_text(
      "import sys, ifcopenshell\nraise RuntimeError('boom ' + sys.argv[1][:0])\n", encoding="utf-8")
  found = validate(out)
  assert found and "fails when run" in found[0] and "boom" in found[0]


def test_validate_runs_ifc_script_from_an_empty_folder(tmp_path):
  # inputs read by relative path exist next to the task, not where the grader runs the copy
  pytest.importorskip("ifcopenshell")
  (tmp_path / "input").mkdir()
  (tmp_path / "input" / "tags.txt").write_text("RACK-A01")
  out = tmp_path / "output"
  out.mkdir()
  (out / "solution.py").write_text(
      "import os, sys, ifcopenshell\nprint(os.listdir('input'), sys.argv[1])\n", encoding="utf-8")
  found = validate(out)
  assert found and "empty temporary folder" in found[0] and "relative path" in found[0], found


HAND_IFC = """ISO-10303-21;
HEADER;
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCPROJECT('0YvctVUKr0kugbFTf53O9L',$,'p',$,$,$,$,$,$);
#5=IFCCARTESIANPOINT((0.,0.,0.));
#6=IFCAXIS2PLACEMENT3D(#5,$,$);
#7=IFCLOCALPLACEMENT($,#6);
#8=IFCEXTRUDEDAREASOLID($,#6,$,0);
#9=IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#8));
#10=IFCPRODUCTDEFINITIONSHAPE($,$,(#9));
#11=IFCBUILDING('DH_P1',$,'DH P1 #3',$,$,#10,$,$,$,$,$,$);
#12=IFCSITE('2YvctVUKr0kugbFTf53O9L',$,'s',$,$,##7,$,$,$,$,$,$,$,$);
ENDSEC;
END-ISO-10303-21;
"""


def validate_without_ifcopenshell(folder):
  code = "import sys\nsys.modules['ifcopenshell'] = None\n" + VALIDATE
  r = subprocess.run([sys.executable, "-c", code, str(folder)], capture_output=True,
                     text=True, timeout=300)
  return [l for l in r.stdout.splitlines() if l.startswith("INVALID")]


def test_validate_checks_ifc_text_without_ifcopenshell(tmp_path):
  # task images may lack ifcopenshell: hand-written STEP is still checked
  (tmp_path / "model.ifc").write_text(HAND_IFC, encoding="utf-8")
  found = validate_without_ifcopenshell(tmp_path)
  assert len(found) == 1, found
  msg = found[0]
  assert "`##n`" in msg and "attributes are shifted" in msg and "no profile" in msg
  # GUID and attribute-count notes come after the problems that break the model
  if "GlobalId" in msg:
    assert msg.index("attributes are shifted") < msg.index("GlobalId")
  assert "#3" not in msg.split("do not exist")[-1][:20]  # '#3' inside a name is not a reference


def test_validate_ifc_text_passes_a_valid_model(tmp_path):
  pytest.importorskip("ifcopenshell.api")
  _ifc_with_wall(False).write(str(tmp_path / "model.ifc"))
  assert validate_without_ifcopenshell(tmp_path) == []


def _ifc_with_wall(degenerate):
  import ifcopenshell.api.context
  import ifcopenshell.api.geometry
  import ifcopenshell.api.project
  import ifcopenshell.api.root
  import ifcopenshell.api.unit
  m =ifcopenshell.api.project.create_file()
  ifcopenshell.api.root.create_entity(m, ifc_class="IfcProject", name="p")
  ifcopenshell.api.unit.assign_unit(m)
  model = ifcopenshell.api.context.add_context(m, context_type="Model")
  body = ifcopenshell.api.context.add_context(
      m, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model)
  wall = ifcopenshell.api.root.create_entity(m, ifc_class="IfcWall", name="W1")
  if degenerate:
    # a closed curve whose points all coincide: schema-valid, but no solid can be built
    pts = m.createIfcCartesianPointList2D(((1.0, 1.0), (1.0, 1.0), (1.0, 1.0)))
    curve = m.createIfcIndexedPolyCurve(pts, None, False)
    prof = m.createIfcArbitraryClosedProfileDef("AREA", None, curve)
    solid = m.createIfcExtrudedAreaSolid(
        prof, None, m.createIfcDirection((0.0, 0.0, 1.0)), 3.0)
    rep = m.createIfcShapeRepresentation(body, "Body", "SweptSolid", [solid])
  else:
    rep = ifcopenshell.api.geometry.add_wall_representation(
        m, context=body, length=5.0, height=3.0, thickness=0.2)
  ifcopenshell.api.geometry.assign_representation(m, product=wall, representation=rep)
  return m


def test_validate_explains_spatial_tree_errors(tmp_path):
  # the project aggregating itself breaks two EXPRESS rules; the report says how to fix it
  pytest.importorskip("ifcopenshell.geom")
  import ifcopenshell.guid
  m = _ifc_with_wall(False)
  proj = m.by_type("IfcProject")[0]
  m.createIfcRelAggregates(ifcopenshell.guid.new(), None, None, None, proj, [proj])
  m.write(str(tmp_path / "model.ifc"))
  found = [l for l in validate(tmp_path) if "schema/EXPRESS" in l]
  assert found, validate(tmp_path)
  assert "How to fix" in found[0] and "self-aggregation" in found[0]
  assert "IfcProject is the root" in found[0]


@pytest.mark.parametrize("degenerate", [False, True])
def test_validate_builds_ifc_geometry(tmp_path, degenerate):
  # schema-valid IFC whose Body cannot be built is reported; a normal wall is not
  pytest.importorskip("ifcopenshell.geom")
  _ifc_with_wall(degenerate).write(str(tmp_path / "model.ifc"))
  found = [l for l in validate(tmp_path) if "cannot be built" in l]
  if degenerate:
    assert found and "IfcWall 'W1'" in found[0], validate(tmp_path)
  else:
    assert found == [], found


# ---------- read_file on images, stall steps, prompts ----------

class FakeSession:
  workdir = "/"

  async def exec(self, command, timeout_sec=60, **_):
    r = subprocess.run(["bash", "-c", command], capture_output=True, text=True,
                       timeout=timeout_sec)
    return {"exit_code": r.returncode, "output": r.stdout + r.stderr}

  async def read_file(self, path):
    return open(path, "rb").read()

  async def write_file(self, path, data, append=False):
    with open(path, "a" if append else "w") as f:
      f.write(data)
    return len(data)

  def time_left(self):
    return 3000.0


def bare_agent():
  a = serve.Agent.__new__(serve.Agent)
  a.session = FakeSession()
  a.ocr_cache, a.symbols_installed, a.images_read = {}, False, []
  return a


def test_stall_step_names_the_drawings():
  a = bare_agent()
  a.symbols_installed = True
  a.images_read = ["/d/E-201_plan.png", "/d/E-001_symbol_legend.png"]
  s1 = a.stall_step(1)
  assert "E-001_symbol_legend.png" in s1 and "E-201_plan.png" in s1 and "count" in s1
  assert a.stall_step(3) == serve.STALL_STEPS[0]  # then the general steps


def test_stall_step_without_images_is_general():
  assert bare_agent().stall_step(2) == serve.STALL_STEPS[1]


@pytest.mark.skipif(sys.platform == "win32", reason="the fake session runs bash")
def test_read_file_on_image_describes_and_installs_tool(plan, tmp_path):
  a = bare_agent()
  a.path = lambda p: p
  out = asyncio.run(a.read_file(str(plan[0])))
  assert "raster image 1200x800" in out
  assert serve.SYMBOLS_PATH in out and a.symbols_installed
  assert str(plan[0]) in a.images_read


def test_system_prompt_formats():
  keys = {f[1] for f in string.Formatter().parse(serve.SYSTEM) if f[1]}
  assert keys <= {"workdir", "mcp", "minutes"}
  serve.SYSTEM.format(workdir="/w", mcp="", minutes=45)


def test_no_control_characters_in_serve():
  # regression: a heredoc once turned \b in a regex into a backspace character
  src = open(os.path.join(SRC, "harness.py"), encoding="utf-8").read()
  assert "\x08" not in src


# ---------- independent check (fresh-context verifier) ----------

def checker_agent(reply_text=None, files="=== /w/output/memo.md\nSettlement 18 mm.", fail=False):
  a = bare_agent()
  a.session.instruction = "Write output/memo.md with the settlement and the allowable limit."
  a.finish_margin = 60
  seen = {}

  async def stream(messages, tool_choice=None, reserve=None, head=None):
    seen["messages"], seen["tool_choice"] = messages, tool_choice
    seen["calls"] = seen.get("calls", 0) + 1
    if fail:
      raise RuntimeError("endpoint down")
    r = serve.Reply()
    r.text = reply_text
    return r

  async def report(reply):
    seen["reported"] = True

  async def deliverable_texts(limit_chars=0):
    return files

  async def log(msg):
    seen.setdefault("log", []).append(msg)

  a.ask_checker, a.report, a.deliverable_texts = stream, report, deliverable_texts
  a.session.log = log
  return a, seen


def test_independent_check_returns_failures_only():
  a, seen = checker_agent(
      "1. checks\nPASS: memo exists - /w/output/memo.md\n"
      "FAIL: allowable limit stated - the memo gives no limit\n"
      "- FAIL: units on every value - '18' lacks units in table 2\n"
      "PASS: settlement value - 18 mm")
  failures = asyncio.run(a.independent_check())
  assert failures == ["allowable limit stated - the memo gives no limit",
                      "units on every value - '18' lacks units in table 2"]
  # the checker sees only the task and the files, never the agent's conversation
  user = seen["messages"][1]["content"]
  assert "Write output/memo.md" in user and "Settlement 18 mm." in user
  assert seen.get("reported") and seen["calls"] == 1


def test_independent_check_all_pass():
  a, _ = checker_agent("PASS: memo exists - ok\nPASS: limit - 25 mm stated")
  assert asyncio.run(a.independent_check()) == []


def test_independent_check_no_files_asks_for_deliverables():
  a, _ = checker_agent("PASS: x", files="")
  assert "No output files" in asyncio.run(a.independent_check())[0]


def test_independent_check_never_breaks_the_run():
  a, seen = checker_agent(fail=True)
  assert asyncio.run(a.independent_check()) == []
  assert "failed to run" in seen["log"][0]


def test_check_prompts_format():
  serve.CHECK_FEEDBACK.format(minutes=20, passed=1, total=2, failures="- a")
  assert "{" not in serve.CHECK_SYSTEM


@pytest.mark.skipif(sys.platform == "win32", reason="the fake session runs bash")
def test_deliverable_texts_only_new_files(tmp_path, monkeypatch):
  import time as _time
  marker = tmp_path / "start_marker"
  monkeypatch.setattr(serve, "START_MARKER", str(marker))
  (tmp_path / "given.txt").write_text("project brief")  # a task input: older than the marker
  _time.sleep(1.1)
  marker.write_text("")
  _time.sleep(1.1)
  out = tmp_path / "output"
  out.mkdir()
  (out / "memo.md").write_text("Allowable settlement 25 mm.")
  (out / "calc.py").write_text("print(25)")
  a = bare_agent()
  a.path = lambda p: p
  a.session.workdir = str(tmp_path)
  a.session.instruction = f"Write `{out}/memo.md`."
  text = asyncio.run(a.deliverable_texts())
  assert "Allowable settlement 25 mm." in text and "given.txt" not in text
  assert text.index("memo.md") < text.index("calc.py")  # documents before scripts


def test_independent_check_reads_reasoning_and_tables():
  a, seen = checker_agent("")
  async def stream(messages):
    r = serve.Reply()
    r.text, r.reasoning = "", ("| 1 | PASS | memo exists |\n"
                                "| 2 | FAIL | allowable limit missing in section 3 |\n"
                                "**FAIL:** units missing on table 2")
    return r
  a.ask_checker = stream
  failures = asyncio.run(a.independent_check())
  assert failures == ["allowable limit missing in section 3", "units missing on table 2"]
  assert "1 pass, 2 fail" in seen["log"][-1]


def test_parse_checklist_real_table_format():
  # the shape gpt-oss actually produced on frame-extension-method (2026-12-11)
  text = """**Task-requirement checklist**

| # | Requirement (yes / no) | Evidence / comment |
|---|------------------------|--------------------|
| 1 | **output/submission.zip exists** | **FAIL** – No `submission.zip` file is listed. |
| 2 | `construction_sequence.csv` is present | **PASS** – File listed |
| 4 | Every activity represented | **PASS (tentative)** – a row per activity type |
| 6 | stability ratio column filled | **FAIL** | column `ratio` empty in 12 rows |
"""
  passed, failures = serve.parse_checklist(text)
  assert passed == 2
  assert failures == ["output/submission.zip exists - No submission.zip file is listed.",
                      "stability ratio column filled - column ratio empty in 12 rows"]


def test_parse_checklist_lines():
  passed, failures = serve.parse_checklist(
      "PASS: a - ok\n- FAIL: limit missing - memo\n3. **FAIL:** units - table 2\nNot a FAIL line here")
  assert passed == 1 and failures == ["limit missing - memo", "units - table 2"]


def test_deliverable_texts_marks_cut_files(monkeypatch):
  a = bare_agent()
  a.session.workdir = "/w"
  a.session.instruction = ""
  async def exec_(cmd, timeout_sec=60):
    return {"output": "/w/output/big.csv\n", "exit_code": 0}
  async def read_file(path):
    return "row\n" * 5000
  a.session.exec, a.read_file = exec_, read_file
  text = asyncio.run(a.deliverable_texts(limit_chars=3000))
  assert "more characters of this file not shown" in text and "do not FAIL" in text


def test_independent_check_retries_once_without_verdicts():
  a, seen = checker_agent("I will now check the files.")
  assert asyncio.run(a.independent_check()) == []
  assert seen["calls"] == 2


# ---------- zip contents, give-ups, checker feedback ----------

ZIP_TASK = """You are working in `/w`.
Write these five files, then zip them (no enclosing folder) to `output/submission.zip`:

| File | Content |
|---|---|
| `design_record.json` | the machine-readable design |
| `diaphragm_plan.dxf` | the plan drawings |
| `seismic_calculations.xlsx` | the calculation package |

Read `inputs/site.json` first.
"""


def test_zip_expectations_reads_the_file_table():
  assert serve.zip_expectations(ZIP_TASK) == {
      "output/submission.zip":
          ["design_record.json", "diaphragm_plan.dxf", "seismic_calculations.xlsx"]}
  assert serve.zip_expectations("Write `out/a.csv`.") == {}


@pytest.mark.skipif(sys.platform == "win32", reason="the fake session runs bash")
def test_zip_problems_names_missing_members(tmp_path):
  import zipfile
  (tmp_path / "output").mkdir()
  with zipfile.ZipFile(tmp_path / "output" / "submission.zip", "w") as z:
    z.writestr("design_record.json", "{}")
    z.writestr("seismic_calculations.xlsx", "x")
  a = bare_agent()
  a.session.workdir = str(tmp_path)
  a.session.instruction = ZIP_TASK
  out = asyncio.run(a.zip_problems())
  assert "INVALID" in out and "lacks diaphragm_plan.dxf" in out
  with zipfile.ZipFile(tmp_path / "output" / "submission.zip", "a") as z:
    z.writestr("diaphragm_plan.dxf", "0\nEOF\n")
  assert asyncio.run(a.zip_problems()) == ""


@pytest.mark.parametrize("text,give_up", [
    ("I cannot complete this task within the remaining time.", True),
    ("I'm unable to finish.I was not able to complete the task.", True),
    ("I can't complete this within the time.", True),
    ("**Final summary** - submission.zip holds the five files; V = 404 kips.", False),
    ("The checker could not open the DXF, so I rewrote it and verified it opens.", False),
])
def test_give_up_detection(text, give_up):
  assert bool(serve.GIVE_UP.search(text[:300])) == give_up


def test_final_text_keeps_the_last_real_summary():
  a = bare_agent()
  a.last_summary = "**Final summary** - five files in output/submission.zip ..."
  assert a.final_text("I cannot finish this task.") == a.last_summary
  assert a.final_text("Done: see files.") == "Done: see files."
  a.last_summary = ""
  assert a.final_text("I cannot finish this task.") == "I cannot finish this task."


def test_check_feedback_format():
  msg = serve.CHECK_FEEDBACK.format(minutes=20, passed=18, total=21, failures="- a\n- b")
  assert "18 of 21 checks pass" in msg and "- b" in msg


def test_stall_steps_hand_out_checker_items_one_at_a_time():
  a = bare_agent()
  a.check_todo = ["limit missing in memo section 3", "units missing in table 2"]
  s1, s2 = a.stall_step(1), a.stall_step(1)
  assert "limit missing in memo section 3" in s1 and "units missing in table 2" in s2
  assert a.check_todo == [] and a.stall_step(1) == serve.STALL_STEPS[0]


@pytest.mark.skipif(sys.platform == "win32", reason="the fake session runs bash")
def test_wrote_anything(tmp_path, monkeypatch):
  import time as _time
  marker = tmp_path / "marker"
  monkeypatch.setattr(serve, "START_MARKER", str(marker))
  work = tmp_path / "work"
  work.mkdir()
  (work / "brief.md").write_text("task input")
  a = bare_agent()
  a.session.workdir = str(work)
  a.session.instruction = "Save the files under `output/` in this workspace."
  assert asyncio.run(a.wrote_anything())  # no marker: never blocks the ending
  _time.sleep(1.1)
  marker.write_text("")
  _time.sleep(1.1)
  assert not asyncio.run(a.wrote_anything())
  (work / "output").mkdir()
  (work / "output" / "memo.md").write_text("answer")
  assert asyncio.run(a.wrote_anything())


@pytest.mark.skipif(sys.platform == "win32", reason="the fake session runs bash")
def test_written_output_folders(tmp_path, monkeypatch):
  # a deliverable folder the instruction never names (it is in a data file) is found
  import time as _time
  marker = tmp_path / "marker"
  monkeypatch.setattr(serve, "START_MARKER", str(marker))
  work = tmp_path / "work"
  (work / "inputs").mkdir(parents=True)
  (work / "inputs" / "site.json").write_text("{}")  # an input, older than the marker
  a = bare_agent()
  a.session.workdir = str(work)
  _time.sleep(1.1)
  marker.write_text("")
  _time.sleep(1.1)
  (work / "submission").mkdir()
  (work / "submission" / "model.ifc").write_text("ISO-10303-21;")
  (work / "notes.ifc").write_text("x")  # in the working directory itself: not added
  (work / "submission" / "draft.txt").write_text("x")
  assert asyncio.run(a.written_output_folders()) == {str(work / "submission")}
  a.session.workdir = "/"
  assert asyncio.run(a.written_output_folders()) == set()


def test_nothing_written_prompt_formats():
  assert "20 minutes" in serve.NOTHING_WRITTEN_PROMPT.format(minutes=20)
