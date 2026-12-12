# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tool-calling harness for any OpenAI-compatible model endpoint.

Connects to `MODEL_BASE_URL` using `MODEL_API_KEY` and `MODEL_NAME`. The model
works in the task container through four built-in tools (`bash`, `read_file`,
`write_file`, `edit_file`) plus the task's own MCP tools, and finishes when it
provides a complete answer without calling a tool. That answer becomes the final
message. Calls go to the Chat Completions API, or to the Responses API for
OpenAI's GPT-6 models (`RESPONSES_MODELS`).

Optional environment variables: `MAX_OUTPUT_TOKENS` (default `32000`),
`COMPACT_AT_TOKENS` (default `150000`), and `REASONING_EFFORT` (default `max`
for Claude, GLM, GPT-6 and DeepSeek-V4, `high` for other models).
"""

from __future__ import annotations

import asyncio
import json
import os
import posixpath
import re
import shlex
import sys
import time
import types
from typing import Any

import openai
import taskbridge

MODEL = os.environ.get("MODEL_NAME", "")
# The model's highest reasoning level: max for Claude, GLM, GPT-6 and
# DeepSeek-V4, high for the others (Gemini refuses max). REASONING_EFFORT
# overrides it.
MAX_EFFORT_MODELS = ("claude", "glm", "gpt-6", "deepseek-v4")
EFFORT = os.environ.get("REASONING_EFFORT") or (
    "max" if any(m in MODEL.lower() for m in MAX_EFFORT_MODELS) else "high"
)
# OpenAI's GPT-6 models only support function tools combined with
# reasoning_effort on the Responses API. Other models also switch to
# /v1/responses if /v1/chat/completions returns a 400 directing them there.
RESPONSES_MODELS = ("gpt-6",)
RESPONSES_ONLY = re.compile(
    r"/v1/responses|not supported.{0,80} in /v1/chat/completions"
)
# Claude reuses a cached prompt prefix only where a request marks one
# (marked()); other models cache on their own.
CACHE_MARK = "claude" in MODEL.lower()
COMPACT_AT_TOKENS = int(os.environ.get("COMPACT_AT_TOKENS", "150000"))
TOOL_RESULT_CHARS = 30_000
# MCP tools are offered as functions up to this many characters of JSON in all
DIRECT_MCP_CHARS = 40_000
# functions one request may offer (OpenAI's limit), the built-in four included
MAX_TOOLS = 128
KEEP_RECENT_RESULTS = 12
FINISH_MARGIN_SEC = 180
# times in a row the model is asked to redo a tool call it leaked into its
# text unreadably, before such a reply is taken as its answer
MAX_LEAK_RETRIES = 5
# deliverable files the instruction names ("write your deliverable to `...`"),
# checked before the agent may finish
DELIVERABLE = re.compile(r"deliverables?\b[^`\n]{0,40}`(/[^`\s]+)`", re.I)
# times the agent is sent back to work because a deliverable is missing
MAX_MISSING_NUDGES = 3
# Self-review: an agent that answers while more than REVIEW_WHILE_LEFT of its
# time remains is asked (up to MAX_REVIEWS times) to check its deliverables
# against the task and improve them before it may finish.
MAX_REVIEWS = int(os.environ.get("MAX_REVIEWS", "20"))
REVIEW_WHILE_LEFT = 0.35
REVIEW_PROMPT = """Before you finish (review {round} of {rounds}; about {minutes} minutes left), review your work like the engineer who has to check and sign it. This round's focus: {focus}
Then fix the calculation script, re-run it to rewrite the deliverables, and open them again to confirm. Use your tools now; answer with your final summary only when this review finds nothing left to improve."""
# One focus per review round, in order (the last repeats): a structured,
# multi-pass self-review instead of one generic "check your work".
REVIEW_FOCUS = (
    "FORMAT. Find every template, schema, example or format description the task provides (templates/, schemas, "
    "README files, the task text). For each deliverable, compare file names, sheet names, column headers (exact "
    "spelling and order), required fields, units and file types with it, item by item, and fix every difference. "
    "Check that every identifier you use as a key or label (tags, marks, IDs, grid and sheet numbers) appears "
    "verbatim in the project documents; replace any you made up. A file the grader cannot parse or match scores "
    "zero.",
    "SOURCES. List every number and choice in your deliverables. For each, name the governing document and clause it "
    "comes from. Replace every placeholder, assumption or value from a superseded, draft or other-project document "
    "with the governing value.",
    "CALCULATIONS. Re-derive the key results independently (a second method, a hand check, or the worked example a "
    "document gives), check units and load cases or scenarios, and check that every requirement or limit is met "
    "with the numbers you report.",
    "CONSTRAINTS AND REGISTER. List every requirement, limit and conflict the documents impose. Check each one is "
    "satisfied, and that any register, log or table the task asks for records each with its source, in the "
    "documented columns.",
    "COMPLETENESS AND COST. Re-read the task text line by line. Check every requested deliverable, section, item and "
    "value exists and is final; where the task asks for the lowest cost or an optimum, check whether a cheaper or "
    "better compliant option exists and use it.",
    "FRESH EYES. Read your deliverables as the reviewer receiving them: find the weakest part and improve it.",
)
# tool calls needed since the last review before another review is requested
MIN_WORK_FOR_REVIEW = 8
# tool calls needed since the last review before a final answer gets another
MIN_WORK_AFTER_ANSWER = 3
# turns in a row without a tool call, early in the run, before it ends
MAX_STALLS = 6
CONTINUE_PROMPT = """You still have about {minutes} minutes, so you are not finished: saying the work is done \
does not end the task while time remains. Take this concrete step now with your tools: {step} Then fix your script, \
re-run it and open the deliverables again."""
# concrete next steps for a model that keeps declaring itself done early, one per
# stall in order, so each stall prompt asks for a different checkable action
STALL_STEPS = (
    "write and run a script that loads your deliverables and checks every hard requirement and limit in the "
    "governing documents against the values in them, printing PASS or FAIL with the margin for each.",
    "list every identifier (tag, mark, ID) used in your deliverables and check each appears verbatim in the project "
    "drawings, schedules or lists; print any that do not.",
    "open the template or schema for each deliverable and diff its required fields, columns and sheets against your "
    "file; print every difference.",
    "find the document you have used least and read it fully for requirements, revisions or values you missed.",
    "recompute the main result a second, independent way and compare it with the value in your deliverable.",
    "search all documents for the words shall, must, maximum, minimum, not exceed and at least, and confirm your "
    "design meets each of those clauses.",
)
# document types read_file turns into text (see EXTRACT_SCRIPT)
EXTRACTED = frozenset({
    ".pdf", ".xlsx", ".xlsm", ".docx", ".pptx", ".dxf",
})
# raster images read_file reads with OCR (in the harness) and describes with
# EXTRACT_SCRIPT's describe_image (in the task container)
IMAGES = frozenset({".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp"})
# OCR text boxes returned per image read
OCR_MAX_LINES = 400


class _LazyOCR:
  """RapidOCR, loaded on first use; None-like (falsy) when not installed."""

  def __init__(self):
    self._engine = None
    self._failed = False

  def _load(self):
    if self._engine is None and not self._failed:
      try:
        from rapidocr_onnxruntime import RapidOCR  # pylint: disable=g-import-not-at-top
        self._engine = RapidOCR()
      except Exception:  # not installed or cannot load: OCR is skipped
        self._failed = True
    return self._engine

  def __bool__(self):
    return self._load() is not None

  def __call__(self, data):
    return self._load()(data)


OCR_ENGINE = _LazyOCR()

# Independent check: when the agent says it is done with time left, a separate
# model call that sees only the task and the delivered files (not the agent's
# conversation) tests them against the task's requirements; failures go back to
# the agent as its next step. Checks per run:
MAX_CHECKS = int(os.environ.get("MAX_CHECKS", "3"))
START_MARKER = "/tmp/.ple_task_start"  # files newer than this are the agent's work
CHECK_MAX_FILES = 12
CHECK_DELIVERABLE_CHARS = 60000  # deliverable text shown to the checker, in all
CHECK_TASK_CHARS = 30000  # task text shown to the checker
CHECK_MAX_FAILURES = 12
CHECK_MAX_TOKENS = 16000  # the checklist and its reasoning
CHECK_TIMEOUT_SEC = 600
CHECK_SYSTEM = """You are an independent checking engineer. You see a task that was given to \
another engineer and the files they delivered. You do not see their reasoning, and their own \
claims of completeness do not count: judge only what is in the files.

1. List the task's requirements as 8 to 20 yes/no checks. Cover every named deliverable file \
and format, every required section or column, every quantity or result the task asks for (with \
units), every identifier, standard or document the task says to use, and every limit or \
criterion the result must meet.
2. For each check write one line: `PASS: <check> - <evidence: file and a short quote or value>` \
or `FAIL: <check> - <what is missing or wrong, and where>`. Missing evidence is a FAIL. A \
placeholder, an unsupported number or a result without its calculation is a FAIL.
3. Be strict and specific: a FAIL must say exactly what to add or correct.
Long files are shown cut, marked "[... N more characters ...]": judge only the part shown and never \
FAIL a check because rows or content may be in the part not shown."""
MAX_EMPTY_NUDGES = 6  # times an agent that wrote no file is sent back
NOTHING_WRITTEN_PROMPT = """You have not saved any file yet, so this run would score zero, and you \
still have about {minutes} minutes. Write your answer now with write_file, where the task says \
to save it (for example under `output/`): a complete first version with the results you have \
worked out so far, then improve it and end with your summary."""
CHECK_FEEDBACK_ITEMS = 6  # failures sent back per check (more discourage the agent)
GIVE_UP = re.compile(
    r"\b(can ?not|can't|unable to|not able to|could ?n[o']t)\b[^.\n]{0,40}"
    r"\b(finish|complete|provide|produce|do)\b",
    re.I,
)
CHECK_FEEDBACK = """An independent checker compared your delivered files with the task's \
requirements (it saw only the task and your files). Most of the work is in place: {passed} of \
{total} checks pass. These are not met yet, most important first:
{failures}

You still have about {minutes} minutes. Fix each item with your tools now: find the facts in the \
project documents, compute what is missing, update the files (and the script that writes them), \
open them again to confirm, then answer with your summary. If an item is truly not required by \
the task, say why in your summary instead."""

# symbols.py (beside this file) is written into the task container on the
# first image read, for counting drawing symbols by template matching
SYMBOLS_PATH = "/tmp/ple_symbols.py"
try:
  with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "symbols.py"),
            encoding="utf-8") as _f:
    SYMBOLS_SOURCE = _f.read()
except OSError:
  SYMBOLS_SOURCE = ""
# Runs in the task container's python3 with whatever libraries it has, and
# falls back to the raw XML text inside Office files.
EXTRACT_SCRIPT = r'''
import os, re, subprocess, sys, warnings, zipfile
warnings.filterwarnings("ignore")
p = sys.argv[1]; ext = os.path.splitext(p)[1].lower(); out = []
def describe_image(p, out):
    # a text-only model cannot see images: give it OCR text when tesseract is
    # installed, otherwise numbers it can reason about and a coarse text thumbnail
    import shutil
    from PIL import Image
    im = Image.open(p)
    out.append(f"raster image {im.size[0]}x{im.size[1]} px, mode {im.mode}. You cannot see it; "
               "read it with code.")
    if shutil.which("tesseract"):
        txt = subprocess.run(["tesseract", p, "-", "--psm", "11"], capture_output=True,
                             text=True).stdout
        out.append("--- OCR text (tesseract) ---\n" + txt.strip())
    else:
        out.append("(no OCR engine in this container: text in the image cannot be read directly)")
    try:
        import numpy as np
        rgb = np.asarray(im.convert("RGB"))
        q = (rgb // 64).reshape(-1, 3)
        keys, counts = np.unique(q[:, 0] * 16 + q[:, 1] * 4 + q[:, 2], return_counts=True)
        order = np.argsort(-counts)[:8]
        out.append("dominant colours (RGB bucket centre: share): " + ", ".join(
            f"{tuple(int(c * 64 + 32) for c in (k // 16, k // 4 % 4, k % 4))}: "
            f"{counts[i] / q.shape[0]:.1%}" for i, k in ((i, keys[i]) for i in order)))
        try:
            from scipy import ndimage
            gray = rgb.mean(axis=2)
            dark = gray < 128
            lab, n = ndimage.label(dark)
            sizes = np.bincount(lab.ravel())[1:]
            out.append(f"dark connected components: {n} (sizes px: median "
                       f"{int(np.median(sizes)) if n else 0}, max {int(sizes.max()) if n else 0})")
            sat = rgb.max(axis=2).astype(int) - rgb.min(axis=2)
            colour = sat > 80
            lab2, n2 = ndimage.label(colour)
            if n2:
                s2 = np.bincount(lab2.ravel())[1:]
                out.append(f"coloured connected components: {n2} (>= 20 px: {int((s2 >= 20).sum())})"
                           " - colour often marks devices, systems or revisions")
        except ImportError:
            pass
        # coarse thumbnail: '#' dark, '+' coloured, '.' light, ' ' white
        cols = 100; rows = max(1, int(cols * rgb.shape[0] / rgb.shape[1] / 2))
        small = np.asarray(im.convert("RGB").resize((cols, rows)))
        g = small.mean(axis=2); s = small.max(axis=2).astype(int) - small.min(axis=2)
        lines = ["".join("+" if s[r, c] > 80 else "#" if g[r, c] < 110 else "." if g[r, c] < 235
                         else " " for c in range(cols)) for r in range(rows)]
        out.append(f"--- layout thumbnail ({cols}x{rows} chars) ---\n" + "\n".join(lines))
    except ImportError:
        pass
def xml_text(names):
    with zipfile.ZipFile(p) as z:
        for n in sorted(z.namelist()):
            if any(re.match(x, n) for x in names):
                t = re.sub(r"<[^>]+>", " ", z.read(n).decode("utf8", "replace"))
                out.append("## " + n + "\n" + re.sub(r"\s+", " ", t).strip())
try:
    if ext == ".pdf":
        try:
            import fitz
            for i, page in enumerate(fitz.open(p)):
                out.append(f"--- page {i+1} ---\n" + page.get_text())
        except ImportError:
            try:
                import pdfplumber
                with pdfplumber.open(p) as d:
                    for i, page in enumerate(d.pages):
                        out.append(f"--- page {i+1} ---\n" + (page.extract_text() or ""))
            except ImportError:
                out.append(subprocess.run(["pdftotext", "-layout", p, "-"],
                                          capture_output=True, text=True,
                                          check=True).stdout)
    elif ext in (".xlsx", ".xlsm"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(p, data_only=False)
            for ws in wb.worksheets:
                out.append(f"--- sheet {ws.title} ({ws.max_row}x{ws.max_column}) ---")
                for row in ws.iter_rows(values_only=True):
                    if any(v is not None for v in row):
                        out.append("\t".join("" if v is None else str(v) for v in row))
        except ImportError:
            xml_text([r"xl/sharedStrings.xml", r"xl/worksheets/.*\.xml"])
    elif ext == ".docx":
        try:
            import docx
            d = docx.Document(p)
            out += [x.text for x in d.paragraphs if x.text.strip()]
            for t in d.tables:
                for r in t.rows:
                    out.append("\t".join(c.text for c in r.cells))
        except ImportError:
            xml_text([r"word/document.xml"])
    elif ext == ".pptx":
        xml_text([r"ppt/slides/slide\d+\.xml"])
    elif ext == ".dxf":
        import ezdxf
        d = ezdxf.readfile(p); msp = d.modelspace()
        out.append("layers: " + ", ".join(l.dxf.name for l in d.layers))
        for e in msp:
            t = e.dxftype(); s = f"{t} layer={e.dxf.layer}"
            if t in ("TEXT", "MTEXT"):
                s += " text=" + (e.dxf.text if t == "TEXT" else e.text)
            if t == "LINE":
                s += f" {tuple(e.dxf.start)[:2]}->{tuple(e.dxf.end)[:2]}"
            if t == "LWPOLYLINE":
                s += " pts=" + str([tuple(round(c, 3) for c in v[:2]) for v in e.get_points()])
            if t == "INSERT":
                s += f" block={e.dxf.name} at={tuple(e.dxf.insert)[:2]}"
            out.append(s)
    elif ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp"):
        describe_image(p, out)
    elif zipfile.is_zipfile(p):
        with zipfile.ZipFile(p) as z:
            out.append("zip members: " + ", ".join(z.namelist()))
except Exception as exc:
    print(f"(extraction failed: {type(exc).__name__}: {exc})"); sys.exit(1)
print("\n".join(out))
'''
# times the agent is sent back because an output file fails its format check
MAX_INVALID_NUDGES = 8
# extensions of files the gate validates whose folder it adds when this run wrote one
OUTPUT_EXTS = ("ifc", "dxf", "xlsx", "xlsm", "zip", "csv", "json")
# the run is not allowed to end early without its deliverable while this much
# time (seconds) remains
MISSING_GUARD_SEC = 300
# Validates output files found (up to 3 levels deep) in the folders given as
# arguments, with the container's python3; prints "INVALID <file>: <errors>"
# for each failure. A missing library skips that format.
VALIDATE_SCRIPT = r'''
import csv, io, json, os, re, sys, warnings, zipfile
warnings.filterwarnings("ignore")
seen = set()
problems = []
def report(p, msg):
    problems.append(p)
    print(f"INVALID {p}: {msg}"[:900])
def step_args(s):
    # top-level arguments of a STEP entity's parameter list, quotes and nesting respected
    out, depth, cur, i, q = [], 0, [], 0, False
    while i < len(s):
        c = s[i]
        if q:
            cur.append(c)
            if c == "'":
                if i + 1 < len(s) and s[i + 1] == "'":
                    cur.append("'"); i += 1
                else:
                    q = False
        elif c == "'":
            q = True; cur.append(c)
        elif c == "(":
            depth += 1; cur.append(c)
        elif c == ")":
            depth -= 1; cur.append(c)
        elif c == "," and depth == 0:
            out.append("".join(cur).strip()); cur = []
        else:
            cur.append(c)
        i += 1
    if cur or out:
        out.append("".join(cur).strip())
    return out
# IfcProduct subtypes checked without ifcopenshell: ObjectPlacement is argument 6, Representation 7
STEP_PRODUCTS = {"IFCSITE", "IFCBUILDING", "IFCBUILDINGSTOREY", "IFCSPACE", "IFCBUILDINGELEMENTPROXY",
                 "IFCWALL", "IFCWALLSTANDARDCASE", "IFCSLAB", "IFCCOLUMN", "IFCBEAM", "IFCFOOTING",
                 "IFCPILE", "IFCROOF", "IFCDOOR", "IFCWINDOW", "IFCMEMBER", "IFCPLATE",
                 "IFCFLOWSEGMENT", "IFCFLOWFITTING", "IFCFLOWTERMINAL", "IFCDUCTSEGMENT",
                 "IFCPIPESEGMENT", "IFCCABLECARRIERSEGMENT", "IFCCABLESEGMENT", "IFCFURNISHINGELEMENT",
                 "IFCDISTRIBUTIONELEMENT", "IFCENERGYCONVERSIONDEVICE", "IFCUNITARYEQUIPMENT",
                 "IFCELECTRICDISTRIBUTIONBOARD", "IFCTRANSPORTELEMENT", "IFCGEOGRAPHICELEMENT"}
STEP_ARGC = {"IFCSITE": 14, "IFCBUILDING": 12, "IFCBUILDINGSTOREY": 10, "IFCPROJECT": 9,
             "IFCEXTRUDEDAREASOLID": 4, "IFCSHAPEREPRESENTATION": 4, "IFCPRODUCTDEFINITIONSHAPE": 3,
             "IFCLOCALPLACEMENT": 2, "IFCAXIS2PLACEMENT3D": 3, "IFCRELAGGREGATES": 6,
             "IFCRELCONTAINEDINSPATIALSTRUCTURE": 6, "IFCCARTESIANPOINT": 1, "IFCDIRECTION": 1,
             "IFCRECTANGLEPROFILEDEF": 5, "IFCARBITRARYCLOSEDPROFILEDEF": 3, "IFCPOLYLINE": 1}
GUID = re.compile(r"^'[0-9A-Za-z_$]{22}'$")
def check_ifc_text(path, label):
    # the task image may lack ifcopenshell (and the network to install it) while the grader
    # has it: check the STEP text itself for the mistakes hand-written IFC files make
    text = open(path, encoding="utf-8", errors="replace").read()
    start = text.find("DATA;")
    data = text[start + 5:] if start >= 0 else text
    ents = {}
    # an entity may span lines; it ends at ");" followed by the next entity or ENDSEC
    for m in re.finditer(r"#(\d+)\s*=\s*([A-Za-z0-9_]+)\s*\((.*?)\)\s*;\s*(?=#\d|ENDSEC|$)", data, re.S):
        ents[int(m.group(1))] = (m.group(2).upper(), " ".join(m.group(3).split()))
    if not ents:
        report(label, "holds no `#n=IFCENTITY(...);` lines in its DATA section: not an IFC model")
        return
    issues = []
    bare = re.sub(r"'(?:[^']|'')*'", "''", data)  # references inside strings do not count
    if re.search(r"##\d", bare):
        issues.append("malformed references written as `##n` (a reference is `#n`)")
    dangling = sorted({int(r) for r in re.findall(r"(?<![#\w])#(\d+)(?!\s*=)", bare)} - set(ents))
    if dangling:
        issues.append(f"references to entities that do not exist: #{', #'.join(map(str, dangling[:5]))}")
    products, with_body = 0, 0
    for n, (typ, body) in ents.items():
        args = step_args(body)
        want = STEP_ARGC.get(typ)
        if want and len(args) != want:
            issues.append(f"#{n}={typ} has {len(args)} attributes, IFC needs {want}")
        if typ == "IFCEXTRUDEDAREASOLID" and len(args) == 4:
            if not args[0].startswith("#"):
                issues.append(f"#{n}=IFCEXTRUDEDAREASOLID has no profile (SweptArea is {args[0]})")
            try:
                if float(args[3]) <= 0:
                    issues.append(f"#{n}=IFCEXTRUDEDAREASOLID depth {args[3]} must be > 0")
            except ValueError:
                pass
        if typ in STEP_PRODUCTS or typ == "IFCPROJECT":
            if args and not GUID.match(args[0]):
                issues.append(f"#{n}={typ} GlobalId {args[0][:30]} is not a 22-character IFC GUID")
        if typ in STEP_PRODUCTS and len(args) >= 7:
            products += 1
            place, rep = args[5], args[6]
            for what, ref, kind in (("ObjectPlacement", place, "IFCLOCALPLACEMENT"),
                                    ("Representation", rep, "IFCPRODUCTDEFINITIONSHAPE")):
                if ref.startswith("#") and ref[1:].isdigit() and int(ref[1:]) in ents:
                    got = ents[int(ref[1:])][0]
                    if got != kind:
                        issues.append(f"#{n}={typ} {what} (attribute {6 if what[0] == 'O' else 7}) "
                                      f"points to {got}, which must be an {kind}: attributes are shifted")
            if rep.startswith("#"):
                with_body += 1
    if products and not with_body:
        issues.append(f"none of its {products} products has a Representation, so it holds no 3D geometry")
    if issues:
        # what breaks the model first (references, shifted attributes, geometry), then the rest
        minor = ("GlobalId", "attributes, IFC needs")
        seen_i = list(dict.fromkeys(issues))
        seen_i = [i for i in seen_i if not any(k in i for k in minor)] +                  [i for i in seen_i if any(k in i for k in minor)]
        report(label, f"{len(seen_i)} problems in the IFC text (ifcopenshell is not installed here, so "
               "the grader's full check could not run; it will reject these): " + "; ".join(seen_i[:5])
               + ". IFC4 IfcProduct attributes in order: GlobalId, OwnerHistory, Name, Description, "
               "ObjectType, ObjectPlacement (#IfcLocalPlacement), Representation "
               "(#IfcProductDefinitionShape), ...")
def check_ifc(path, label):
    try:
        import ifcopenshell, ifcopenshell.validate
    except ImportError:
        check_ifc_text(path, label)
        return
    log = ifcopenshell.validate.json_logger()
    f = ifcopenshell.open(path)
    try:
        ifcopenshell.validate.validate(f, log, express_rules=True)
    except (TypeError, ImportError):  # EXPRESS rules need pytest
        log = ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(f, log)
    errs = [s for s in log.statements if s.get("level", "error") == "error"]
    if errs:
        # the full record names the entity, instance and attribute, not just the rule
        first = "; ".join(" ".join(f"{k}={v}" for k, v in e.items() if k != "level")[:300]
                          for e in errs[:3])
        # hints first: report() cuts each line at 900 characters
        report(label, f"{len(errs)} schema/EXPRESS errors{ifc_hints(errs)}. First: {first}")
    check_ifc_geometry(f, label)
def ifc_hints(errs):
    # raw EXPRESS rule text is easy to misread (an agent once made the project aggregate
    # itself to "satisfy" a Decomposes rule): add the plain fix for the common violations
    text = " ".join(str(e) for e in errs)
    hints = []
    if "relatingobject == temp" in text.lower() or "RelatingObject == temp" in text:
        hints.append("an IfcRelAggregates lists its own RelatingObject among its RelatedObjects: "
                     "delete that self-aggregation")
    if "Decomposes" in text and "IfcProject" in text:
        hints.append("IfcProject is the root of the spatial tree: it may only be the "
                     "RelatingObject (project -> site), never in any RelatedObjects")
    elif "Decomposes" in text:
        hints.append("every IfcSite, IfcBuilding and IfcBuildingStorey must be a RelatedObject of "
                     "exactly one IfcRelAggregates, chained project -> site -> building -> storey")
    if "ContainedInStructure" in text:
        hints.append("each element may sit in only one IfcRelContainedInSpatialStructure")
    if not hints:
        return ""
    return (". How to fix: " + "; ".join(hints) + ". Simplest: build the tree with "
            "ifcopenshell.api.aggregate.assign_object(model, relating_object=parent, products=[child]) "
            "and place elements with ifcopenshell.api.spatial.assign_container")
def check_ifc_geometry(f, label):
    # schema-valid files can still hold geometry no viewer or checker can build
    # (malformed point lists, zero-length edges, open profiles): build every Body
    try:
        import ifcopenshell.geom
        settings = ifcopenshell.geom.settings()
    except Exception:
        return
    bad, total = [], 0
    for prod in f.by_type("IfcProduct"):
        rep = getattr(prod, "Representation", None)
        if not rep or not any(r.RepresentationIdentifier == "Body" for r in rep.Representations):
            continue
        total += 1
        if total > 400:
            break
        try:
            ifcopenshell.geom.create_shape(settings, prod)
        except Exception:
            body = next(r for r in rep.Representations if r.RepresentationIdentifier == "Body")
            items = body.Items[:1]
            chain = [str(i) for i in items]
            area = getattr(items[0], "SweptArea", None) if items else None
            if area is not None:
                chain.append(str(area))
                curve = getattr(area, "OuterCurve", None)
                if curve is not None:
                    chain.append(str(curve))
                    pts = getattr(curve, "Points", None)
                    if pts is not None:
                        chain.append(str(pts))
            bad.append(f"{prod.is_a()} {prod.Name!r} ({' <- '.join(c[:160] for c in chain)})")
    if bad:
        report(label, f"{len(bad)} of {min(total, 400)} Body shapes cannot be built into geometry "
               f"(ifcopenshell.geom.create_shape fails), so their solids are unreadable; first: "
               + "; ".join(bad[:2]) + ". Build geometry with the ifcopenshell API "
               "(e.g. ifcopenshell.api geometry / profile helpers) rather than hand-written STEP "
               "text: real-number coordinates, closed profiles without a repeated or zero-length "
               "last edge; then re-check each product with ifcopenshell.geom.create_shape")
def run_ifc_script(p, text):
    # a deliverable script that builds an IFC model (the grader runs it and
    # validates what it writes): run it into a scratch file, then validate that
    if "ifcopenshell" not in text or "sys.argv" not in text:
        return
    import shutil, subprocess, tempfile
    # like the grader: a copy of the script alone in a fresh folder, run from there
    # (a script that reads inputs by relative path, e.g. "input/", fails in grading)
    tmp = tempfile.mkdtemp(prefix="ple_gate_")
    out = os.path.join(tmp, "model.ifc")
    script = os.path.join(tmp, os.path.basename(p))
    shutil.copy(p, script)
    try:
        r = subprocess.run([sys.executable, script, out], cwd=tmp,
                           capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        report(p, "did not finish within 180 s when run as `python3 " + os.path.basename(p)
               + " <out.ifc>`")
        return
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-6:]
        hint = ""
        if "FileNotFoundError" in " ".join(tail) or "No such file" in " ".join(tail):
            hint = (" The grader runs a copy of the script alone in an empty temporary folder: "
                    "do not read files by relative path; use absolute paths to the task's "
                    "files, or put the data the script needs inside the script.")
        report(p, f"fails when run as `python3 {os.path.basename(p)} <out.ifc>` from an empty "
               f"folder (exit {r.returncode}):{hint} " + " | ".join(tail))
        return
    if os.path.exists(out):
        check_ifc(out, f"{p} (the IFC it writes when run)")
PLACEHOLDER = re.compile(r"\b(placeholder|lorem ipsum|dummy (?:value|data)|to be (?:determined|completed)|TBD|TODO|fill (?:in|me)|(?:narrative|text|content|description|details|summary) goes here|insert [a-z ]{0,30}here)\b", re.I)
QTY = re.compile(r"(quantit|qty|count|amount|total|number)", re.I)
def check_text(p, text):
    m = PLACEHOLDER.search(text)
    if m:
        report(p, f"contains placeholder text {m.group(0)!r}: replace it with real content")
def check_py(p, text):
    # a deliverable script the grader may run: it must compile, and every name a
    # scope reads must be bound in it, an enclosing function, the module or
    # builtins (a NameError scores zero)
    import ast, builtins
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        report(p, f"does not compile: {exc}")
        return
    base = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__spec__", "__builtins__"}
    SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
    def scan(scope):
        # names bound and read directly in this scope, and its nested scopes
        bound, loads, nested = set(), {}, []
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = scope.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg]:
                if arg is not None:
                    bound.add(arg.arg)
        body = scope.body if isinstance(scope.body, list) else [scope.body]
        stack = list(body)
        while stack:
            node = stack.pop()
            if isinstance(node, SCOPES):
                if not isinstance(node, ast.Lambda):
                    bound.add(node.name)
                    stack.extend(node.decorator_list)
                    if isinstance(node, ast.ClassDef):
                        stack.extend(node.bases)
                nested.append(node)
                if not isinstance(node, ast.ClassDef):
                    stack.extend(node.args.defaults + [d for d in node.args.kw_defaults if d])
                continue
            if isinstance(node, ast.Name):
                if isinstance(node.ctx, ast.Load):
                    loads.setdefault(node.id, node.lineno)
                else:
                    bound.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for al in node.names:
                    if al.name == "*":
                        raise LookupError("star import")
                    bound.add((al.asname or al.name).split(".")[0])
            elif isinstance(node, ast.ExceptHandler) and node.name:
                bound.add(node.name)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                bound.update(node.names)
            elif isinstance(node, ast.MatchAs) and node.name:
                bound.add(node.name)
            elif isinstance(node, ast.MatchStar) and node.name:
                bound.add(node.name)
            stack.extend(ast.iter_child_nodes(node))
        return bound, loads, nested
    missing = []
    def check(scope, visible):
        bound, loads, nested = scan(scope)
        here = visible | bound
        missing.extend((line, n) for n, line in loads.items() if n not in here)
        # a class body's names are not visible inside its methods
        inner = visible if isinstance(scope, ast.ClassDef) else here
        for s in nested:
            check(s, inner)
    try:
        module_bound = scan(tree)[0]
        check(tree, base | module_bound)
    except LookupError:
        return  # a star import: names cannot be checked
    missing = sorted(set(missing))
    if missing:
        report(p, "uses names that are never defined (NameError when run): "
               + ", ".join(f"{n} (line {line})" for line, n in missing[:8])
               + ". Fix the script and run it end to end")
def check_csv(p, text):
    rows = [r for r in csv.reader(io.StringIO(text)) if r]
    widths = {len(r) for r in rows}
    if len(widths) > 1:
        report(p, f"rows have different column counts {sorted(widths)}")
    check_text(p, text)
    if len(rows) == 1:
        report(p, "has a header row but no data rows: it holds no results. Write the rows your work produced")
    if len(rows) < 2:
        return
    for i, col in enumerate(rows[0]):
        if not QTY.search(col):
            continue
        vals = []
        for r in rows[1:]:
            try:
                vals.append(float(r[i]))
            except (ValueError, IndexError):
                pass
        if vals and all(v == 0 for v in vals):
            report(p, f"every value in column {col!r} is 0: the file looks like a placeholder, not a result")
def _norm(b):
    return b"\n".join(l.rstrip() for l in b.replace(b"\r", b"").strip().split(b"\n"))
def stale_zip(p, z):
    # a zip built before its files were last edited submits the old versions: compare each
    # member with a newer same-named file next to the zip or in another output folder
    zt = os.path.getmtime(p)
    places = [os.path.dirname(p)] + [r for r in sys.argv[1:] if os.path.isdir(r)]
    stale = []
    for n in z.namelist():
        if n.endswith("/"):
            continue
        for d in dict.fromkeys(places):
            f = os.path.join(d, os.path.basename(n))
            try:
                if os.path.getmtime(f) > zt + 1 and _norm(open(f, "rb").read()) != _norm(z.read(n)):
                    stale.append(f"{n} (older than {f})")
                    break
            except OSError:
                continue
    if stale:
        report(p, "holds out-of-date copies of files you edited after building it: "
               + ", ".join(stale[:6]) + ". The grader reads only the zip: re-create it from the "
               "final files (in the folder the task names) and check its members again")
for root in sys.argv[1:]:
    if not os.path.isdir(root):
        continue
    for dirpath, dirs, files in os.walk(root):
        if dirpath[len(root):].count(os.sep) >= 3:
            dirs[:] = []
        for name in files:
            p = os.path.join(dirpath, name)
            if p in seen:
                continue
            seen.add(p)
            ext = os.path.splitext(name)[1].lower()
            try:
                if ext == ".ifc":
                    check_ifc(p, p)
                elif ext == ".dxf":
                    try:
                        import ezdxf
                    except ImportError:
                        continue
                    doc = ezdxf.readfile(p)
                    auditor = doc.audit()
                    if auditor.has_errors:
                        report(p, f"{len(auditor.errors)} DXF audit errors, first: "
                               + "; ".join(str(e.message) for e in auditor.errors[:3]))
                elif ext in (".xlsx", ".xlsm"):
                    try:
                        import openpyxl
                    except ImportError:
                        continue
                    openpyxl.load_workbook(p)
                elif ext == ".json":
                    json.load(open(p, encoding="utf-8"))
                elif ext == ".csv":
                    check_csv(p, open(p, encoding="utf-8-sig", errors="replace").read())
                elif ext in (".md", ".txt"):
                    check_text(p, open(p, encoding="utf-8", errors="replace").read())
                elif ext == ".py":
                    text = open(p, encoding="utf-8", errors="replace").read()
                    before = len(problems)
                    check_py(p, text)
                    if len(problems) == before:
                        run_ifc_script(p, text)
                elif ext == ".zip":
                    with zipfile.ZipFile(p) as z:
                        bad = z.testzip()
                        if bad:
                            report(p, f"corrupt member {bad}")
                        stale_zip(p, z)
                        for n in z.namelist():
                            e = os.path.splitext(n)[1].lower()
                            if e == ".csv":
                                check_csv(f"{p}!{n}", z.read(n).decode("utf-8-sig", "replace"))
                            elif e in (".md", ".txt"):
                                check_text(f"{p}!{n}", z.read(n).decode("utf-8", "replace"))
                            elif e == ".py":
                                check_py(f"{p}!{n}", z.read(n).decode("utf-8", "replace"))
            except Exception as exc:
                report(p, f"cannot be read: {type(exc).__name__}: {exc}")
'''
# optional cap on the agent's working time per task, in minutes (cheaper runs)
MAX_TASK_MINUTES = float(os.environ.get("MAX_TASK_MINUTES") or 0)
RETRY_WAITS = (5, 15, 30, 60, 120)
# longest endpoint outage (seconds) the harness waits through before giving up
MAX_OUTAGE_SEC = 1800
# How endpoints word an error saying the conversation no longer fits (xAI's:
# "maximum prompt length is N but the request contains M tokens"). OpenAI's
# error for too many tools ("'tools': array too long") does not match.
CONTEXT_FULL = re.compile(
    r"context.?(length|window|size|limit)|maximum context|too many"
    r" tokens|prompt is too long|maximum prompt length"
    r"|(input|prompt|request|messages?)\b[^.]{0,40}(too long|exceed)"
    r"|exceed[^.]{0,40}(token|context)",
    re.I,
)
# The context window and the prompt's share of it, as vLLM, OpenAI, Anthropic,
# Gemini and xAI word them in such an error.
WINDOW_RE = re.compile(
    r"maximum context length (?:is |of )?(\d+)"
    r"|context (?:window|length|size)(?: limit)?(?: is| of)? (\d+)"
    r"|tokens? > (\d+) maximum|maximum number of tokens allowed \((\d+)\)"
    r"|maximum prompt length is (\d+)",
    re.I,
)
PROMPT_RE = re.compile(
    r"(\d+) input tokens|(\d+) in the messages|prompt is too long: (\d+)"
    r"|input token count \((\d+)\)|request contains (\d+) tokens",
    re.I,
)
MIN_OUTPUT = 1024  # the fewest output tokens to ask for
# characters an unread tool result keeps, however full the context
UNREAD_KEEP = 600
# tokens left free in the window, since tokenizers count a little differently
CONTEXT_MARGIN = 1024
# How endpoints word an error refusing a parameter or value outright, unlike one
# that names a smaller maximum.
UNSUPPORTED = re.compile(
    r"unsupported|unrecogni[sz]ed|unknown|not supported|does not support|not"
    r" (allowed|permitted)"
    r"|extra (inputs|fields)|unexpected",
    re.I,
)
# The standard fields of a streamed tool call, of its function, and of a reply's
# delta. Any other field an endpoint sends goes back with the message: Gemini
# refuses a tool call without its thought signature, which comes in the call's
# extra_content.
CALL_FIELDS = {"index", "id", "type", "function"}
FUNCTION_FIELDS = {"name", "arguments"}
DELTA_FIELDS = {
    "role",
    "content",
    "tool_calls",
    "function_call",
    "refusal",
    "audio",
    "annotations",
    "reasoning_content",
    "reasoning",
}

client = openai.AsyncOpenAI(
    base_url=os.environ.get("MODEL_BASE_URL"),
    api_key=os.environ.get("MODEL_API_KEY") or "none",
    max_retries=0,
    timeout=900,
)

SYSTEM = """You are an expert engineer working on a task in a Linux container. Your tools act inside it: bash (it \
starts in {workdir}), read_file, write_file and edit_file. The container has no internet access.{mcp}

How to work:
- Read the whole task, then look at the files you were given before choosing an approach. read_file returns the \
text of PDF, xlsx, docx, pptx and dxf files, and for an image (png, jpg, tif) its OCR text with pixel positions, \
its colours and a layout sketch: drawings given as images can be read and measured that way, so never give up on \
them. To read a small region, crop and enlarge it with PIL, save it as PNG and read_file that.
- Make a checklist of every deliverable and every required name, sheet, column, layer and section, exactly as the \
task spells them, and follow it to the letter.
- Use identifiers exactly as the project documents give them: equipment tags, foundation and footing marks, type \
marks, grid lines, sheet, room and item numbers. Never invent your own (F1, Item 1, Pump A). Where a schema or \
template shows a placeholder such as <TAG> or <ID>, fill it with the real identifier from the drawings, schedules \
or lists; the grader matches results by these identifiers.
- Engineering documents conflict: use the governing (latest, issued, project-specific) revision, ignore superseded \
ones and documents about other projects, and record each conflict you resolve and why.
- Work in small, verified steps. Compute numbers with code rather than by hand, and check units.
- Put the calculation in one python script saved in the working directory that reads the inputs and writes every \
deliverable; fix and re-run that script rather than editing outputs by hand.
- Write a complete first version of every deliverable within the first third of your time, even if rough, then \
improve it. A complete imperfect deliverable earns partial credit; a missing one earns nothing.
- When the task says how the result is checked (a time limit, a format, a test, a worked example), check it that \
way yourself.
- Produce office and binary formats (docx, xlsx, pdf, ...) with code, such as python3 and the libraries in the \
container, so they are real files of that format.
- Validate every deliverable in a standard format with that format's own checker before you finish, and fix every \
error it reports: IFC with ifcopenshell.validate (schema and EXPRESS rules; no empty sets or missing required \
attributes), DXF with ezdxf's audit, xlsx by reopening it with openpyxl, PDF by extracting its text, CSV and JSON by \
parsing them back. A file that fails validation is usually scored zero.
- Before you finish, open every deliverable again and check that it is complete and readable.
- If a deliverable is a script or program the grader will run, run that exact file end to end after your last edit, \
from a fresh shell, and check it exits without error and writes what it should.
- You have about {minutes} minutes in total; the time left is shown after the results of your tools.

When the work is done, answer without calling a tool: a short summary of what you delivered (the path of each file) \
and the key results. That answer is graded together with your files."""

MCP_DIRECT = """

The task also offers its own tools (the functions named <server>__<tool>)."""

MCP_CATALOG = """

The task also offers its own tools, listed below by server. Call mcp_find to see a tool's parameters, then mcp_call \
to run it.
{catalog}"""

SUMMARY_PROMPT = """The conversation is getting long, so the earlier turns will be removed. Write notes that let you \
continue without them: what the task requires, what you found in the files, every file you created or changed (with \
its path and state), the numbers and decisions so far, and what remains to do. Be specific."""


def tool(
    name: str, description: str, required: list[str], **properties: Any
) -> dict[str, Any]:
  """Builds an OpenAI function-tool definition dictionary.

  Args:
    name: Tool function name.
    description: Human-readable tool description.
    required: List of required parameter names.
    **properties: Parameter JSON Schema definitions keyed by parameter name.

  Returns:
    An OpenAI function-tool specification dictionary.
  """
  return {
      "type": "function",
      "function": {
          "name": name,
          "description": description,
          "parameters": {
              "type": "object",
              "properties": properties,
              "required": required,
          },
      },
  }


TOOLS = [
    tool(
        "bash",
        "Run a bash command in the task container and return its exit code and"
        " output. Each call starts a new shell in the working directory: only"
        " files persist between calls.",
        ["command"],
        command={"type": "string"},
        timeout_sec={
            "type": "integer",
            "description": (
                "Stop the command after this many seconds (default 120)."
            ),
        },
    ),
    tool(
        "read_file",
        "Read a text file from the task container.",
        ["path"],
        path={"type": "string"},
    ),
    tool(
        "write_file",
        "Create or overwrite a file in the task container; parent directories"
        " are created.",
        ["path", "content"],
        path={"type": "string"},
        content={"type": "string"},
        append={
            "type": "boolean",
            "description": (
                "Add to the end of the file instead (write a large file in"
                " parts)."
            ),
        },
    ),
    tool(
        "edit_file",
        "Replace exact text in a file. old_text must occur exactly once unless"
        " replace_all is true.",
        ["path", "old_text", "new_text"],
        path={"type": "string"},
        old_text={"type": "string"},
        new_text={"type": "string"},
        replace_all={"type": "boolean"},
    ),
]
MCP_TOOLS = [
    tool(
        "mcp_find",
        "Show the description and parameters of the task's own tools that match"
        " a query.",
        ["query"],
        query={
            "type": "string",
            "description": "A tool name, or words describing what you need.",
        },
    ),
    tool(
        "mcp_call",
        "Run one of the task's own tools.",
        ["tool", "arguments"],
        tool={"type": "string", "description": "The tool's name as listed."},
        arguments={"type": "object"},
    ),
]


def clip(text: str, limit: int = TOOL_RESULT_CHARS) -> str:
  """Truncates `text` in the middle if it exceeds `limit` characters.

  Args:
    text: String to clip.
    limit: Maximum character length before truncation.

  Returns:
    The original string if within `limit`, or a middle-truncated string.
  """
  if len(text) <= limit:
    return text
  head = limit * 2 // 3
  return (
      f"{text[:head]}\n[... {len(text) - limit} characters cut"
      f" ...]\n{text[-(limit - head):]}"
  )


def parse_arguments(call: dict[str, Any]) -> dict[str, Any] | str:
  """Parses a tool call's arguments into a dict or returns an error string.

  Rewrites `call["arguments"]` as canonical JSON (`"{}"` when invalid) because
  endpoints reject conversations containing malformed tool-call arguments.

  Args:
    call: Tool-call dictionary with an `arguments` JSON string field.

  Returns:
    The parsed arguments dictionary, or an error string for the model.
  """

  def reject(constant):
    raise ValueError(f"{constant} is not valid JSON")

  try:
    args = json.loads(call["arguments"] or "{}", parse_constant=reject)
    if not isinstance(args, dict):
      raise ValueError("the arguments must be a JSON object")
    call["arguments"] = (
        json.dumps(args, ensure_ascii=False)
        .encode("utf-8", "replace")
        .decode("utf-8")
    )
    return args
  except ValueError as exc:
    call["arguments"] = "{}"
    return (
        f"error: the arguments are not a valid JSON object ({exc}); send the"
        " call again"
    )


def unique_name(name: str, taken: Any) -> str:
  """Truncates `name` to 64 chars and appends `_2`, `_3`, ... if in `taken`.

  Args:
    name: Desired function name.
    taken: Collection or mapping of already-used function names.

  Returns:
    A unique function name of at most 64 characters.
  """
  candidate, n = name[:64], 1
  while candidate in taken:
    n += 1
    candidate = f"{name[:63 - len(str(n))]}_{n}"
  return candidate


def visible(text: str) -> str:
  """Strips `<think>...</think>` reasoning blocks from `text`.

  Args:
    text: Assistant response content string.

  Returns:
    The trimmed response text with inline `<think>` blocks removed.
  """
  text = re.sub(r"<think>.*?(</think>|$)", "", text or "", flags=re.S)
  # leftover gpt-oss harmony headers and control tokens (<|channel|>final...)
  text = re.sub(r"(?:<\|start\|>\w*)?<\|channel\|>[^<]*<\|message\|>", " ", text)
  return re.sub(r"<\|[a-z_]+\|>", " ", text).strip()


# gpt-oss "harmony" control tokens. Behind some OpenAI-compatible gateways the
# model now and then writes a tool call into the message text (for example
# `<|channel|>commentary to=functions.read_file<|message|>{"path": ...}`)
# instead of returning it in `tool_calls`.
HARMONY = re.compile(
    r"<\|(?:start|channel|message|call|end|constrain|return)\|>"
    r"|\bto=functions\.\w+"
)
# which tool a leaked call meant, judged from its argument names when the
# leak does not name the function
LEAK_TOOL_BY_ARGS = (
    ({"tool", "arguments"}, "mcp_call"),
    ({"query"}, "mcp_find"),
    ({"path", "old_text"}, "edit_file"),
    ({"path", "content"}, "write_file"),
    ({"command"}, "bash"),
    ({"path"}, "read_file"),
)


HARMONY_TOKEN = re.compile(r"<\|[a-z_]+\|>")
# how a bare script leaked as text starts: a common command or a path
SHELL_START = re.compile(
    r"\s*(?:(?:sudo\s+)?(?:python3?|bash|sh|ls|cat|cd|mkdir|cp|mv|rm|unzip|zip|"
    r"pdftotext|pdfinfo|grep|find|head|tail|sed|awk|echo|printf|wc|file|tar|"
    r"sort|uniq|cut|tr|stat|du|test|touch|chmod|which|xargs|jq|diff|for|if|"
    r"export)\b|[./~][\w./-]*\s)"
)


def harmony_answer(text: str) -> str | None:
  """Returns the plain answer when `text` is a harmony `final` channel message.

  Args:
    text: Assistant message content.

  Returns:
    The answer text without control tokens when `text` is a final-channel
    message that calls no function, else `None`.
  """
  if re.search(r"\bto=functions\.", text or ""):
    return None
  match = re.search(r"<\|channel\|>\s*final\b.*?<\|message\|>(.*)", text or "",
                    re.S)
  if not match:
    return None
  return HARMONY_TOKEN.sub("", match.group(1)).strip() or None


def leaked_call(text: str) -> tuple[str, dict[str, Any]] | None:
  """Recovers a tool call that gpt-oss wrote as harmony-format message text.

  Handles a JSON argument object (with or without `to=functions.<name>`, and
  with a `code`/`json` constraint word before `<|message|>`) and a bare shell
  script sent to the commentary channel with no function named, which gpt-oss
  means for its shell tool.

  Args:
    text: Assistant message content from a reply with no `tool_calls`.

  Returns:
    `(tool name, arguments)` when `text` holds one leaked call that can be
    read, else `None`.
  """
  if not text or not HARMONY.search(text) or harmony_answer(text) is not None:
    return None
  # drop control tokens trailing the payload (`...ls -l /x<|message|>`)
  text = re.sub(r"(?:\s*<\|[a-z_]+\|>)+\s*$", "", text)
  # The text may hold several messages: the call, then text the model invented
  # as its result or more narration. Take the first one that reads as a call,
  # with the function named in the header just before it.
  parts = text.split("<|message|>")
  for header, body in zip(parts, parts[1:]):
    payload = HARMONY_TOKEN.split(body)[0].strip()
    named = re.findall(r"\bto=functions\.(\w+)", header)
    call = segment_call(payload, named[-1] if named else None)
    if call:
      return call
  return None


def segment_call(
    payload: str, name: str | None
) -> tuple[str, dict[str, Any]] | None:
  """Reads one harmony message payload as a tool call (see `leaked_call`)."""
  # a bare absolute path: the model meant to open it
  if re.fullmatch(r"/[^\s<>|;&$`]+", payload):
    return "read_file", {"path": payload}
  args = None
  start = payload.find("{")
  if start >= 0:
    try:
      args, _ = json.JSONDecoder().raw_decode(payload[start:])
    except ValueError:
      args = None
  if isinstance(args, dict):
    name = name or args_tool(args)
    return (name, unescape_command(args)) if name else None
  # not JSON: a shell script for the bash tool, when no other tool is named and
  # the text starts like a command (not prose or an echoed tool result)
  if (
      payload
      and name in (None, "bash", "exec", "shell", "container")
      and SHELL_START.match(payload)
  ):
    return "bash", {"command": payload}
  return None


def args_tool(args: dict[str, Any]) -> str | None:
  """Names the tool a bare argument object is for, from its argument names."""
  for keys, guess in LEAK_TOOL_BY_ARGS:
    if keys <= args.keys():
      return guess
  return None


def unescape_command(args: dict[str, Any]) -> dict[str, Any]:
  """Turns literal `\\n` escapes in a one-line command into real newlines.

  gpt-oss sometimes double-escapes a script, so bash gets `python - <<'PY'\\n`
  on one line and fails.
  """
  command = args.get("command")
  if (
      isinstance(command, str)
      and "\n" not in command
      and "\\n" in command
      and "<<" in command  # a here-document script, not printf/echo escapes
  ):
    args = {**args, "command": command.replace("\\n", "\n").replace('\\"', '"')}
  return args


def reasoning_call(reasoning: str) -> tuple[str, dict[str, Any]] | None:
  """Recovers a tool call that gpt-oss wrote at the end of its reasoning.

  On Vertex AI, gpt-oss often ends its analysis channel with the call's
  argument object (`...Let's open it.{"path": "/x.pdf"}`) and returns no
  `tool_calls`; the serving stack hides it as reasoning, so the turn looks
  empty.

  Args:
    reasoning: The reply's reasoning text.

  Returns:
    `(tool name, arguments)` when the reasoning ends with an argument object of
    a known tool, else `None`.
  """
  tail = (reasoning or "").rstrip()[-30000:]
  # a here-document script at the very end: `python - <<'PY' ... PY`
  heredoc = re.search(
      r"(?:^|\n|[.:]\s*)((?:python3?|bash|sh|cat)\b[^\n]*<<-?\s*['\"]?(\w+)['\"]?"
      r"[^\n]*\n.*\n\2)$",
      tail,
      re.S,
  )
  if heredoc and SHELL_START.match(heredoc.group(1)):
    return "bash", {"command": heredoc.group(1)}
  # a one-line command as the last line, after the reasoning about it
  last = tail.rsplit("\n", 1)[-1].strip()
  if (
      "\n" in tail
      and SHELL_START.match(last)
      and re.match(r"[\w./~-]+(\s|$)", last)
      and not re.search(r"[.?!]$", last)
      and len(last) < 2000
  ):
    return "bash", {"command": last}
  if not tail.endswith("}"):
    return None
  decoder = json.JSONDecoder()
  start = tail.rfind("{")
  while start >= 0:
    try:
      args, end = decoder.raw_decode(tail[start:])
    except ValueError:
      args, end = None, 0
    if isinstance(args, dict) and not tail[start + end:].strip():
      name = args_tool(args)
      return (name, unescape_command(args)) if name else None
    start = tail.rfind("{", 0, start)
  return None


def extra_fields(part: Any, known: set[str]) -> dict[str, Any]:
  """Extracts non-null extra fields from a streamed SDK object `part`.

  The OpenAI SDK stores undeclared provider fields in `part.model_extra`.

  Args:
    part: Streamed Pydantic model object (delta, tool call, or function).
    known: Set of standard field names to exclude.

  Returns:
    Dictionary of extra fields not in `known` whose values are not `None`.
  """
  fields = getattr(part, "model_extra", None) or {}
  return {k: v for k, v in fields.items() if k not in known and v is not None}


def merged(old: Any, new: Any, key: str = "") -> Any:
  """Merges a single delta's extra field value `new` into `old`.

  Merges dictionaries key-by-key, concatenates lists, and replaces scalars.
  Delegates `thinking_blocks` lists to `thinking_blocks()`.

  Args:
    old: Accumulated field value so far.
    new: Incoming delta field value.
    key: Field name being merged.

  Returns:
    The merged field value.
  """
  if key == "thinking_blocks" and isinstance(new, list):
    return thinking_blocks(old if isinstance(old, list) else [], new)
  if isinstance(old, dict) and isinstance(new, dict):
    return {**old, **{k: merged(old.get(k), v, k) for k, v in new.items()}}
  if isinstance(old, list) and isinstance(new, list):
    return old + new
  return new


def thinking_blocks(
    blocks: list[dict[str, Any]], new: list[Any]
) -> list[dict[str, Any]]:
  """Accumulates streamed Claude `thinking_blocks` deltas.

  Joins consecutive deltas into the current block until a `signature` closes it;
  redacted blocks (containing `data`) arrive whole and are kept separate.

  Args:
    blocks: Existing list of accumulated thinking blocks.
    new: New list of thinking block deltas from the stream chunk.

  Returns:
    Updated list of thinking block dictionaries.
  """
  out = [dict(b) for b in blocks]
  for b in new:
    if not isinstance(b, dict):
      continue
    last = out[-1] if out else None
    if (
        last is None
        or last.get("signature")
        or last.get("data")
        or b.get("data")
        or last.get("type") != b.get("type")
    ):
      out.append(dict(b))
      continue
    last["thinking"] = (last.get("thinking") or "") + (b.get("thinking") or "")
    if b.get("signature"):
      last["signature"] = b["signature"]
  return out


def signed(block: Any) -> bool:
  """Returns whether `block` has a `signature` or redacted `data` field.

  Args:
    block: Candidate thinking block dictionary.

  Returns:
    `True` if Claude will accept `block` in a subsequent turn, else `False`.
  """
  return isinstance(block, dict) and bool(
      block.get("signature") or block.get("data")
  )


def drop_thinking(
    message: dict[str, Any], unless: Any = lambda block: False
) -> dict[str, Any]:
  """Filters `thinking_blocks` in `message`, keeping blocks matching `unless`.

  Args:
    message: Assistant message dictionary to modify in place.
    unless: Predicate `unless(block)` returning `True` for blocks to keep.

  Returns:
    The modified `message` dictionary.
  """
  if isinstance(message.get("thinking_blocks"), list):
    message["thinking_blocks"] = [
        b for b in message["thinking_blocks"] if unless(b)
    ]
  fields = message.get("provider_specific_fields")
  if isinstance(fields, dict) and isinstance(
      fields.get("thinking_blocks"), list
  ):
    message["provider_specific_fields"] = {
        **fields,
        "thinking_blocks": [b for b in fields["thinking_blocks"] if unless(b)],
    }
  return message


def marked(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
  """Returns the messages a Chat Completions call sends.

  For Claude, this is a copy whose system prompt and newest message carry
  `cache_control` (2 of Claude's 4 cache breakpoints), so every turn reads the
  conversation so far from the cache instead of paying for all of it again.
  The stored conversation stays as it is.

  Args:
    messages: The conversation so far.

  Returns:
    `messages` itself for other models, or the marked copy for Claude.
  """
  if not CACHE_MARK:
    return messages
  out = list(messages)
  for i in {0, len(out) - 1}:
    m, content = out[i], out[i].get("content")
    if isinstance(content, str) and content:
      out[i] = {
          **m,
          "content": [{
              "type": "text",
              "text": content,
              "cache_control": {"type": "ephemeral"},
          }],
      }
    else:
      out[i] = {**m, "cache_control": {"type": "ephemeral"}}
  return out


def response_input(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
  """Converts Chat Completions messages into Responses API input items.

  Assistant turns produced by the Responses API are replayed using their saved
  output items (including encrypted reasoning). Each function call takes its id
  and name from the turn's stored tool call, and its arguments as
  `parse_arguments` rewrote them.

  Args:
    messages: Conversation messages in Chat Completions format.

  Returns:
    The `input` list for a Responses API call.
  """
  items = []
  for m in messages:
    if m["role"] == "tool":
      items.append({
          "type": "function_call_output",
          "call_id": m["tool_call_id"],
          "output": m["content"],
      })
    elif m["role"] != "assistant":
      items.append({"role": m["role"], "content": m["content"]})
    elif "output_items" in m:
      calls = iter(m.get("tool_calls") or [])
      for item in m["output_items"]:
        call = None
        if item.get("type") == "function_call":
          call = next(calls, None)
        if call:
          item = {
              **item,
              "call_id": call["id"],
              "name": call["function"]["name"],
              "arguments": call["function"]["arguments"],
          }
        items.append(item)
    else:
      if m.get("content"):
        items.append({"role": "assistant", "content": m["content"]})
      items += [
          {
              "type": "function_call",
              "call_id": c["id"],
              "name": c["function"]["name"],
              "arguments": c["function"]["arguments"],
          }
          for c in m.get("tool_calls") or []
      ]
  return items


def chat_usage(usage: Any) -> Any:
  """Returns Responses API `usage` in the shape `record` and `report` read.

  Args:
    usage: A Responses API usage object, or None.

  Returns:
    An object with `prompt_tokens`, `completion_tokens` and
    `prompt_tokens_details.cached_tokens`, as Chat Completions reports them, or
    None.
  """
  if usage is None:
    return None
  details = getattr(usage, "input_tokens_details", None)
  return types.SimpleNamespace(
      prompt_tokens=usage.input_tokens or 0,
      completion_tokens=usage.output_tokens or 0,
      prompt_tokens_details=types.SimpleNamespace(
          cached_tokens=getattr(details, "cached_tokens", 0) or 0
      ),
  )


class MCPServer(taskbridge.MCPClient):
  """Client wrapper for a single task MCP server and its discovered tools."""

  def __init__(self, session: taskbridge.Session, spec: dict[str, Any]):
    super().__init__(session, spec["url"], client="custom-harness")
    self.name = spec["name"]
    self.tools: list[dict[str, Any]] = []

  async def start(self) -> None:
    """Initializes the MCP session and fetches the server's tool list."""
    await self.initialize()
    self.tools = await self.list_tools()

  async def call(self, name: str, arguments: dict[str, Any]) -> str:
    """Calls tool `name` on the MCP server and formats the result as text.

    Args:
      name: Unprefixed MCP tool name on this server.
      arguments: Tool input arguments dictionary.

    Returns:
      Formatted text output (prefixed with `error: ` if `isError` is set).
    """
    result = await self.call_tool(name, arguments)
    parts = []
    content = (
        result.get("content") if isinstance(result.get("content"), list) else []
    )
    for item in content:
      kind = item.get("type") if isinstance(item, dict) else None
      if kind == "text":
        parts.append(str(item.get("text", "")))
      elif kind == "resource":
        parts.append(json.dumps(item.get("resource"))[:TOOL_RESULT_CHARS])
      elif kind == "resource_link":  # its uri, name and mimeType
        parts.append(json.dumps(item)[:TOOL_RESULT_CHARS])
      else:
        parts.append(f"[{kind or 'unknown'} content not shown]")
    if not parts and result.get("structuredContent") is not None:
      parts.append(json.dumps(result["structuredContent"]))
    text = "\n".join(parts) or "(no content)"
    return f"error: {text}" if result.get("isError") else text


def zip_expectations(instruction: str) -> dict[str, list[str]]:
  """The files a task says to put in a zip deliverable.

  Reads a backticked `.zip` path and the backticked bare file names in the
  table rows (`| `name.ext` | ...`) of the next 30 lines, as in "Write these
  five files, then zip them (no enclosing folder) to `output/submission.zip`:"
  followed by a table of the files.

  Returns:
    {zip path as written in the task: [file names]}; only zips with 2+ names.
  """
  lines = (instruction or "").splitlines()
  found: dict[str, list[str]] = {}
  for i, line in enumerate(lines):
    zips = re.findall(r"`([^`\s]+\.zip)`", line)
    if not zips or "zip" not in line.lower().replace(zips[0].lower(), ""):
      continue
    names = []
    for row in lines[i + 1 : i + 31]:
      m = re.match(r"^\s*\|\s*`([^`/\s]+\.[A-Za-z0-9]{1,5})`\s*\|", row)
      if m and m.group(1) not in names and not m.group(1).endswith(".zip"):
        names.append(m.group(1))
    if len(names) >= 2:
      found.setdefault(zips[0], names)
  return found


def parse_checklist(text: str) -> tuple[int, list[str]]:
  """Reads the independent checker's verdicts.

  Accepts `PASS:`/`FAIL:` lines (bullets and bold allowed) and markdown table
  rows with a cell that starts with PASS or FAIL (the requirement in the
  cells before it, the evidence in that cell and after).

  Returns:
    (number of passed checks, failed checks as "requirement - evidence").
  """
  passed, failures = 0, []
  for raw in text.splitlines():
    line = raw.strip()
    if line.count("|") >= 2:
      cells = [c.strip().strip("*`_ ").strip() for c in line.strip("|").split("|")]
      hit = next(
          (i for i, c in enumerate(cells) if re.match(r"(PASS|FAIL)\b", c, re.I)),
          None,
      )
      if hit is None:
        continue
      if cells[hit][:4].upper() == "PASS":
        passed += 1
        continue
      need = " ".join(c for c in cells[:hit] if c and not c.isdigit())
      why = " ".join(
          [re.sub(r"^FAIL\W*", "", cells[hit], flags=re.I)] + cells[hit + 1:]
      ).strip(" -–—:")
      item = re.sub(r"[*`]", "", f"{need} - {why}" if need else why).strip(" -")
    else:
      m = re.match(r"^[\W\d]*?(PASS|FAIL)\b\W*(.*)$", line)
      if not m:
        continue
      if m.group(1) == "PASS":
        passed += 1
        continue
      item = re.sub(r"[*`]", "", m.group(2)).strip()
    if len(item) > 3:
      failures.append(item[:400])
  return passed, failures


class Reply:
  """Accumulates a streamed chat-completion response and its tool calls."""

  def __init__(self):
    self.text, self.reasoning, self.calls, self.usage, self.finish = (
        "",
        "",
        {},
        None,
        None,
    )
    self.extra = {}  # fields beyond DELTA_FIELDS, sent back with the message
    self._by_index, self._by_id, self._last = {}, {}, None

  def add_call(self, part: Any) -> None:
    """Adds one streamed tool-call delta to the accumulated calls.

    Groups deltas by `index`, or by `id` when an endpoint omits or reuses
    `index`. Deltas with neither continue the most recent call unless
    `_another_call` detects a new call boundary. Preserves provider-specific
    extra fields on both the call and its `function`.

    Args:
      part: Streamed tool-call delta object from a completion chunk.
    """
    index, call_id = (
        getattr(part, "index", None),
        getattr(part, "id", None) or "",
    )
    function = getattr(part, "function", None)
    name = (getattr(function, "name", None) or "") if function else ""
    key = self._by_index.get(index) if index is not None else None
    if (
        key is not None
        and call_id
        and self.calls[key]["id"] not in ("", call_id)
    ):
      key = None
    if (
        key is not None
        and not call_id
        and name
        and self._another_call(self.calls[key], name)
    ):
      key = None
    if key is None and call_id:
      key = self._by_id.get(call_id)
    if (
        key is None
        and index is None
        and not call_id
        and self._last is not None
        and not (name and self._another_call(self.calls[self._last], name))
    ):
      key = self._last
    if key is None:
      key = len(self.calls)
      self.calls[key] = {
          "id": "",
          "name": "",
          "arguments": "",
          "extra": {},
          "function_extra": {},
      }
    if index is not None:
      self._by_index[index] = key
    if call_id:
      self._by_id[call_id] = key
    call = self.calls[key]
    call["id"] = call["id"] or call_id
    call["name"] = call["name"] or name
    call["arguments"] += (
        (getattr(function, "arguments", None) or "") if function else ""
    )
    call["extra"] = merged(call["extra"], extra_fields(part, CALL_FIELDS))
    if function:
      call["function_extra"] = merged(
          call["function_extra"], extra_fields(function, FUNCTION_FIELDS)
      )
    self._last = key

  @staticmethod
  def _another_call(call: dict[str, Any], name: str) -> bool:
    """Checks whether a nameless-ID delta for `name` starts a new tool call.

    Returns `True` when `call` already has a function name and either `name`
    differs or `call["arguments"]` is already a complete JSON object.

    Args:
      call: Currently accumulating tool-call dictionary.
      name: Function name on the incoming delta.

    Returns:
      `True` if the delta begins a separate tool call, else `False`.
    """
    if not call["name"]:
      return False
    if name != call["name"]:
      return True
    try:
      return isinstance(json.loads(call["arguments"]), dict)
    except ValueError:
      return False

  def message(self) -> dict[str, Any]:
    """Builds the assistant message dict for the conversation history.

    Preserves provider-specific fields while stripping unsigned thinking blocks
    that Claude would reject.

    Returns:
      The formatted assistant message dictionary.
    """
    message = {**self.extra, "role": "assistant", "content": self.text or None}
    if self.calls:
      message["tool_calls"] = [
          {
              **c["extra"],
              "id": c["id"],
              "type": "function",
              "function": {
                  **c["function_extra"],
                  "name": c["name"],
                  "arguments": c["arguments"],
              },
          }
          for c in self.calls.values()
      ]
    if self.reasoning:
      message["reasoning_content"] = self.reasoning
    return drop_thinking(message, unless=signed)


class OutOfTime(Exception):  # pylint: disable=g-bad-exception-name
  """Raised when retrying a failed model call would exceed the time budget."""


class CutOff(asyncio.TimeoutError):  # pylint: disable=g-bad-exception-name
  """Raised when a streamed reply is cut off by its per-call deadline."""


class StreamBadRequest(openai.OpenAIError):  # pylint: disable=g-bad-exception-name
  """Raised when an SSE stream reports a non-retryable bad request error.

  OpenAI streams report errors via `type` and `code` strings (such as
  `invalid_request_error` or `context_length_exceeded`) instead of an HTTP 400
  status. Treating them as 400-equivalent allows `remedy()` to adjust the
  request rather than retrying it unchanged.
  """


# `type` or `code` values of an in-stream error that mark a bad request
BAD_REQUEST = frozenset({
    "invalid_request_error",
    "context_length_exceeded",
    "invalid_value",
    "invalid_prompt",
})


def stream_error(error: Any) -> openai.OpenAIError:
  """Classifies an in-stream error object as a bad request or a truncated stream.

  Args:
    error: Error object or dict reported inside an SSE stream.

  Returns:
    `StreamBadRequest` if the error type, code, or message indicates an invalid
    request or context overflow; otherwise `StreamCut` so the call is retried.
  """
  def field(name: str) -> Any:
    if isinstance(error, dict):
      return error.get(name)
    return getattr(error, name, None)

  message = str(field("message") or "")
  named = {field("type"), field("code")} & BAD_REQUEST
  if named or CONTEXT_FULL.search(message):
    return StreamBadRequest(message)
  return StreamCut(f"the stream reported an error: {message}")


class StreamCut(openai.OpenAIError):  # pylint: disable=g-bad-exception-name
  """Raised when an SSE stream ends before reporting a finish reason.

  Indicates a dropped connection, proxy timeout, or transient in-stream error.
  The partial response is discarded and the call is retried.
  """


class Agent:
  """Manages the conversation, tool execution, and context compaction loop."""

  def __init__(self, session: taskbridge.Session):
    self.session = session
    self.tools = list(TOOLS)
    self.mcp: dict[str, tuple[MCPServer, dict[str, Any]]] = {}
    self.messages: list[dict[str, Any]] = []
    self.prompt_tokens = 0
    # Each call asks for output_limit(): output_ceiling (MAX_OUTPUT_TOKENS,
    # lowered by shrink_output when the endpoint refuses that many), or less
    # when the context window has less room beside the prompt.
    self.output_ceiling = int(os.environ.get("MAX_OUTPUT_TOKENS", "32000"))
    self.context_window: int | None = None  # learned from a context-full error
    self.max_output = self.output_ceiling  # the limit the last call asked for
    # max_tokens once an endpoint refuses this one
    self.token_limit = "max_completion_tokens"
    # empty once an endpoint refuses it
    self.effort = {"reasoning_effort": EFFORT}
    # whether calls go to the Responses API rather than Chat Completions
    self.responses = MODEL.lower().startswith(RESPONSES_MODELS)
    self.finish_margin = FINISH_MARGIN_SEC
    # OCR results by (path, size), so a re-read costs nothing
    self.ocr_cache: dict[tuple[str, int], list[str]] = {}
    self.symbols_installed = False  # symbols.py written to SYMBOLS_PATH
    self.images_read: list[str] = []  # raster drawings read, in order

  async def run(self) -> str:
    """Runs the agent tool-calling loop until the task is complete.

    Returns:
      The final summary message produced by the agent.
    """
    mcp = await self.connect_mcp()
    left = self.session.time_left()
    # time kept for the final summary: FINISH_MARGIN_SEC, or a quarter of a
    # short task's time
    self.finish_margin = (
        FINISH_MARGIN_SEC
        if left is None
        else min(FINISH_MARGIN_SEC, max(left, 0) / 4)
    )
    self.messages = [
        {
            "role": "system",
            "content": SYSTEM.format(
                workdir=self.session.workdir,
                mcp=mcp,
                minutes=int(left / 60) if left else "unlimited",
            ),
        },
        {"role": "user", "content": self.session.instruction},
    ]
    # head: the text of an answer cut off at the output limit
    nudges, head = 0, ""
    missing_nudges = 0  # times sent back because a deliverable was missing
    invalid_nudges = 0  # times sent back because an output failed validation
    reviews = 0  # self-review rounds requested when finishing early
    worked = 0  # tool calls since the last review
    stalls = 0  # turns in a row without a tool call while time remains
    self.budget = self.session.time_left()  # seconds at the start
    checks = 0  # independent checks run when the agent claims to be done
    check_fails = 0  # failures the last independent check found
    empty_nudges = 0  # times sent back for ending with no file written
    self.last_summary = ""  # latest real (not give-up) summary text
    self.check_todo = []  # checker failures not yet given as a step
    # files newer than this marker are the agent's work (for independent_check)
    try:
      await self.session.exec(f"touch {START_MARKER}", timeout_sec=30)
    except taskbridge.TaskError:
      pass
    leaks = 0  # consecutive tool calls leaked as unreadable text
    self.leak_count = 0  # all tool calls the model wrote as text
    while True:
      left = self.session.time_left()
      if left is not None and left < self.finish_margin:
        return await self.finish("Time is almost up.")
      try:
        reply = await self.complete(head=head)
      except OutOfTime:
        return await self.finish(
            "Time is almost up, and the model is not answering."
        )
      # what it streamed is the answer if the summary call fails too
      except CutOff:
        return await self.finish("Time is almost up.")
      answer = None if reply.calls else harmony_answer(reply.text)
      hidden = (
          None
          if reply.calls or visible(reply.text)
          else reasoning_call(reply.reasoning)
      )
      if answer is not None:
        reply.text = answer  # a final-channel answer: drop the control tokens
      elif hidden:
        # the call was written into the reasoning channel: run it
        self.leak_count += 1
        leaks = 0
        await self.session.log(
            f"leaked tool call #{self.leak_count}: recovered {hidden[0]} from"
            " reasoning"
        )
        reply.calls = {
            0: {
                "id": f"leak_{self.leak_count}",
                "name": hidden[0],
                "arguments": json.dumps(hidden[1]),
                "extra": {},
                "function_extra": {},
            }
        }
        reply.text, reply.finish = "", "tool_calls"
      elif not reply.calls and HARMONY.search(reply.text):
        # a tool call leaked into the text: run it as a real call, or ask the
        # model to call the tool properly, instead of ending the task on it
        leak = leaked_call(reply.text)
        self.leak_count += 1
        leaks = 0 if leak else leaks + 1  # consecutive unreadable leaks
        await self.session.log(
            f"leaked tool call #{self.leak_count}: "
            + (
                f"recovered {leak[0]}"
                if leak
                else f"unreadable {reply.text[:160]!r}"
            )
        )
        if leak:
          reply.calls = {
              0: {
                  "id": f"leak_{self.leak_count}",
                  "name": leak[0],
                  "arguments": json.dumps(leak[1]),
                  "extra": {},
                  "function_extra": {},
              }
          }
          reply.text, reply.finish = "", "tool_calls"
        elif leaks <= MAX_LEAK_RETRIES:
          self.messages.append({
              "role": "user",
              "content": (
                  "Your last reply put a tool call in the message text, so it"
                  " did not run. Call the tool through the function-calling"
                  " interface, or, if the task is done, answer with your"
                  " summary of the deliverables."
              ),
          })
          continue
      arguments = [parse_arguments(call) for call in reply.calls.values()]
      if reply.text or reply.calls:
        # A turn with neither (its output went to hidden reasoning, or a content
        # filter stopped it) is not sent back: endpoints refuse an assistant
        # message with null content and no tool calls.
        self.messages.append(reply.message())
      text = visible(head + reply.text)
      if text and not GIVE_UP.search(text[:300]) and len(text) >= 150:
        self.last_summary = text  # the latest real summary of the work
      text = self.final_text(text)
      if text:
        self.session.final_message = text
      if not reply.calls:
        if visible(reply.text) and reply.finish == "length":
          # cut off at the output limit: ask for the rest, and reset the
          # empty-turn count
          nudges, head = 0, head + reply.text
          self.messages.append({
              "role": "user",
              "content": (
                  f"Your reply was cut off at the {self.max_output}-token"
                  " output limit. Continue where it stopped, and put long"
                  " content in files with write_file rather than in a reply."
              ),
          })
          continue
        if visible(reply.text) and missing_nudges < MAX_MISSING_NUDGES:
          missing = await self.missing_deliverables()
          if missing:
            missing_nudges += 1
            await self.session.log(f"deliverables missing: {missing}")
            self.messages.append({
                "role": "user",
                "content": (
                    "Not done yet: the task's deliverable "
                    + ", ".join(f"`{p}`" for p in missing)
                    + " does not exist. Write it now with your tools (an"
                    " imperfect complete version earns partial credit), check"
                    " it, then answer with your summary."
                ),
            })
            continue
        if (
            visible(reply.text) or worked >= MIN_WORK_FOR_REVIEW
        ) and invalid_nudges < MAX_INVALID_NUDGES:
          # also after a stretch of work that ends in an empty turn: models
          # that never write a visible answer would otherwise never be checked
          problems = await self.invalid_outputs()
          if problems:
            invalid_nudges, worked = invalid_nudges + 1, 0
            await self.session.log(f"invalid outputs: {problems[:600]!r}")
            self.messages.append({
                "role": "user",
                "content": (
                    "Not done yet: a check of your output files found"
                    " problems, and a file that fails validation or holds"
                    " placeholders is scored zero:\n" + problems + "\nDo the"
                    " actual work the task asks for (read the drawings and"
                    " documents, count, calculate), fix the script that writes"
                    " these files, re-run it, check again, then answer with"
                    " your summary."
                ),
            })
            continue
        left = self.session.time_left()
        early = (
            left is not None
            and bool(self.budget)
            and left > self.budget * REVIEW_WHILE_LEFT
        )
        if (
            early
            and reviews < MAX_REVIEWS
            and (
                worked >= MIN_WORK_FOR_REVIEW
                or (visible(reply.text) and worked >= MIN_WORK_AFTER_ANSWER)
            )
        ):
          # a visible answer claims completion: review it (the work minimum
          # keeps empty, half-thought turns from using up the reviews)
          # claims to be done after real work, with time to spare: review
          # against the task and improve
          reviews, worked, stalls, nudges = reviews + 1, 0, 0, 0
          await self.session.log(
              f"review round {reviews}: {int(left // 60)} of"
              f" {int(self.budget // 60)} minutes left"
          )
          self.messages.append({
              "role": "user",
              "content": REVIEW_PROMPT.format(
                  minutes=int(left // 60),
                  round=reviews,
                  rounds=MAX_REVIEWS,
                  focus=REVIEW_FOCUS[(reviews - 1) % len(REVIEW_FOCUS)],
              ),
          })
          continue
        if early and visible(reply.text) and checks < MAX_CHECKS:
          # the agent says it is done with time left: have an independent
          # checker (fresh context: only the task and the files) test the
          # deliverables against the task's requirements; its failures are
          # the next concrete step (a model reviewing its own work in its own
          # context tends to accept it)
          checks += 1
          failures, passed = await self.independent_check(), self.check_passed
          if failures and len(failures) >= check_fails > 0:
            # no fewer failures than the last check: the checker is noisy or
            # the agent cannot fix them; more lists only discourage it
            await self.session.log(
                f"independent check {checks}: {len(failures)} failed, not"
                f" fewer than {check_fails}: no more checks"
            )
            # its items become stall steps, one at a time
            self.check_todo = failures
            checks, failures = MAX_CHECKS, []
          else:
            self.check_todo = failures[CHECK_FEEDBACK_ITEMS:]
          check_fails = len(failures) or check_fails
          if not self.check_todo or failures:
            await self.session.log(
                f"independent check {checks}: "
                + (f"{len(failures)} failed" if failures else "passed or unavailable")
            )
          if failures:
            stalls, nudges, worked = 0, 0, 0
            self.messages.append({
                "role": "user",
                "content": CHECK_FEEDBACK.format(
                    minutes=int(left // 60),
                    passed=passed,
                    total=passed + len(failures),
                    failures="\n".join(
                        f"- {f}" for f in failures[:CHECK_FEEDBACK_ITEMS]
                    ),
                ),
            })
            continue
        if early and stalls < MAX_STALLS and not (
            visible(reply.text) and reviews >= MAX_REVIEWS
        ):
          # (a final answer after every review round is accepted)
          # a turn without tools early on: keep it working, but end the run
          # after MAX_STALLS such turns in a row
          stalls, nudges = stalls + 1, 0
          await self.session.log(
              f"stall {stalls}: {int(left // 60)} min left;"
              f" text={reply.text[:200]!r} reasoning=...{reply.reasoning[-300:]!r}"
          )
          self.messages.append({
              "role": "user",
              "content": CONTINUE_PROMPT.format(
                  minutes=int(left // 60),
                  step=self.stall_step(stalls),
              ),
          })
          continue
        if (
            left is not None
            and left > MISSING_GUARD_SEC
            and await self.missing_deliverables()
        ):
          # never end early without the named deliverable: keep asking for it
          stalls, nudges = 0, 0
          await self.session.log("ending without the deliverable: sent back")
          self.messages.append({
              "role": "user",
              "content": (
                  "The task's deliverable file does not exist yet, so this"
                  " run would score zero. Use your tools now to write it at"
                  " exactly the path the task gives (re-run your script, or"
                  " package what you have), then check it exists."
              ),
          })
          continue
        if (
            left is not None
            and left > MISSING_GUARD_SEC
            and empty_nudges < MAX_EMPTY_NUDGES
            and not await self.wrote_anything()
        ):
          # tasks that name only an output folder escape the deliverable
          # check: never end early with no file written at all
          empty_nudges, stalls, nudges = empty_nudges + 1, 0, 0
          await self.session.log(
              f"ending with no file written: sent back ({empty_nudges})"
          )
          self.messages.append({
              "role": "user",
              "content": NOTHING_WRITTEN_PROMPT.format(minutes=int(left // 60)),
          })
          continue
        if visible(reply.text) or nudges >= 2:
          final = text or self.session.final_message
          if not final:
            # never end without a final message: graders read it
            final = await self.finish("You have not given a final message.")
          return final
        nudges += 1  # only consecutive empty turns end the run
        self.messages.append({
            "role": "user",
            "content": (
                "Continue the task; when it is done, answer with "
                "your summary of the deliverables."
            ),
        })
        continue
      nudges, head = 0, ""
      worked, stalls = worked + len(reply.calls), 0
      for call, args in zip(reply.calls.values(), arguments):
        result = (
            await self.run_tool(call["name"], args)
            if isinstance(args, dict)
            else args
        )
        if reply.finish == "length" and isinstance(args, str):
          result += (
              f" Your reply hit the {self.max_output}-token output limit; write"
              " large files in parts."
          )
        self.messages.append(
            {"role": "tool", "tool_call_id": call["id"], "content": result}
        )
      left = self.session.time_left()
      if left is not None:
        self.messages[-1]["content"] += f"\n[{int(left // 60)} minutes left]"
      if self.prompt_tokens > self.compact_at():
        await self.compact()

  async def deliverable_texts(self, limit_chars: int = CHECK_DELIVERABLE_CHARS) -> str:
    """The text of the files the agent wrote, for the independent checker.

    Files under the working directory and the deliverable folders that are
    newer than START_MARKER (scripts last, since the grader reads documents),
    each extracted like read_file does, cut to share `limit_chars`.

    Returns:
      "=== <path>\\n<text>" blocks, or "" when no files were written.
    """
    roots = {self.session.workdir}
    for m in DELIVERABLE.finditer(self.session.instruction or ""):
      p = m.group(1)
      roots.add(p.rstrip("/") if p.endswith("/") else posixpath.dirname(p))
    find = " ".join(shlex.quote(r) for r in sorted(roots))
    try:
      result = await self.session.exec(
          f"find {find} -maxdepth 6 -type f -newer {START_MARKER} -size -20M"
          " -not -path '*/.*' -not -path '*/__pycache__/*' 2>/dev/null | sort -u | head -40",
          timeout_sec=60,
      )
    except taskbridge.TaskError:
      return ""
    paths = [p for p in (result.get("output") or "").split("\n") if p.strip()]
    paths = [p for p in paths if posixpath.splitext(p)[1].lower() not in IMAGES]
    paths.sort(key=lambda p: (p.endswith((".py", ".sh", ".log")), p))
    paths = paths[:CHECK_MAX_FILES]
    if not paths:
      return ""
    share = max(2000, limit_chars // len(paths))
    blocks = []
    for p in paths:
      try:
        text = await self.read_file(p)
      except Exception as exc:  # one unreadable file must not stop the check
        text = f"(could not read: {exc})"
      cut = (
          f"\n[... {len(text) - share} more characters of this file not shown:"
          " do not FAIL anything that could be in the part not shown]"
          if len(text) > share
          else ""
      )
      blocks.append(f"=== {p}\n{text[:share]}{cut}")
    return "\n\n".join(blocks)

  async def written_output_folders(self) -> set[str]:
    """Folders where this run wrote a deliverable-type file.

    Some tasks name the deliverable only in a data file (an `agent_view.json`
    saying `"deliverable": "submission/model.ifc"`), so the instruction gives
    the gate no folder: it then never checked the IFC the grader rejected.
    Files newer than START_MARKER with an output extension, under the working
    directory, give the folders; the working directory itself and /tmp are left
    out (the gate walks 3 levels below each folder).

    Returns:
      Up to 8 folder paths, or an empty set when the search cannot run.
    """
    workdir = self.session.workdir.rstrip("/")
    if not workdir:
      return set()  # never search the whole container
    exts = " -o ".join(f"-name '*.{e}'" for e in OUTPUT_EXTS)
    try:
      result = await self.session.exec(
          f"test -e {START_MARKER} || exit 3; find {shlex.quote(workdir)} -maxdepth 5"
          f" -type f \\( {exts} \\) -newer {START_MARKER} -not -path '*/.*'"
          " 2>/dev/null | head -200",
          timeout_sec=60,
      )
    except taskbridge.TaskError:
      return set()
    if result.get("exit_code") not in (0, None):
      return set()
    folders = set()
    for line in (result.get("output") or "").splitlines():
      d = posixpath.dirname(line.strip())
      scratch = d.startswith("/tmp/") and not workdir.startswith("/tmp/")
      if d and d.rstrip("/") not in (workdir, "") and not scratch:
        folders.add(d)
    return set(sorted(folders)[:8])

  async def wrote_anything(self) -> bool:
    """Whether any file under the working directory or the deliverable
    folders changed since the task started (START_MARKER).

    Returns True when the check cannot run, so it never blocks an ending.
    """
    roots = {self.session.workdir}
    for m in DELIVERABLE.finditer(self.session.instruction or ""):
      p = m.group(1)
      roots.add(p.rstrip("/") if p.endswith("/") else posixpath.dirname(p))
    find = " ".join(shlex.quote(r) for r in sorted(roots))
    try:
      result = await self.session.exec(
          f"test -e {START_MARKER} || exit 3; find {find} -type f -newer"
          f" {START_MARKER} -not -path '*/.*' 2>/dev/null | head -1",
          timeout_sec=60,
      )
    except taskbridge.TaskError:
      return True
    if result.get("exit_code") not in (0, None):
      return True
    return bool((result.get("output") or "").strip())

  async def independent_check(self) -> list[str]:
    """Checks the deliverables against the task in a fresh context.

    One model call that sees only the task instruction and the text of the
    files the agent wrote (not the agent's reasoning or claims) breaks the
    task into yes/no requirements and marks each with evidence. Research on
    agent verification finds a separate checker more reliable than asking
    the working agent to review itself.

    Returns:
      The failed requirements as short strings (empty when all passed or the
      check could not run).
    """
    self.check_passed = 0
    files = await self.deliverable_texts()
    if not files:
      return ["No output files were written since the task started: write the deliverables."]
    messages = [
        {"role": "system", "content": CHECK_SYSTEM},
        {
            "role": "user",
            "content": (
                "TASK GIVEN TO THE ENGINEER:\n"
                + (self.session.instruction or "")[:CHECK_TASK_CHARS]
                + "\n\nFILES THE ENGINEER DELIVERED:\n" + files
            ),
        },
    ]
    passed, failures = 0, []
    for attempt in (1, 2):  # a reply with no verdicts gets one retry
      try:
        reply = await self.ask_checker(messages)
        await self.report(reply)
      except Exception as exc:  # the check is optional: never fail the run on it
        await self.session.log(
            f"independent check failed to run: {str(exc)[:200]}"
        )
        return []
      # gpt-oss often leaves the answer in its reasoning with empty text
      text = visible(reply.text) or reply.reasoning or ""
      passed, failures = parse_checklist(text)
      await self.session.log(
          f"independent check (attempt {attempt}): {passed} pass,"
          f" {len(failures)} fail, finish={reply.finish}, text"
          f" {len(reply.text)} chars, reasoning {len(reply.reasoning)} chars;"
          f" {text[:200]!r}"
      )
      if passed or failures:
        break
    self.check_passed = passed
    return failures[:CHECK_MAX_FAILURES]

  async def ask_checker(self, messages: list[dict[str, Any]]) -> Reply:
    """One plain model call for the independent checker.

    No tools are offered: with the agent's tools listed and tool_choice
    "none", gpt-oss tended to end with reasoning only and no answer.

    Returns:
      The reply (text, reasoning, usage, finish reason).

    Raises:
      OutOfTime: If too little time is left for a check.
      openai.OpenAIError, asyncio.TimeoutError: If the call fails.
    """
    left = self.session.time_left()
    limit = CHECK_TIMEOUT_SEC if left is None else min(
        CHECK_TIMEOUT_SEC, left - self.finish_margin - 120
    )
    if limit < 60:
      raise OutOfTime("too little time left for an independent check")
    resp = await asyncio.wait_for(
        client.chat.completions.create(
            model=MODEL,
            messages=messages,
            **self.effort,
            **{self.token_limit: CHECK_MAX_TOKENS},
        ),
        timeout=limit,
    )
    reply = Reply()
    choice = resp.choices[0]
    reply.text = choice.message.content or ""
    reply.reasoning = (
        getattr(choice.message, "reasoning_content", None)
        or getattr(choice.message, "reasoning", None)
        or ""
    )
    reply.finish, reply.usage = choice.finish_reason, resp.usage
    return reply

  async def missing_deliverables(self) -> list[str]:
    """Lists deliverable files named in the instruction that do not exist yet.

    Reads paths the instruction gives as "deliverable ... `<path>`" (files
    only; folders are skipped) and checks them in the task container.

    Returns:
      The missing deliverable paths, possibly empty.
    """
    paths = []
    for match in DELIVERABLE.finditer(self.session.instruction or ""):
      path = match.group(1)
      if path.endswith("/") or path in paths:
        continue
      paths.append(path)
    missing = []
    for path in paths:
      try:
        result = await self.session.exec(
            f"test -s {shlex.quote(path)}", timeout_sec=30
        )
      except taskbridge.TaskError:
        continue
      if result.get("exit_code") not in (0, None):
        missing.append(path)
    return missing

  async def invalid_outputs(self) -> str:
    """Validates the output files in the task's output folders.

    The folders are those of the deliverables the instruction names, plus any
    `output` folder it mentions or that exists under the working directory.
    `VALIDATE_SCRIPT` checks IFC (schema and EXPRESS rules), DXF, xlsx, JSON,
    CSV and zip files with the container's own python3 and libraries.

    Returns:
      A report of the files that failed, or an empty string.
    """
    instruction = self.session.instruction or ""
    folders = {
        posixpath.dirname(m.group(1).rstrip("/"))
        if not m.group(1).endswith("/")
        else m.group(1).rstrip("/")
        for m in DELIVERABLE.finditer(instruction)
    }
    folders |= {
        m.group(1)
        for m in re.finditer(r"`(/[^`\s]*?/output)/?[^`\s]*`", instruction)
    }
    folders.add(posixpath.join(self.session.workdir, "output"))
    folders |= await self.written_output_folders()
    try:
      result = await self.session.exec(
          f"python3 - {' '.join(shlex.quote(f) for f in sorted(folders))}"
          f" <<'PLE_VALIDATE'\n{VALIDATE_SCRIPT}\nPLE_VALIDATE",
          timeout_sec=300,
      )
    except taskbridge.TaskError:
      return ""
    output = (result.get("output") or "").strip()
    output = "\n".join(
        part for part in (output, await self.zip_problems()) if part
    )
    return output[:4000] if "INVALID" in output else ""

  async def zip_problems(self) -> str:
    """Reports zip deliverables that lack files the task says to zip.

    Returns:
      "INVALID <zip>: ..." lines, or "" (also when the zip does not exist yet:
      missing_deliverables covers that).
    """
    lines = []
    for path, names in zip_expectations(self.session.instruction).items():
      full = self.path(path) if not path.startswith("/") else path
      try:
        result = await self.session.exec(
            "python3 -c 'import sys,zipfile;"
            " print(\"\\n\".join(zipfile.ZipFile(sys.argv[1]).namelist()))'"
            f" {shlex.quote(full)}",
            timeout_sec=60,
        )
      except taskbridge.TaskError:
        continue
      if result.get("exit_code") not in (0, None):
        continue
      members = {
          posixpath.basename(m.strip())
          for m in (result.get("output") or "").splitlines()
      }
      missing = [n for n in names if n not in members]
      if missing:
        lines.append(
            f"INVALID {full}: the task says to zip {', '.join(names)}, but the"
            f" zip lacks {', '.join(missing)}: add them (write them first if"
            " needed) and re-create the zip"
        )
    return "\n".join(lines)

  async def finish(self, why: str) -> str:
    """Prompts the model for a final summary without tools when time is up.

    Args:
      why: Reason string prepended to the wrap-up prompt.

    Returns:
      The final summary text, falling back to `self.session.final_message`.
    """
    self.messages.append({
        "role": "user",
        "content": (
            f"{why} Stop working now and answer with your final "
            "summary: what you delivered, where, and the key results."
        ),
    })
    left = self.session.time_left()
    # the summary call gets taskbridge.time_share(left, 30) seconds, and at
    # least 5
    reserve = (
        0 if left is None else left - max(5, taskbridge.time_share(left, 30))
    )
    try:
      text = visible(
          (
              await self.complete(tool_choice="none", reserve=reserve, head="")
          ).text
      )
    except (CutOff, openai.OpenAIError, OutOfTime):
      text = ""
    return self.final_text(text) or self.session.final_message

  def final_text(self, text: str) -> str:
    """`text`, or the last real summary when `text` only gives up.

    gpt-oss sometimes ends a long run with "I cannot complete this task" while
    its files are written; graders read the final message, so a give-up never
    replaces a summary of the delivered work.
    """
    if text and GIVE_UP.search(text[:300]) and getattr(self, "last_summary", ""):
      return self.last_summary
    return text

  async def connect_mcp(self) -> str:
    """Connects to the task's MCP servers and registers their tools.

    Exposes a small set of MCP tools directly as OpenAI functions; for larger
    tool sets, lists their names in the system prompt and exposes `mcp_find`
    and `mcp_call`.

    Returns:
      The system-prompt section describing the available MCP tools.
    """
    for spec in self.session.mcp_servers:
      server = MCPServer(self.session, spec)
      try:
        await server.start()
      except (taskbridge.TaskError, RuntimeError, ValueError) as exc:
        await self.session.log(f"MCP server {server.name} unavailable: {exc}")
        continue
      for t in server.tools:
        name = re.sub(r"[^A-Za-z0-9_-]", "_", f"{server.name}__{t['name']}")
        self.mcp[unique_name(name, self.mcp)] = (server, t)
      await self.session.log(
          f"MCP server {server.name}: {len(server.tools)} tools"
      )
    if not self.mcp:
      return ""
    functions = [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": (t.get("description") or t["name"])[:1024],
                "parameters": (
                    {
                        k: v
                        for k, v in (t.get("inputSchema") or {}).items()
                        if k != "$schema"
                    }
                    or {"type": "object", "properties": {}}
                ),
            },
        }
        for name, (_, t) in self.mcp.items()
    ]
    if (
        len(json.dumps(functions)) <= DIRECT_MCP_CHARS
        and len(self.tools) + len(functions) <= MAX_TOOLS
    ):
      self.tools += functions
      return MCP_DIRECT
    self.tools += MCP_TOOLS
    servers: dict[str, list[str]] = {}
    for name, (server, _) in self.mcp.items():
      servers.setdefault(server.name, []).append(name)
    return MCP_CATALOG.format(
        catalog="\n".join(
            f"{s}: {', '.join(names)}" for s, names in servers.items()
        )
    )

  def find_mcp(self, query: str) -> str:
    """Finds MCP tools matching `query` and formats their schemas.

    Returns as many matching tool schemas as fit within `TOOL_RESULT_CHARS`
    (always at least one, without truncating any individual schema).

    Args:
      query: Tool name or search keywords.

    Returns:
      Formatted descriptions and JSON parameter schemas of matching tools.
    """
    words = [w for w in re.split(r"[^a-z0-9]+", query.lower()) if w]

    def score(item):
      name, (_, t) = item
      text = f"{name} {t.get('description') or ''}".lower()
      return (
          (query == name) * 100
          + sum(w in name.lower() for w in words) * 3
          + sum(w in text for w in words)
      )

    best = [
        item
        for item in sorted(self.mcp.items(), key=score, reverse=True)[:8]
        if score(item) > 0
    ]
    if not best:
      return (
          f"no tool matches {query!r}; the names are listed in the system"
          " prompt"
      )
    found = [
        f"{name}: {(t.get('description') or '')[:400]}\nparameters:"
        f" {json.dumps(t.get('inputSchema') or {})}"
        for name, (_, t) in best
    ]
    while len(found) > 1 and len("\n\n".join(found)) > TOOL_RESULT_CHARS:
      found.pop()
    return "\n\n".join(found)

  async def complete(
      self,
      tool_choice: str = "auto",
      reserve: float | None = None,
      head: str | None = None,
  ) -> Reply:
    """Streams one model completion with retries and context-limit recovery.

    Stops streaming `reserve` seconds before the task deadline. Automatically
    adapts token limit parameters, shrinks output ceilings, or compacts the
    conversation when the endpoint reports a context-length error.

    Args:
      tool_choice: OpenAI `tool_choice` value (`"auto"` or `"none"`).
      reserve: Seconds before the task deadline at which to cut off the call.
      head: Prefix text from a prior length-truncated reply, if continuing.

    Returns:
      The completed `Reply` object.

    Raises:
      OutOfTime: If a transient error occurs and there is not enough time left
        to wait and retry.
      CutOff: If the response is still streaming when `reserve` is reached.
      openai.APIError: If a non-retryable API error occurs or retries are
        exhausted.
      StreamCut: If every stream, retries included, ends without a finish
        reason.
    """
    reserve = self.finish_margin if reserve is None else reserve
    waits = iter(RETRY_WAITS)
    outage = None  # when this run of failures started
    while True:
      try:
        reply = await self.stream(self.messages, tool_choice, reserve, head)
        if reply.finish is None:
          raise StreamCut("the stream ended without a finish reason")
        await self.record(reply)
        return reply
      except openai.APIStatusError as exc:
        if exc.status_code == 400 and await self.remedy(str(exc)):
          continue
        if not (exc.status_code in (408, 409, 429) or exc.status_code >= 500):
          raise
        failure = exc
      except StreamBadRequest as exc:
        if await self.remedy(str(exc)):
          continue
        raise
      # a connection error, a timeout, or a stream that errored or ended early
      except (openai.APIError, StreamCut) as exc:
        failure = exc
      outage = outage or time.monotonic()
      # after the listed waits, keep retrying at the last interval through an
      # outage of up to MAX_OUTAGE_SEC (a network blip must not end a long task)
      wait = next(waits, None)
      if wait is None and time.monotonic() - outage < MAX_OUTAGE_SEC:
        wait = RETRY_WAITS[-1]
      if wait is None:
        raise failure
      left = self.session.time_left()
      if left is not None and left - wait < reserve:
        await self.session.log(
            f"model call failed ({str(failure)[:300]}); no time left to wait"
            f" {wait}s"
        )
        raise OutOfTime(str(failure)[:300]) from failure
      await self.session.log(
          f"model call failed ({str(failure)[:300]}); again in {wait}s"
      )
      await asyncio.sleep(wait)

  async def remedy(self, error: str) -> bool:
    """Adjusts request parameters for the next call after a bad request.

    Args:
      error: The error message returned by a 400 response or stream failure.

    Returns:
      True if the request parameters were adjusted and the call can be retried.
    """
    if CONTEXT_FULL.search(error):
      # The conversation does not fit. Try in this order:
      # 1. fewer output tokens, when the error shows that alone makes room
      #    (restored as the prompt shrinks);
      # 2. compact() what the model has already read;
      # 3. fewer output tokens anyway, when the error did not give the
      #    prompt's size;
      # 4. cut_unread(), the tool results the model has not read yet.
      sent, measured = self.max_output, self.learn_context(error)
      if (
          measured
          and self.room() >= MIN_OUTPUT
          and self.output_limit() < sent
      ):
        return True
      return bool(
          await self.compact(force=True)
          or (not measured and self.output_limit() < sent)
          or self.cut_unread()
      )
    return (
        self.use_responses(error)
        or self.use_max_tokens(error)
        or self.drop_effort(error)
        or self.shrink_output(error)
    )

  def use_responses(self, error: str) -> bool:
    """Switches to the Responses API if a Chat Completions 400 points there.

    Args:
      error: Error message string from a 400 `APIStatusError`.

    Returns:
      `True` if calls now go to the Responses API.
    """
    if self.responses or not RESPONSES_ONLY.search(error):
      return False
    self.responses = True
    return True

  def use_max_tokens(self, error: str) -> bool:
    """Switches to `max_tokens` if `error` rejects `max_completion_tokens`.

    Args:
      error: Error message string from a 400 `APIStatusError`.

    Returns:
      `True` if the token limit parameter was switched to `max_tokens`.
    """
    if (
        self.token_limit != "max_completion_tokens"
        or "max_completion_tokens" not in error
        or not UNSUPPORTED.search(error)
    ):
      return False
    self.token_limit = "max_tokens"
    return True

  def drop_effort(self, error: str) -> bool:
    """Stops sending `reasoning_effort` once an endpoint refuses it.

    A model without reasoning, or a server that does not know the parameter,
    answers `400` naming it (`reasoning.effort` on the Responses API).

    Args:
      error: Error message string from a 400 `APIStatusError`.

    Returns:
      `True` if `reasoning_effort` was being sent and is now dropped.
    """
    if not self.effort or not re.search(r"reasoning[._]effort", error):
      return False
    self.effort = {}
    return True

  def shrink_output(self, error: str) -> bool:
    """Lowers `output_ceiling` when `error` indicates a smaller output limit.

    Args:
      error: Error message string from a 400 `APIStatusError`.

    Returns:
      `True` if `output_ceiling` was reduced, else `False`.
    """
    if UNSUPPORTED.search(error):
      return False
    limit = re.search(r"(\d+)\s*\(exclusive\)", error)
    stated = re.search(
        r"at most (\d+)|(\d+), which is the maximum|maximum (?:allowed"
        r" )?(?:number of )?(?:output|"
        r"completion) tokens (?:is |of )?(\d+)",
        error,
        re.I,
    )
    if limit:
      new = int(limit.group(1)) - 1
    elif stated:
      new = int(next(g for g in stated.groups() if g))
    elif re.search(
        r"max_?(completion_)?tokens|maxOutputTokens|output tokens", error, re.I
    ):
      new = self.max_output // 2
    else:
      return False
    if new >= self.max_output or new < MIN_OUTPUT:
      return False
    self.output_ceiling = new
    return True

  def learn_context(self, error: str) -> bool:
    """Extracts context window and prompt token counts from `error`.

    Args:
      error: Error message string from a context-length `APIStatusError`.

    Returns:
      `True` if both `context_window` and `prompt_tokens` are now known.
    """
    window, prompt = WINDOW_RE.search(error), PROMPT_RE.search(error)
    if window:
      self.context_window = int(next(g for g in window.groups() if g))
    if prompt:
      self.prompt_tokens = int(next(g for g in prompt.groups() if g))
    return bool(prompt and self.context_window)

  def room(self) -> int | None:
    """Returns remaining output token capacity in the known context window.

    Returns:
      Available tokens beside the prompt, or `None` if the window size is
      unknown.
    """
    return (
        self.context_window - self.prompt_tokens - CONTEXT_MARGIN
        if self.context_window
        else None
    )

  def output_limit(self) -> int:
    """Computes the max output tokens to request on the next completion call.

    Returns:
      `output_ceiling`, clamped down to `room()` when known (never below
      `MIN_OUTPUT`).
    """
    room = self.room()
    return (
        self.output_ceiling
        if room is None
        else max(MIN_OUTPUT, min(self.output_ceiling, room))
    )

  def compact_at(self) -> int:
    """Returns the prompt token threshold at which to trigger compaction.

    Returns:
      `COMPACT_AT_TOKENS`, or a lower threshold when the known context window
      requires more room for output.
    """
    if not self.context_window:
      return COMPACT_AT_TOKENS
    room = min(self.output_ceiling, self.context_window // 2)
    return max(
        self.context_window // 4,
        min(COMPACT_AT_TOKENS, self.context_window - room - CONTEXT_MARGIN),
    )

  def estimate_prompt_tokens(self) -> int:
    """Estimates prompt token count at four JSON characters per token.

    Skips `output_items`, which repeat a Responses API turn's text and calls
    plus encrypted reasoning whose length does not track its token count.

    Returns:
      Estimated number of tokens in `self.messages`.
    """
    return (
        sum(
            len(json.dumps({k: v for k, v in m.items() if k != "output_items"}))
            for m in self.messages
        )
        // 4
    )

  async def stream(
      self,
      messages: list[dict[str, Any]],
      tool_choice: str,
      reserve: float,
      head: str | None = None,
  ) -> Reply:
    """Streams a single chat completion call up to `reserve` seconds before end.

    If `head` is provided and the stream is cut off or cancelled, updates
    `self.session.final_message` with `visible(head + reply.text)`.

    Args:
      messages: Conversation message list to send.
      tool_choice: OpenAI `tool_choice` setting (`"auto"` or `"none"`).
      reserve: Seconds to hold back before the session deadline.
      head: Prefix text from an earlier truncated response, or `None`.

    Returns:
      The accumulated `Reply` instance.

    Raises:
      CutOff: If the stream times out at `left - reserve`.
      asyncio.CancelledError: If the task is cancelled during streaming.
    """
    left = self.session.time_left()
    self.max_output = self.output_limit()
    reply = Reply()

    async def read():
      if self.responses:
        await self.respond(reply, messages, tool_choice)
        return
      stream = await client.chat.completions.create(
          model=MODEL,
          messages=marked(messages),
          tools=self.tools,
          tool_choice=tool_choice,
          stream=True,
          stream_options={"include_usage": True},
          **self.effort,
          **{self.token_limit: self.max_output},
      )
      async for chunk in stream:
        reply.usage = chunk.usage or reply.usage
        if not chunk.choices:
          continue
        delta = chunk.choices[0].delta
        reply.finish = chunk.choices[0].finish_reason or reply.finish
        reply.text += delta.content or ""
        reply.reasoning += (
            getattr(delta, "reasoning_content", None)
            or getattr(delta, "reasoning", None)
            or ""
        )
        reply.extra = merged(reply.extra, extra_fields(delta, DELTA_FIELDS))
        for part in delta.tool_calls or []:
          reply.add_call(part)

    try:
      await asyncio.wait_for(read(), None if left is None else left - reserve)
    except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
      if head is not None:
        self.session.final_message = (
            visible(head + reply.text) or self.session.final_message
        )
      if isinstance(exc, asyncio.CancelledError):
        raise
      raise CutOff() from None
    except openai.APIError as exc:
      # the SDK raises an error sent inside a chat stream as an APIError
      said = {
          "message": getattr(exc, "message", None) or str(exc),
          "type": getattr(exc, "type", None),
          "code": getattr(exc, "code", None),
      }
      if isinstance(exc, openai.APIStatusError) or isinstance(
          stream_error(said), StreamCut
      ):
        raise
      raise StreamBadRequest(said["message"]) from exc
    for n, call in reply.calls.items():
      call["id"] = call["id"] or f"call_{n}_{len(self.messages)}"
      # some open models leak chat-template tokens into it
      call["name"] = call["name"].split("<|")[0].strip()
    return reply

  async def respond(
      self, reply: Reply, messages: list[dict[str, Any]], tool_choice: str
  ) -> None:
    """Streams a single Responses API call into `reply`.

    Keeps the conversation in Chat Completions format and converts it on each
    call via `response_input`. Because `store=False`, each response's output
    items (including encrypted reasoning) are saved and echoed back on
    subsequent turns. If the stream ends before `response.completed` or
    `response.incomplete`, `reply.finish` remains `None` so the call is retried.

    Args:
      reply: The `Reply` to populate as events arrive.
      messages: Conversation message list to send.
      tool_choice: `"auto"` or `"none"`.

    Raises:
      StreamCut: If the stream reports a transient error.
      StreamBadRequest: If the stream reports a non-retryable bad request.
    """
    effort = self.effort.get("reasoning_effort")
    stream = await client.responses.create(
        model=MODEL,
        input=response_input(messages),
        tools=[
            {"type": "function", **t["function"], "strict": False}
            for t in self.tools
        ],
        tool_choice=tool_choice,
        stream=True,
        store=False,
        include=["reasoning.encrypted_content"],
        max_output_tokens=self.max_output,
        **({"reasoning": {"effort": effort}} if effort else {}),
    )
    async for event in stream:
      kind = getattr(event, "type", "")
      if kind == "response.output_text.delta":
        reply.text += event.delta or ""
      elif kind in ("error", "response.failed"):
        raise stream_error(
            getattr(getattr(event, "response", None), "error", None) or event
        )
      elif kind in ("response.completed", "response.incomplete"):
        done = event.response
        items = [i.model_dump(exclude_none=True) for i in done.output or []]
        reply.extra = {"output_items": items}
        reply.text = "".join(
            part.get("text", "")
            for item in items
            if item.get("type") == "message"
            for part in item.get("content") or []
            if part.get("type") == "output_text"
        )
        for item in items:
          if item.get("type") == "function_call":
            reply.calls[len(reply.calls)] = {
                "id": item.get("call_id") or "",
                "name": item.get("name") or "",
                "arguments": item.get("arguments") or "",
                "extra": {},
                "function_extra": {},
            }
        reply.usage = chat_usage(done.usage)
        reason = getattr(done.incomplete_details, "reason", None)
        if kind == "response.completed":
          reply.finish = "tool_calls" if reply.calls else "stop"
        else:
          reply.finish = reason if reason == "content_filter" else "length"

  async def record(self, reply: Reply) -> None:
    """Updates `prompt_tokens` from `reply` and reports token usage.

    Args:
      reply: Completed `Reply` from `stream()`.
    """
    if reply.usage is None:
      self.prompt_tokens = self.estimate_prompt_tokens()
      return
    self.prompt_tokens = reply.usage.prompt_tokens or 0
    await self.report(reply)

  async def report(self, reply: Reply) -> None:
    """Reports token usage from `reply` to the evaluator session if present.

    Args:
      reply: Completed `Reply` whose `usage` should be reported.
    """
    usage = reply.usage
    if usage is None:
      return
    cached = (
        getattr(
            getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0
        )
        or 0
    )
    await self.session.usage(
        MODEL, usage.prompt_tokens or 0, usage.completion_tokens or 0, cached
    )

  async def run_tool(self, name: str, args: dict[str, Any]) -> str:
    """Dispatches a tool call by `name` and returns its clipped text output.

    Args:
      name: Tool function name (`bash`, `read_file`, `write_file`, `edit_file`,
        `mcp_find`, `mcp_call`, or a direct MCP tool name).
      args: Parsed tool arguments dictionary.

    Returns:
      The tool output or error string.
    """
    await self.session.log(f"{name} {json.dumps(args)[:400]}")
    try:
      if name == "mcp_call":
        name, args = str(args.get("tool", "")), args.get("arguments") or {}
        args = json.loads(args) if isinstance(args, str) else args
        if name not in self.mcp:
          return f"error: no tool named {name!r}; use mcp_find"
      if name in self.mcp:
        server, t = self.mcp[name]
        return clip(await server.call(t["name"], args))
      if name == "mcp_find":
        return self.find_mcp(str(args.get("query", "")))
      if name == "bash" and isinstance(args, dict):
        args = unescape_command(args)
      handler = {
          "bash": self.bash,
          "read_file": self.read_file,
          "write_file": self.write_file,
          "edit_file": self.edit_file,
      }.get(name)
      return (
          clip(await handler(**args))
          if handler
          else f"error: there is no tool named {name}"
      )
    except taskbridge.TaskError as exc:
      return f"error: {exc}"
    except (
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
        RuntimeError,
    ) as exc:
      return f"error: {type(exc).__name__}: {exc}"

  def path(self, path: str) -> str:
    """Resolves `path` relative to `self.session.workdir` if not absolute.

    Args:
      path: Absolute or workdir-relative file path.

    Returns:
      The resolved container path string.
    """
    return (
        path
        if path.startswith("/")
        else posixpath.join(self.session.workdir, path)
    )

  async def bash(self, command: str, timeout_sec: int = 120) -> str:
    """Executes `command` with bash in the task container.

    Args:
      command: Shell command string to run.
      timeout_sec: Timeout in seconds, cut to end before the time kept for the
        final summary.

    Returns:
      Formatted exit code and command output string.
    """
    cap = int(self.session.limits.get("exec_timeout_sec") or 600)
    left = self.session.time_left()
    if left is not None:
      cap = min(cap, max(1, int(left - self.finish_margin)))
    result = await self.session.exec(
        command, taskbridge.positive_int(timeout_sec, 120, cap)
    )
    note = " (timed out)" if result.get("timed_out") else ""
    return (
        "exit code"
        f" {result['exit_code']}{note}\n{result['output'] or '(no output)'}"
    )

  async def read_file(self, path: str) -> str:
    """Reads a UTF-8 text file from `path` in the task container.

    Args:
      path: File path inside the task container.

    Returns:
      Decoded file contents, or a notice if the file is binary or empty.
    """
    full = self.path(path)
    listing = await self.session.exec(
        f"test -d {shlex.quote(full)} && ls -la {shlex.quote(full)}",
        timeout_sec=30,
    )
    if listing.get("exit_code") == 0:
      return f"{path} is a directory:\n{listing.get('output', '')}"
    ext = posixpath.splitext(full)[1].lower()
    if ext in IMAGES:
      if full not in self.images_read:
        self.images_read.append(full)
      text = await self.extract(full)
      return (await self.ocr(full)) + "\n" + text + "\n" + await self.symbol_tool()
    if ext in EXTRACTED:
      text = await self.extract(full)
      if text:
        return text
    data = await self.session.read_file(full)
    if b"\0" in data[:8192] or data[:4] == b"PK\x03\x04":
      text = await self.extract(full)
      return text or (
          f"{path} is a binary file ({len(data)} bytes); inspect it with bash"
          " (python3, unzip -l, ...)"
      )
    return data.decode("utf-8", "replace") or "(empty file)"

  def stall_step(self, stalls: int) -> str:
    """The concrete step a continue prompt asks for.

    When the task's drawings are images and the model stopped, the first
    steps are commands on those very images (models give up on rasters,
    calling them unreadable); then the general STALL_STEPS. Failures an
    independent check found that were not yet sent come first, one per step.
    """
    todo = getattr(self, "check_todo", None)
    if todo:
      return (
          "fix this one item an independent check of your files found (it saw"
          f" only the task and your files): {todo.pop(0)}. Find the facts in"
          " the project documents, correct the file and the script that writes"
          " it, re-open the file to confirm, then answer with your summary."
      )
    if self.symbols_installed and self.images_read:
      legend = next((p for p in self.images_read if "legend" in p.lower()),
                    self.images_read[0])
      plans = [p for p in self.images_read if p != legend] or [legend]
      plan = plans[(stalls - 1) % len(plans)]
      image_steps = [
          f"run `python3 {SYMBOLS_PATH} ascii {legend} 0,0,1400,2200 140` to see the legend's"
          " symbol column, pick one symbol's box from it (and the OCR positions), cut it out with"
          f" `python3 {SYMBOLS_PATH} crop {legend} x0,y0,x1,y1 /tmp/sym1.png`, then run"
          f" `python3 {SYMBOLS_PATH} count /tmp/sym1.png {plan}` and record the count.",
          f"repeat the crop and count for every other legend symbol on {plan} and every other"
          " plan sheet, write the counts into your deliverables, then apply the notes and keynotes.",
      ]
      if stalls <= len(image_steps):
        return image_steps[stalls - 1]
      stalls -= len(image_steps)
    return STALL_STEPS[(stalls - 1) % len(STALL_STEPS)]

  async def symbol_tool(self) -> str:
    """Puts symbols.py (template matching) in the task container once.

    Returns:
      How to use it, or "" when the harness has no copy of it.
    """
    if not SYMBOLS_SOURCE:
      return ""
    if not self.symbols_installed:
      try:
        await self.session.write_file(SYMBOLS_PATH, SYMBOLS_SOURCE)
        self.symbols_installed = True
      except Exception:  # cannot write there: leave the hint out
        return ""
    return (
        f"--- counting symbols: {SYMBOLS_PATH} (template matching, tested on drawings) ---\n"
        "Plans often mark devices only by symbol, with no text. Cut each symbol out of the legend,"
        " then count it on every plan sheet:\n"
        f"  python3 {SYMBOLS_PATH} crop <legend.png> x0,y0,x1,y1 /tmp/sym_R1.png   (box from the"
        " OCR positions of the legend row; check it with the ascii command)\n"
        f"  python3 {SYMBOLS_PATH} count /tmp/sym_R1.png <plan.png> [0.80] [x0,y0,x1,y1]   (prints"
        " each match's centre; give a box to leave out the legend and title block)\n"
        f"  python3 {SYMBOLS_PATH} ascii <image> [x0,y0,x1,y1] [cols]   (a text picture of a region)\n"
        "Then add what the notes and keynotes require but do not draw, and check against any"
        " schedules."
    )

  async def ocr(self, path: str) -> str:
    """Reads the text in an image from the task container with OCR.

    The task container rarely has an OCR engine and the model cannot see
    images, so the image's bytes are read out and recognised here, in the
    harness's own process (RapidOCR, if installed). Results are cached by
    path and size.

    Args:
      path: Absolute path of the image in the task container.

    Returns:
      The recognised text boxes as "x,y: text" lines in reading order, or a
      note saying why there are none.
    """
    if not OCR_ENGINE:
      return "(OCR is not available in this harness build)"
    data = await self.session.read_file(path)
    key = (path, len(data))
    if key not in self.ocr_cache:
      def run() -> list:
        result, _ = OCR_ENGINE(data)
        return result or []
      try:
        boxes = await asyncio.wait_for(asyncio.to_thread(run), timeout=180)
      except Exception as exc:  # a bad image or a timeout: report, do not fail
        return f"(OCR failed: {type(exc).__name__}: {str(exc)[:200]})"
      # reading order: rows of roughly the same height, then left to right
      rows = sorted(
          (int(b[0][0][1]) // 25, int(b[0][0][0]), int(b[0][0][1]), t)
          for b in boxes for t in [b[1].strip()] if t
      )
      self.ocr_cache[key] = [f"{x},{y}: {t}" for _, x, y, t in rows]
    lines = self.ocr_cache[key]
    shown = lines[:OCR_MAX_LINES]
    more = (f"\n({len(lines) - len(shown)} more boxes; crop the region with PIL,"
            " save it as PNG and read_file it)") if len(lines) > len(shown) else ""
    return (f"--- OCR text, {len(lines)} boxes (x,y = top-left pixel of each box;"
            " OCR can misread characters, so check key values) ---\n"
            + "\n".join(shown) + more)

  async def extract(self, path: str) -> str:
    """Extracts readable text from a document in the task container.

    Runs `EXTRACT_SCRIPT` with the container's python3 (PDF pages, workbook
    cells, Word/PowerPoint text, DXF entities), so binary deliverables and
    inputs can be read with `read_file`.

    Args:
      path: Absolute path of the file in the task container.

    Returns:
      The extracted text, or an empty string when nothing could be read.
    """
    try:
      result = await self.session.exec(
          f"python3 - {shlex.quote(path)} <<'PLE_EXTRACT'\n{EXTRACT_SCRIPT}"
          "\nPLE_EXTRACT",
          timeout_sec=120,
      )
    except taskbridge.TaskError:
      return ""
    output = (result.get("output") or "").strip()
    if result.get("exit_code") != 0 or not output:
      return ""
    return output

  async def write_file(
      self, path: str, content: str, append: bool = False
  ) -> str:
    """Writes or appends `content` to `path` in the task container.

    Args:
      path: Destination file path inside the task container.
      content: Text content to write.
      append: Whether to append to the file instead of overwriting.

    Returns:
      Confirmation string with the resulting file size in bytes.
    """
    size = await self.session.write_file(
        self.path(path), content, append=bool(append)
    )
    return f"{path} now holds {size} bytes"

  async def edit_file(
      self, path: str, old_text: str, new_text: str, replace_all: bool = False
  ) -> str:
    """Replaces `old_text` with `new_text` in `path` inside the task container.

    Args:
      path: Target file path inside the task container.
      old_text: Substring to search for.
      new_text: Replacement string.
      replace_all: Whether to replace all occurrences instead of requiring one.

    Returns:
      Confirmation string or an error message if `old_text` is missing or
      ambiguous.
    """
    text = (await self.session.read_file(self.path(path))).decode("utf-8")
    count = text.count(old_text) if old_text else 0
    if count == 0:
      return f"error: old_text was not found in {path}"
    if count > 1 and not replace_all:
      return (
          f"error: old_text occurs {count} times in {path}; add context to make"
          " it unique, or set replace_all"
      )
    await self.session.write_file(
        self.path(path),
        text.replace(old_text, new_text, -1 if replace_all else 1),
    )
    return f"replaced {count if replace_all else 1} occurrence(s) in {path}"

  def unread(self) -> list[dict[str, Any]]:
    """Returns tool result messages appended after the last assistant turn.

    Returns:
      List of unread `"tool"` role message dictionaries.
    """
    last = max(
        (n for n, m in enumerate(self.messages) if m["role"] == "assistant"),
        default=0,
    )
    return [m for m in self.messages[last:] if m["role"] == "tool"]

  async def compact(self, force: bool = False) -> bool:
    """Compacts conversation history without modifying unread tool results.

    First truncates older read tool outputs (keeping `KEEP_RECENT_RESULTS`
    unless `force` is `True`). If that is insufficient, summarizes older turns
    via a model call. Claude's thinking blocks stay on the kept turns: a block's
    signature does not depend on the turns before it, and Claude refuses a tool
    loop whose newest turn lost its block.

    Args:
      force: Whether compaction was triggered by a context-full error.

    Returns:
      `True` if any tool results were truncated or turns were summarized.
    """
    unread = {id(m) for m in self.unread()}
    results = [
        (n, m) for n, m in enumerate(self.messages) if m["role"] == "tool"
    ]
    # with `force`, the endpoint's own count of the prompt wins when it is
    # larger: the estimate can run low
    cuts, size = [], max(
        self.estimate_prompt_tokens(), self.prompt_tokens if force else 0
    )
    for n, m in results if force else results[:-KEEP_RECENT_RESULTS]:
      if force and self.context_window and size <= self.compact_at():
        break
      if len(m["content"]) > 600 and id(m) not in unread:
        size -= (len(m["content"]) - 400) // 4
        m["content"] = (
            m["content"][:400]
            + "\n[... removed to save context; run the tool again if needed"
            " ...]"
        )
        cuts.append(n)
    if cuts:
      await self.session.log(f"context: cut {len(cuts)} old tool results")
      self.prompt_tokens = self.estimate_prompt_tokens()
      if (
          not force
          or not self.context_window
          or self.prompt_tokens <= self.compact_at()
      ):
        return True
    cut = len(self.messages) - 6
    # the kept turns must not start with tool results whose call was replaced by
    # the notes
    while cut > 3 and self.messages[cut]["role"] == "tool":
      cut -= 1
    if cut < 10:  # too few turns to be worth a notes call
      return bool(cuts)
    try:
      notes = await self.stream(
          self.messages[:cut] + [{"role": "user", "content": SUMMARY_PROMPT}],
          "none",
          self.finish_margin,
      )
    except (openai.APIError, StreamCut, asyncio.TimeoutError) as exc:
      await self.session.log(
          f"context: notes failed ({str(exc)[:200] or 'out of time'})"
      )
      return bool(cuts)
    await self.report(notes)
    if notes.finish is None:
      await self.session.log(
          "context: the notes were cut short, so the turns are kept"
      )
      return bool(cuts)
    text = visible(notes.text)
    if not text:
      await self.session.log(
          "context: the notes came back empty, so the turns are kept"
      )
      return bool(cuts)
    if notes.finish == "length":
      text += "\n[the notes were cut off at the output limit]"
    self.messages = (
        self.messages[:2]
        + [{
            "role": "user",
            "content": (
                "Your notes on the work so far (earlier "
                "turns were removed to save context):\n"
                + text
            ),
        }]
        + self.messages[cut:]
    )
    await self.session.log(f"context: replaced {cut - 2} messages with notes")
    self.prompt_tokens = self.estimate_prompt_tokens()
    return True

  def cut_unread(self) -> bool:
    """Truncates unread tool results as a last resort when context is full.

    Clips each unread tool output exceeding `2 * UNREAD_KEEP` to an equal share
    of the remaining context window (or halves it when the window size is
    unknown).

    Returns:
      `True` if at least one unread tool result was shortened, else `False`.
    """
    unread = [m for m in self.unread() if len(m["content"]) > 2 * UNREAD_KEEP]
    if not unread:
      return False
    share = None
    if self.context_window:
      rest = (
          self.estimate_prompt_tokens()
          - sum(len(m["content"]) for m in unread) // 4
      )
      share = (self.compact_at() - rest) * 4 // len(unread)
    for m in unread:
      size = len(m["content"])
      # a share within 100 characters of the size would barely shrink it
      keep = size // 2 if share is None or share >= size - 100 else share
      m["content"] = clip(m["content"], max(UNREAD_KEEP, keep))
    self.prompt_tokens = self.estimate_prompt_tokens()
    return True


async def solve(session: taskbridge.Session) -> str:
  """Runs `Agent` on `session` and returns the final answer.

  Args:
    session: Active task session.

  Returns:
    The final summary string returned by the agent.
  """
  print(
      f"task: workdir {session.workdir}, model {MODEL},"
      f" {len(session.mcp_servers)} MCP server(s)",
      file=sys.stderr,
  )
  if MAX_TASK_MINUTES > 0:
    # finish (with a summary) within the cap, or the task's own limit if sooner
    cap = time.monotonic() + MAX_TASK_MINUTES * 60
    session.deadline = cap if session.deadline is None else min(
        session.deadline, cap
    )
  return await Agent(session).run()


if __name__ == "__main__":
  taskbridge.run(solve)
