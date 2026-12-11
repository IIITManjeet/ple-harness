"""Counts occurrences of a symbol on a raster drawing by template matching.

Copied into the task container by the harness when the model reads an image;
needs only numpy, pillow and scipy (falls back to numpy FFT without scipy).

Usage:
  python3 symbols.py crop  <image> x0,y0,x1,y1 <out.png>      # cut a symbol out (e.g. from the legend)
  python3 symbols.py count <template.png> <image> [threshold] [x0,y0,x1,y1]
      prints the number of matches and their centre pixels; threshold is the
      normalized cross-correlation score (default 0.80, 1.0 = identical);
      the optional box limits the search to part of the sheet (e.g. the plan
      area, leaving out the legend and title block); the symbol is also tried
      rotated 90/180/270 degrees unless --no-rotate is given
  python3 symbols.py ascii <image> [x0,y0,x1,y1] [cols]       # text picture of an image or region
"""
import sys

import numpy as np
from PIL import Image


def load_gray(path, box=None):
  im = Image.open(path).convert("L")
  if box:
    im = im.crop(box)
  return np.asarray(im, dtype=np.float32) / 255.0


def parse_box(s):
  x0, y0, x1, y1 = (int(float(v)) for v in s.split(","))
  return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def trim(t):
  """Crops white margins off a template so the match is on ink, not paper."""
  ink = t < 0.85
  if not ink.any():
    return t
  ys, xs = np.where(ink)
  return t[max(ys.min() - 2, 0):ys.max() + 3, max(xs.min() - 2, 0):xs.max() + 3]


def fft_corr(a, k):
  """Valid-mode cross-correlation of a with k."""
  try:
    from scipy.signal import fftconvolve
    return fftconvolve(a, k[::-1, ::-1], mode="valid")
  except ImportError:
    s = (a.shape[0] + k.shape[0] - 1, a.shape[1] + k.shape[1] - 1)
    r = np.fft.irfft2(np.fft.rfft2(a, s) * np.fft.rfft2(k[::-1, ::-1], s), s)
    return r[k.shape[0] - 1:a.shape[0], k.shape[1] - 1:a.shape[1]]


def ncc(image, tmpl):
  """Normalized cross-correlation score map (valid positions)."""
  th, tw = tmpl.shape
  t = tmpl - tmpl.mean()
  tn = np.sqrt((t * t).sum()) or 1.0
  num = fft_corr(image, t)
  ones = np.ones_like(tmpl)
  s1 = fft_corr(image, ones)
  s2 = fft_corr(image * image, ones)
  var = np.maximum(s2 - s1 * s1 / (th * tw), 1e-9)
  score = num / (np.sqrt(var) * tn)
  # a window with far less ink than the symbol (blank paper, a thin line) is
  # not a match: its variance is tiny and FFT rounding makes its score noise
  score[var < 0.1 * tn * tn] = 0.0
  return score


def peaks(score, thr, th, tw):
  """Local maxima above thr, at least ~half a template apart."""
  found = []
  cand = np.argwhere(score >= thr)
  if not len(cand):
    return found
  order = np.argsort(-score[cand[:, 0], cand[:, 1]])
  taken = np.zeros(score.shape, bool)
  ry, rx = max(th // 2, 1), max(tw // 2, 1)
  for i in order:
    y, x = cand[i]
    if taken[y, x]:
      continue
    found.append((int(y), int(x), float(score[y, x])))
    taken[max(y - ry, 0):y + ry + 1, max(x - rx, 0):x + rx + 1] = True
  return found


def match(img, tmpl, thr):
  """Matches of one template orientation, as (centre_y, centre_x, score)."""
  th, tw = tmpl.shape
  if th > img.shape[0] or tw > img.shape[1]:
    return []
  # matching at half scale is ~4x faster and fine for symbols >= 24 px
  f = 2 if min(th, tw) >= 24 else 1
  if f > 1:
    # coarse pass at half scale with a lower bar (downsampling an odd-sized or rotated
    # symbol shifts it by a pixel and costs score), then each candidate is re-scored at
    # full resolution in a small window around it
    small = lambda a: a[:a.shape[0] // f * f, :a.shape[1] // f * f].reshape(
        a.shape[0] // f, f, a.shape[1] // f, f).mean(axis=(1, 3))
    coarse = peaks(ncc(small(img), small(tmpl)), thr * 0.75, th // f, tw // f)
    hits = []
    for y, x, _ in coarse:
      y0, x0 = max(y * f - 2 * f, 0), max(x * f - 2 * f, 0)
      win = img[y0:y * f + th + 2 * f, x0:x * f + tw + 2 * f]
      if win.shape[0] < th or win.shape[1] < tw:
        continue
      sc = ncc(win, tmpl)
      j = np.unravel_index(np.argmax(sc), sc.shape)
      if sc[j] >= thr:
        hits.append((int(y0 + j[0]), int(x0 + j[1]), float(sc[j])))
  else:
    hits = peaks(ncc(img, tmpl), thr, th, tw)
  return [(y + th // 2, x + tw // 2, s) for y, x, s in hits]


def count(tmpl_path, image_path, thr=0.80, box=None, rotate=True):
  tmpl = trim(load_gray(tmpl_path))
  img = load_gray(image_path, box)
  ox, oy = (box[0], box[1]) if box else (0, 0)
  th, tw = tmpl.shape
  # symbols on plans are often drawn rotated (wall-mounted devices face the wall)
  rots = [0, 90, 180, 270] if rotate else [0]
  seen = set()
  hits = []
  for k, deg in enumerate(rots):
    t = np.rot90(tmpl, k)
    key = t.tobytes() + repr(t.shape).encode()
    if key in seen:  # a symmetric symbol: same template again
      continue
    seen.add(key)
    hits += [(y, x, s, deg) for y, x, s in match(img, t, thr)]
  # one match per symbol: keep the best orientation where matches overlap
  hits.sort(key=lambda h: -h[2])
  kept = []
  r = max(th, tw) * 0.6
  for h in hits:
    if all((h[0] - k[0]) ** 2 + (h[1] - k[1]) ** 2 > r * r for k in kept):
      kept.append(h)
  hits = sorted(kept, key=lambda h: (h[0] // max(th, 1), h[1]))
  print(f"{len(hits)} matches (template {tw}x{th} px, threshold {thr}, "
        f"rotations {'0/90/180/270' if rotate else 'off'})")
  for y, x, s, deg in hits[:500]:
    print(f"  centre {ox + x},{oy + y}  score {s:.2f}  rotated {deg}")
  if len(hits) > 500:
    print(f"  ... {len(hits) - 500} more")
  if max(th, tw) > 120:
    print(f"Warning: the template is {tw}x{th} px after trimming white margins, too big for one symbol "
          "(symbols are usually 20-80 px): crop just the symbol, without its mark or description text.")
  print("Check: lower the threshold if you expected more, raise it if matches include other symbols; "
        "look at a match with `ascii` on its box.")


def ascii_art(path, box=None, cols=100):
  im = Image.open(path).convert("L")
  if box:
    im = im.crop(box)
  w, h = im.size
  rows = max(1, int(cols * h / w / 2))
  a = np.asarray(im.resize((cols, rows)))
  print(f"{w}x{h} px as {cols}x{rows} chars ('#' dark, '+' grey, '.' light):")
  for r in a:
    print("".join("#" if v < 90 else "+" if v < 170 else "." if v < 235 else " " for v in r))


def main(argv):
  if len(argv) < 2:
    print(__doc__); return
  cmd = argv[1]
  if cmd == "crop":
    Image.open(argv[2]).crop(parse_box(argv[3])).save(argv[4])
    print(f"saved {argv[4]}")
  elif cmd == "count":
    rest = [a for a in argv[4:] if a != "--no-rotate"]
    thr = float(rest[0]) if rest else 0.80
    box = parse_box(rest[1]) if len(rest) > 1 else None
    count(argv[2], argv[3], thr, box, rotate="--no-rotate" not in argv)
  elif cmd == "ascii":
    box = parse_box(argv[3]) if len(argv) > 3 and "," in argv[3] else None
    cols = int(argv[-1]) if len(argv) > 3 and argv[-1].isdigit() else 100
    ascii_art(argv[2], box, cols)
  else:
    print(__doc__)


if __name__ == "__main__":
  main(sys.argv)
