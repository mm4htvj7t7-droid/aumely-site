#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Assemble les pages du site à partir d'un seul gabarit.

POURQUOI CE SCRIPT
Le site compte huit pages qui partagent le même en-tête, le même menu
et le même pied de page. Sans ce script, il faudrait recopier la
navigation huit fois — et la corriger huit fois à chaque changement.
Une navigation désynchronisée est exactement ce qui fait « site
bricolé ». Ici, on écrit la navigation UNE fois, dans
`_source/gabarit.html`.

COMMENT L'UTILISER

    python3 construire-site.py

Le script lit `_source/gabarit.html` et chaque fichier de
`_source/pages/`, puis écrit les pages finies à la racine du site.
Ce sont ces fichiers-là qui sont publiés.

MODIFIER UN TEXTE
  → ouvrir le fichier correspondant dans `_source/pages/`,
    puis relancer le script.

MODIFIER LA NAVIGATION, L'EN-TÊTE OU LE PIED DE PAGE
  → ouvrir `_source/gabarit.html`, puis relancer le script.

Chaque fichier de `_source/pages/` commence par un petit bloc d'en-tête
au format `clé: valeur`, séparé du contenu par une ligne `---` :

    titre: Tarifs — Aumely
    description: 4,99 € par mois, 14 jours gratuits, sans engagement.
    fichier: tarifs.html
    ---
    <section> … le contenu de la page … </section>
"""

import datetime
import hashlib
import io
import os
import re
import subprocess
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(RACINE, "_source")
PAGES = os.path.join(SOURCE, "pages")

SITE = "https://aumely.fr/"

# Fiche App Store. Écrite EN DUR dans le HTML des boutons « Télécharger »
# (et plus seulement par le script du site) : Google, Bing et les
# moteurs des IA (ChatGPT, Perplexity…) lisent souvent la page SANS
# exécuter le JavaScript. Sans ça, ils ne voyaient qu'un lien vers
# tarifs.html, jamais le lien vers l'application.
URL_APP_STORE = "https://apps.apple.com/fr/app/id6804767478"

# Les onglets de la navigation, dans l'ordre. La clé sert à marquer
# l'onglet de la page affichée (aria-current).
ONGLETS = ["index", "fonctionnalites", "pour-qui", "tarifs",
           "ressources", "a-propos", "contact"]


def lire(chemin):
    return io.open(chemin, encoding="utf-8").read()


def empreinte(chemin):
    """Huit caractères tirés du contenu du fichier.

    Sert à suffixer l'adresse de la feuille de style et du script
    (`site.css?v=ab12cd34`). Sans ça, un navigateur qui a déjà visité le
    site continue de servir SA copie : les corrections n'arrivent jamais
    chez les visiteurs déjà venus, et on croit à tort que la mise en
    ligne a échoué. Le suffixe change dès que le fichier change, jamais
    autrement — le cache reste donc pleinement efficace entre deux
    versions.
    """
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:8]


def derniere_modification(chemin):
    """Date (AAAA-MM-JJ) de la dernière modification RÉELLE d'une page source.

    Sert au champ <lastmod> du plan du site. On prend la date du dernier
    commit qui a touché la page source ; si la page est modifiée et pas
    encore enregistrée dans Git, c'est la date du jour. Ainsi, la date
    annoncée à Google change quand le contenu de la page change, et
    seulement à ce moment-là (une fausse date fait perdre la confiance
    de Google dans tout le plan du site).
    """
    try:
        modifie = subprocess.run(["git", "status", "--porcelain", "--", chemin],
                                 cwd=RACINE, capture_output=True, text=True).stdout.strip()
        if not modifie:
            date = subprocess.run(["git", "log", "-1", "--format=%cs", "--", chemin],
                                  cwd=RACINE, capture_output=True, text=True).stdout.strip()
            if date:
                return date
    except OSError:
        pass
    return datetime.date.today().isoformat()


def ecrire_plan_du_site(entrees):
    """Écrit sitemap.xml : toutes les pages publiques, avec leur date."""
    lignes = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for adresse, date in entrees:
        lignes.append("  <url><loc>%s</loc><lastmod>%s</lastmod></url>" % (adresse, date))
    lignes.append("</urlset>")
    io.open(os.path.join(RACINE, "sitemap.xml"), "w", encoding="utf-8").write(
        "\n".join(lignes) + "\n")


def decouper(texte, nom):
    """Sépare le bloc d'en-tête (clé: valeur) du contenu de la page."""
    if "\n---\n" not in texte:
        raise SystemExit("%s : il manque la ligne '---' entre l'en-tête "
                         "et le contenu." % nom)
    entete, contenu = texte.split("\n---\n", 1)
    champs = {}
    for ligne in entete.splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        if ":" not in ligne:
            raise SystemExit("%s : ligne d'en-tête illisible → %r" % (nom, ligne))
        cle, valeur = ligne.split(":", 1)
        champs[cle.strip()] = valeur.strip()
    for obligatoire in ("titre", "description", "fichier"):
        if obligatoire not in champs:
            raise SystemExit("%s : champ '%s' manquant." % (nom, obligatoire))
    return champs, contenu.strip()


def construire():
    gabarit = lire(os.path.join(SOURCE, "gabarit.html"))
    version_css = empreinte(os.path.join(RACINE, "assets/css/site.css"))
    version_js = empreinte(os.path.join(RACINE, "assets/js/site.js"))
    # L'ICÔNE ET L'APERÇU DE PARTAGE AUSSI, ET POUR LA MÊME RAISON.
    #
    # Ils gardent leur nom d'un logo à l'autre. Sans suffixe, un visiteur
    # déjà venu — et le cache du réseau de diffusion — continueraient de
    # servir l'ANCIEN logo pendant des jours, y compris dans l'onglet du
    # navigateur, alors que le fichier est bien remplacé sur le serveur.
    # C'est exactement le genre de mise en ligne qu'on croit ratée.
    version_icone = empreinte(os.path.join(RACINE, "assets/icon/aumely-logo-2026-512.png"))
    version_partage = empreinte(os.path.join(RACINE, "assets/img/apercu-partage.png"))
    fichiers = sorted(f for f in os.listdir(PAGES) if f.endswith(".html"))
    if not fichiers:
        raise SystemExit("Aucune page trouvée dans %s" % PAGES)

    produits = []
    plan = []
    for nom in fichiers:
        champs, contenu = decouper(lire(os.path.join(PAGES, nom)), nom)
        page = gabarit

        page = page.replace("{{TITRE}}", champs["titre"])
        page = page.replace("{{DESCRIPTION}}", champs["description"])
        # L'adresse canonique de l'accueil est le domaine nu.
        adresse = SITE + ("" if champs["fichier"] == "index.html" else champs["fichier"])
        # Champ facultatif « robots » (ex. : noindex pour la page
        # introuvable). Une page exclue de l'index n'a pas d'adresse
        # canonique et ne figure pas dans le plan du site.
        robots = champs.get("robots", "")
        if robots:
            page = page.replace("{{ROBOTS}}", '<meta name="robots" content="%s">' % robots)
        else:
            page = page.replace("{{ROBOTS}}", "")
        if "noindex" in robots:
            page = page.replace("{{CANONICAL}}", "")
        else:
            page = page.replace("{{CANONICAL}}", '<link rel="canonical" href="%s">' % adresse)
            plan.append((adresse, derniere_modification(os.path.join("_source", "pages", nom))))
        page = page.replace("{{FICHIER}}",
                            "" if champs["fichier"] == "index.html" else champs["fichier"])
        page = page.replace("{{PRECHARGEMENT}}", champs.get("prechargement", ""))
        page = page.replace("{{DONNEES_STRUCTUREES}}", champs.get("donnees", ""))
        # Campagne App Store propre à la page (les outils gratuits) : le
        # script du site l'ajoute aux liens de téléchargement (`ct=`), ce
        # qui permet de compter, dans App Store Connect, les
        # téléchargements venus de chaque outil.
        campagne = champs.get("campagne", "")
        if campagne and not re.match(r"^[a-z0-9-]+$", campagne):
            raise SystemExit("%s : campagne invalide → %r (minuscules, chiffres "
                             "et tirets seulement)" % (nom, campagne))
        page = page.replace("{{CAMPAGNE}}",
                            ' data-campagne="%s"' % campagne if campagne else "")
        page = page.replace("{{CONTENU}}", contenu)
        # Lien App Store en dur dans les boutons (voir URL_APP_STORE).
        lien = URL_APP_STORE + ("?ct=" + campagne if campagne else "")
        page = page.replace('data-appstore href="tarifs.html"',
                            'data-appstore href="%s"' % lien)
        page = page.replace("{{V_CSS}}", version_css)
        page = page.replace("{{V_JS}}", version_js)
        page = page.replace("{{V_ICONE}}", version_icone)
        page = page.replace("{{V_PARTAGE}}", version_partage)

        # Onglet actif. Par défaut, la page elle-même ; le champ
        # « onglet » permet à une sous-page (la FAQ, par exemple) de
        # signaler la rubrique dont elle dépend — sans quoi le visiteur
        # ne verrait plus du tout où il se trouve.
        actuelle = champs.get("onglet", champs["fichier"].replace(".html", ""))
        for onglet in ONGLETS:
            marque = ' aria-current="page"' if onglet == actuelle else ""
            page = page.replace("{{ACTIF_%s}}" % onglet, marque)

        restants = re.findall(r"\{\{[A-Z_a-z-]+\}\}", page)
        if restants:
            raise SystemExit("%s : marqueurs non remplacés → %s"
                             % (nom, ", ".join(sorted(set(restants)))))

        destination = os.path.join(RACINE, champs["fichier"])
        io.open(destination, "w", encoding="utf-8").write(page)
        produits.append((champs["fichier"], len(page)))

    # L'accueil en tête du plan du site, le reste par ordre alphabétique.
    plan.sort(key=lambda e: (e[0] != SITE, e[0]))
    ecrire_plan_du_site(plan)

    largeur = max(len(f) for f, _ in produits)
    for fichier, taille in produits:
        print("  %-*s  %5d octets" % (largeur, fichier, taille))
    print("\n%d pages construites." % len(produits))
    print("Plan du site : %d adresses (sitemap.xml)." % len(plan))
    print("Version des fichiers : style %s · script %s" % (version_css, version_js))


if __name__ == "__main__":
    try:
        construire()
    except SystemExit as erreur:
        print("ERREUR :", erreur, file=sys.stderr)
        raise
