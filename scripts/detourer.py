"""Découpe une personne ou un objet dans une capture, pour scripts/miniature.py. Gratuit, sans modèle à télécharger.

python scripts/detourer.py --image CAPTURE.png --contour "120,292 150,262 …" --sortie DECOUPE.png
--contour : le tour du sujet en points approximatifs (pixels de l'image), GrabCut l'affine. Relire la découpe sur fond vif.
Demande opencv (`pip install opencv-python-headless`), absent du venv de publication : lancer avec un Python qui l'a.
"""
import argparse

import cv2
import numpy as np


def detourer(image: str, contour: str, sortie: str, echelle: int = 4, marge: int = 13) -> None:
    im = cv2.imread(image)[:, :, :3]
    h, l = im.shape[:2]
    pts = np.array([[int(float(v)) for v in p.split(",")] for p in contour.split()], np.int32)
    rond = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))  # noqa: E731
    z = np.zeros((h, l), np.uint8)
    cv2.fillPoly(z, [pts], 255)
    bas = min(h, int(pts[:, 1].max()) + 1)
    m = np.full((h, l), cv2.GC_BGD, np.uint8)
    m[cv2.dilate(z, rond(marge)) > 0], m[z > 0], m[cv2.erode(z, rond(marge)) > 0] = cv2.GC_PR_BGD, cv2.GC_PR_FGD, cv2.GC_FGD
    m[bas:] = cv2.GC_BGD
    cv2.grabCut(im, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
    a = np.where((m == 1) | (m == 3), 255, 0).astype(np.uint8)
    _, num, s, _ = cv2.connectedComponentsWithStats(a)
    a = np.where(num == 1 + s[1:, 4].argmax(), 255, 0).astype(np.uint8)
    a = cv2.morphologyEx(cv2.morphologyEx(a, cv2.MORPH_CLOSE, rond(7)), cv2.MORPH_OPEN, rond(5))
    g = cv2.resize(cv2.fastNlMeansDenoisingColored(im, None, 3, 3, 5, 15), None, fx=echelle, fy=echelle, interpolation=cv2.INTER_LANCZOS4)
    g = cv2.addWeighted(g, 1.7, cv2.GaussianBlur(g, (0, 0), 5), -0.7, 0)
    a = cv2.GaussianBlur(cv2.resize(a, None, fx=echelle, fy=echelle, interpolation=cv2.INTER_CUBIC), (0, 0), 1.5 * echelle)
    a = np.clip((a.astype(float) - 128) * 3 + 110, 0, 255).astype(np.uint8)
    x0, y0 = (max(0, int(v) - 9) * echelle for v in pts.min(0))
    x1, y1 = min(l, int(pts[:, 0].max()) + 8) * echelle, (bas - 1) * echelle
    cv2.imwrite(sortie, np.dstack([g, a])[y0:y1, x0:x1])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for x in ("image", "contour", "sortie"):
        p.add_argument("--" + x, required=True)
    detourer(**vars(p.parse_args()))
