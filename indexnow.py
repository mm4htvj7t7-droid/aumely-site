#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prévient Bing (et les autres moteurs IndexNow) que des pages ont changé.

À lancer APRÈS la mise en ligne (git push, puis une ou deux minutes) :

    python3 indexnow.py                 # toutes les adresses du plan du site
    python3 indexnow.py tarifs.html     # seulement certaines pages

IndexNow est gratuit et sans compte : la preuve que le site nous
appartient est le fichier clé posé à la racine (<clé>.txt). Google
n'utilise pas IndexNow ; pour Google, le plan du site suffit.
Documentation : https://www.indexnow.org/documentation
"""
import glob
import json
import os
import re
import sys
import urllib.request

RACINE = os.path.dirname(os.path.abspath(__file__))
HOTE = "aumely.fr"

cles = [os.path.basename(f)[:-4] for f in glob.glob(os.path.join(RACINE, "*.txt"))
        if re.match(r"^[0-9a-f]{32}\.txt$", os.path.basename(f))]
if len(cles) != 1:
    raise SystemExit("Fichier clé IndexNow introuvable (ou plusieurs) à la racine.")
cle = cles[0]

if len(sys.argv) > 1:
    adresses = ["https://%s/%s" % (HOTE, p.lstrip("/")) for p in sys.argv[1:]]
else:
    plan = open(os.path.join(RACINE, "sitemap.xml"), encoding="utf-8").read()
    adresses = re.findall(r"<loc>([^<]+)</loc>", plan)

corps = json.dumps({"host": HOTE, "key": cle,
                    "keyLocation": "https://%s/%s.txt" % (HOTE, cle),
                    "urlList": adresses}).encode("utf-8")
requete = urllib.request.Request("https://api.indexnow.org/indexnow", data=corps,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
try:
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        print("IndexNow : code %d pour %d adresses (200 = reçu, 202 = clé en cours de vérification)."
              % (reponse.status, len(adresses)))
except urllib.error.HTTPError as erreur:
    print("IndexNow : refus, code %d. %s" % (erreur.code, erreur.read()[:200]))
