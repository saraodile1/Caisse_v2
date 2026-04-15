# -*- coding: utf-8 -*-
"""
Génère le fichier speech_presentation.docx — discours slide par slide
pour la présentation automaticCHECK (Club d'IA IMSP)
"""

from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document()

# ── Marges ──────────────────────────────────────────────────────────────────
for section in doc.sections:
    section.top_margin    = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin   = Cm(2.5)
    section.right_margin  = Cm(2.5)

# ── Styles helpers ───────────────────────────────────────────────────────────
def add_title(doc, text):
    p = doc.add_heading(text, level=1)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in p.runs:
        run.font.color.rgb = RGBColor(0, 82, 155)   # cBlue
    return p

def add_slide_heading(doc, num, title):
    doc.add_paragraph()
    h = doc.add_heading(f"Slide {num} — {title}", level=2)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0, 50, 100)   # cDarkBlue
    # Filet sous le titre
    pPr = h._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '6')
    bottom.set(qn('w:space'), '4')
    bottom.set(qn('w:color'), '00529B')
    pBdr.append(bottom)
    pPr.append(pBdr)
    return h

def add_duration(doc, text="(~1 min)"):
    p = doc.add_paragraph()
    run = p.add_run(f"⏱  Durée estimée : {text}")
    run.font.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(120, 120, 120)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    return p

def add_speech(doc, text):
    p = doc.add_paragraph(text)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for run in p.runs:
        run.font.size = Pt(11)
    return p

def add_tip(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run("💡  Conseil : ")
    run.font.bold = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(215, 80, 0)   # cOrange
    run2 = p.add_run(text)
    run2.font.size = Pt(10)
    run2.font.italic = True
    run2.font.color.rgb = RGBColor(80, 80, 80)
    return p

# ════════════════════════════════════════════════════════════════════════════
# PAGE DE TITRE
# ════════════════════════════════════════════════════════════════════════════
add_title(doc, "automaticCHECK")
p = doc.add_paragraph("Discours complet — Présentation partenaires & financement")
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
for run in p.runs:
    run.font.italic = True
    run.font.color.rgb = RGBColor(100, 100, 100)

doc.add_paragraph("Club d'IA IMSP — Université d'Abomey Calavi — Avril 2026")
doc.add_page_break()

# ════════════════════════════════════════════════════════════════════════════
slides = [

# ── 1 ──────────────────────────────────────────────────────────────────────
{
"num": 1, "title": "Page de titre", "duration": "~30 sec",
"speech": (
    "Bonjour à toutes et à tous. Je suis ravi de vous accueillir aujourd'hui pour vous présenter "
    "automaticCHECK — la caisse intelligente qui voit, reconnaît et encaisse.\n\n"
    "Je suis [votre prénom], membre du Club d'IA de l'Institut de Mathématiques et de Sciences Physiques "
    "de l'Université d'Abomey Calavi au Bénin.\n\n"
    "En quelques minutes, je vais vous montrer comment notre solution transforme concrètement "
    "le passage en caisse, et pourquoi nous avons besoin de votre soutien pour la déployer."
),
"tip": "Souriez, regardez votre audience, faites une pause après votre nom avant de passer à la suite."
},

# ── 2 ──────────────────────────────────────────────────────────────────────
{
"num": 2, "title": "Sommaire", "duration": "~30 sec",
"speech": (
    "Voici comment nous allons avancer ensemble aujourd'hui.\n\n"
    "Nous commencerons par cerner le problème auquel font face les commerces au quotidien. "
    "Nous vous présenterons ensuite notre solution et la façon dont elle fonctionne. "
    "Nous verrons la valeur qu'elle apporte, à qui elle s'adresse, comment elle se monétise, "
    "et en quoi elle se distingue de l'existant.\n\n"
    "Enfin, nous parlerons de ce dont nous avons besoin pour aller plus loin, "
    "et de la vision que nous portons pour les années à venir."
),
"tip": "Annoncez le plan de façon dynamique — c'est une promesse faite à l'audience de ce qu'elle va apprendre."
},

# ── 3 ──────────────────────────────────────────────────────────────────────
{
"num": 3, "title": "Le commerce de détail face à ses défis", "duration": "~1 min 30",
"speech": (
    "Commençons par une réalité que nous connaissons tous : faire ses courses prend du temps. "
    "Mais ce temps perdu en caisse, c'est bien plus qu'une gêne pour le client — "
    "c'est un problème structurel pour le commerce.\n\n"
    "65 % des clients déclarent que les longues files d'attente en caisse les dissuadent de revenir. "
    "Un passage en caisse classique dure en moyenne entre 3 et 7 minutes. "
    "Cela peut sembler peu, mais sur une journée, pour des dizaines de clients, "
    "cela représente des heures perdues et des ventes manquées.\n\n"
    "À cela s'ajoutent les erreurs humaines de saisie — qui peuvent représenter entre 1 et 2 % "
    "des pertes annuelles — et une masse salariale dédiée à la caisse qui peut atteindre "
    "30 % des charges d'un commerce.\n\n"
    "Ces trois chiffres sont le signe d'un vrai défi : comment rendre la caisse plus rapide, "
    "plus fiable et moins coûteuse ?"
),
"tip": "Laissez le graphique s'afficher progressivement. Pointez chaque barre du doigt ou d'un regard appuyé."
},

# ── 4 ──────────────────────────────────────────────────────────────────────
{
"num": 4, "title": "Trois problèmes, une conséquence", "duration": "~1 min",
"speech": (
    "Ces défis ne sont pas indépendants. Ils forment un triangle qui se referme sur le commerce.\n\n"
    "D'un côté, le temps perdu : des files interminables, des clients qui s'impatientent et parfois "
    "abandonnent leur panier.\n\n"
    "De l'autre, les erreurs humaines : un prix mal saisi, un article oublié — petites erreurs "
    "qui, cumulées, représentent de vraies pertes.\n\n"
    "Et enfin, les coûts élevés liés au personnel : salaires, formation, absentéisme, turnover.\n\n"
    "Ces trois problèmes convergent vers un seul résultat : une perte de clients, "
    "une baisse de rentabilité, et une image dégradée pour le commerce.\n\n"
    "C'est exactement ce que automaticCHECK est conçu pour résoudre."
),
"tip": "Marquez une pause forte avant la dernière phrase — c'est le pivot vers la solution."
},

# ── 5 ──────────────────────────────────────────────────────────────────────
{
"num": 5, "title": "automaticCHECK — La réponse intelligente", "duration": "~1 min 30",
"speech": (
    "Notre réponse s'appelle automaticCHECK.\n\n"
    "C'est un système autonome qui identifie les produits simplement en les plaçant devant une caméra, "
    "calcule le total et génère la facture — le tout en moins de 30 secondes, "
    "sans caissier et sans code-barres.\n\n"
    "Comment ? Grâce à l'intelligence artificielle. Le système détecte automatiquement les produits "
    "dans le champ de la caméra, les reconnaît par similarité visuelle — sans avoir besoin d'un code-barre — "
    "et les associe instantanément à leur prix enregistré dans la base de données.\n\n"
    "Le résultat s'affiche clairement sur une interface pensée pour le client et pour le gérant, "
    "et un reçu en PDF est généré automatiquement.\n\n"
    "En résumé : le client pose ses articles, l'IA fait le reste."
),
"tip": "Insistez sur 'sans caissier, sans code-barre' — ce sont les deux éléments les plus frappants pour le public."
},

# ── 6 ──────────────────────────────────────────────────────────────────────
{
"num": 6, "title": "Comment ça fonctionne — 5 étapes simples", "duration": "~1 min 30",
"speech": (
    "Le fonctionnement est volontairement simple. Laissez-moi vous le décrire en cinq étapes.\n\n"
    "Étape 1 : le client dépose ses produits devant la caméra.\n\n"
    "Étape 2 : l'IA analyse l'image en temps réel et détecte chaque article — en moins d'une seconde.\n\n"
    "Étape 3 : le système interroge la base de données pour retrouver le prix de chaque produit identifié.\n\n"
    "Étape 4 : le total est calculé automatiquement et affiché à l'écran.\n\n"
    "Étape 5 : la facture est remise au client, sous forme numérique ou imprimée.\n\n"
    "De la première à la dernière étape, tout se fait en moins de 30 secondes. "
    "C'est dix fois plus rapide qu'une caisse classique."
),
"tip": "Comptez les étapes sur vos doigts ou pointez les boîtes à l'écran — le geste renforce la mémorisation."
},

# ── 7 ──────────────────────────────────────────────────────────────────────
{
"num": 7, "title": "Une triple valeur ajoutée", "duration": "~1 min",
"speech": (
    "automaticCHECK apporte une valeur sur trois dimensions essentielles.\n\n"
    "La rapidité, d'abord. La détection est quasi instantanée, les files d'attente disparaissent, "
    "et le flux de clients s'accélère considérablement.\n\n"
    "La fiabilité, ensuite. Le taux de reconnaissance dépasse les 95 %. "
    "Plus d'erreur de saisie, une traçabilité totale de chaque transaction.\n\n"
    "Et enfin, l'expérience. Une caisse sans contact, une facture numérique immédiate, "
    "un client satisfait qui revient.\n\n"
    "Et last but not least : le système est disponible 24h/24, 7j/7 — "
    "sans congés, sans grève, sans absentéisme."
),
"tip": "Sourire sur 'sans congés, sans grève' — cette touche d'humour détend l'atmosphère et marque les esprits."
},

# ── 8 ──────────────────────────────────────────────────────────────────────
{
"num": 8, "title": "À qui s'adresse cette solution ?", "duration": "~1 min",
"speech": (
    "Notre solution s'adresse à un marché large et en fort développement.\n\n"
    "Les supermarchés et épiceries sont notre cible prioritaire : fort volume de passage, "
    "besoin de rapidité, marges serrées.\n\n"
    "Les cantines universitaires et scolaires constituent un second débouché naturel, "
    "notamment dans les campus comme le nôtre où les flux sont importants aux heures de pointe.\n\n"
    "Les fast-foods, cafétérias, boutiques de campus et commerces de proximité "
    "complètent ce marché adressable.\n\n"
    "À l'échelle de l'Afrique de l'Ouest seule, on estime à plus de 50 000 "
    "le nombre de points de vente potentiellement concernés. "
    "C'est un marché immense, encore très peu adressé par des solutions technologiques locales."
),
"tip": "Mentionnez l'IMSP comme exemple concret de site pilote — ça humanise et crédibilise immédiatement."
},

# ── 9 ──────────────────────────────────────────────────────────────────────
{
"num": 9, "title": "Modèle économique — Durabilité et rentabilité", "duration": "~1 min 30",
"speech": (
    "Notre modèle économique est pensé pour être durable et scalable.\n\n"
    "Il repose sur quatre sources de revenus complémentaires.\n\n"
    "La principale est une licence mensuelle par terminal, permettant une entrée de trésorerie régulière "
    "et prévisible pour le commerce client comme pour nous.\n\n"
    "À cela s'ajoutent des revenus issus de l'installation initiale, "
    "du contrat de maintenance et du support technique, "
    "ainsi que des formations dispensées aux équipes sur site.\n\n"
    "Les projections de croissance montrent une progression forte : "
    "avec seulement quelques sites en première année, le modèle devient rentable dès la deuxième année, "
    "et la croissance s'accélère à mesure que le réseau de terminaux s'élargit."
),
"tip": "Si on vous pose des questions sur les chiffres, précisez qu'ils sont disponibles sur demande — gardez la main sur le rythme."
},

# ── 10 ─────────────────────────────────────────────────────────────────────
{
"num": 10, "title": "Pourquoi nous ? Avantages clés", "duration": "~1 min 30",
"speech": (
    "Qui sont nos concurrents ? Principalement les caisses automatiques venues d'Europe ou d'Asie, "
    "coûteuses, complexes à maintenir, et conçues pour des contextes très différents du nôtre.\n\n"
    "Nous, nous proposons quelque chose de fondamentalement différent.\n\n"
    "Là où une caisse classique prend 3 à 7 minutes, automaticCHECK traite un panier en moins de 30 secondes. "
    "Là où les erreurs humaines sont fréquentes, notre IA les rend quasi nulles. "
    "Là où il faut obligatoirement un code-barre, nous n'en avons pas besoin.\n\n"
    "Et surtout : nous sommes la seule solution conçue ici, par des Africains, pour des besoins africains — "
    "avec la connaissance des réalités locales, la capacité à s'adapter, "
    "et la proximité pour assurer le support et l'évolution."
),
"tip": "La dernière phrase est votre argument différenciateur le plus fort — prononcez-la lentement et avec conviction."
},

# ── 11 ─────────────────────────────────────────────────────────────────────
{
"num": 11, "title": "Ce dont nous avons besoin", "duration": "~1 min",
"speech": (
    "Pour passer de là où nous en sommes à un déploiement commercial réel, nous avons besoin de deux choses.\n\n"
    "Des équipements, d'abord : des caméras HD, des ordinateurs dédiés au traitement en temps réel, "
    "des serveurs pour héberger le système, et les terminaux de caisse que nous installerons chez nos clients pilotes.\n\n"
    "Une équipe renforcée, ensuite : des ingénieurs en intelligence artificielle et en développement logiciel "
    "pour accélérer l'amélioration du modèle, des techniciens pour le déploiement sur site, "
    "et un chargé de communication pour construire notre présence sur le marché.\n\n"
    "Ces ressources sont le levier qui nous permettra de franchir les prochaines étapes "
    "et de prouver la viabilité du système à grande échelle."
),
"tip": "Soyez concret sur les besoins — les partenaires apprécient de savoir exactement à quoi serviront les ressources."
},

# ── 12 ─────────────────────────────────────────────────────────────────────
{
"num": 12, "title": "Priorités d'investissement", "duration": "~1 min",
"speech": (
    "Si je devais résumer nos priorités d'investissement, voici comment nous les voyons.\n\n"
    "En tête : la Recherche et Développement. Améliorer encore notre modèle d'IA, "
    "augmenter la précision de reconnaissance, gérer de nouveaux produits — c'est le cœur de notre valeur.\n\n"
    "Tout aussi prioritaire : l'équipe. Des ingénieurs et techniciens compétents "
    "sont indispensables pour tenir les délais et assurer la qualité.\n\n"
    "Viennent ensuite le déploiement sur les deux premiers sites pilotes, "
    "qui nous permettra de valider le modèle en conditions réelles, "
    "puis l'infrastructure matérielle nécessaire à ce déploiement.\n\n"
    "La communication et le marketing complètent le tableau, pour faire connaître la solution "
    "auprès des commerces ciblés."
),
"tip": "Cette slide rassure les investisseurs sur votre rigueur de gestion — insistez sur l'ordre des priorités."
},

# ── 13 ─────────────────────────────────────────────────────────────────────
{
"num": 13, "title": "Feuille de route — 9 mois", "duration": "~1 min",
"speech": (
    "Notre plan d'action sur les 9 prochains mois est structuré et réaliste.\n\n"
    "Dès le premier mois, nous commençons par améliorer le modèle d'IA — "
    "entraînement sur de nouveaux produits, optimisation de la précision.\n\n"
    "En parallèle, à partir du deuxième mois, le développement logiciel se poursuit : "
    "interface, génération de factures, tableau de bord pour le gérant.\n\n"
    "Au quatrième mois, nous lançons le pilote sur deux sites. "
    "C'est le moment de vérité : tester le système en conditions réelles, "
    "recueillir les retours et ajuster.\n\n"
    "L'évaluation de ces retours occupe les mois 6 à 8, et dès le huitième mois, "
    "nous entamons le déploiement commercial.\n\n"
    "La ligne orange sur le diagramme représente aujourd'hui — nous sommes au mois 3. "
    "Nous avançons selon le plan."
),
"tip": "Pointez la ligne 'aujourd'hui' sur le diagramme — cela montre que vous êtes déjà en mouvement."
},

# ── 14 ─────────────────────────────────────────────────────────────────────
{
"num": 14, "title": "Vision 2028 — L'automatisation pour tous", "duration": "~1 min",
"speech": (
    "Au-delà des 9 premiers mois, notre ambition est claire.\n\n"
    "En 2026, nous aurons validé le prototype et déployé sur 5 sites pilotes au Bénin. "
    "C'est notre base, notre preuve de concept.\n\n"
    "En 2027, nous ouvrons les frontières : Togo, Niger, Côte d'Ivoire. "
    "Trente terminaux actifs dans la région.\n\n"
    "En 2028 et au-delà, automaticCHECK devient une solution SaaS à l'échelle du continent, "
    "avec plus de cent terminaux actifs.\n\n"
    "Et nous ne nous arrêtons pas là. Nous intégrerons le paiement mobile — Orange Money, MTN MoMo — "
    "un assistant vocal multilingue en français, fon, yoruba, et la gestion des stocks en temps réel.\n\n"
    "Notre vision simple : l'automatisation intelligente accessible à tous les commerces africains."
),
"tip": "Parlez de cette vision avec enthousiasme et conviction — c'est le moment d'embarquer émotionnellement votre audience."
},

# ── 15 ─────────────────────────────────────────────────────────────────────
{
"num": 15, "title": "Rejoignez l'aventure", "duration": "~1 min",
"speech": (
    "Nous sommes à un tournant. Nous avons la technologie, l'équipe et la vision. "
    "Ce qu'il nous faut maintenant, c'est vous.\n\n"
    "Si vous êtes un partenaire potentiel, rejoignez notre réseau de distribution "
    "et contribuez à déployer cette solution dans votre région.\n\n"
    "Si vous êtes un investisseur, participez à notre financement et positionnez-vous "
    "sur l'un des marchés technologiques à plus fort potentiel d'Afrique.\n\n"
    "Et si vous dirigez un commerce, proposez-vous comme site pilote : "
    "testez automaticCHECK gratuitement pendant 3 mois et mesurez vous-même la différence.\n\n"
    "Vous pouvez nous contacter directement à club.ia.imsp@gmail.com, "
    "ou nous retrouver à l'IMSP à Porto-Novo."
),
"tip": "Regardez alternativement les trois parties de la salle en nommant chaque profil — chacun doit se sentir interpellé."
},

# ── 16 ─────────────────────────────────────────────────────────────────────
{
"num": 16, "title": "Merci — Questions", "duration": "~30 sec",
"speech": (
    "Merci beaucoup pour votre attention et votre temps.\n\n"
    "automaticCHECK, c'est une idée née ici, à l'IMSP, portée par des étudiants passionnés "
    "qui croient que l'intelligence artificielle peut résoudre des problèmes concrets "
    "dans notre quotidien africain.\n\n"
    "Nous sommes maintenant à votre disposition pour répondre à toutes vos questions."
),
"tip": "Finissez sur un sourire et un 'je suis à votre écoute' — l'ouverture au dialogue est le dernier message que vous laissez."
},

]

# ════════════════════════════════════════════════════════════════════════════
# GÉNÉRATION
# ════════════════════════════════════════════════════════════════════════════
for slide in slides:
    add_slide_heading(doc, slide["num"], slide["title"])
    add_duration(doc, slide["duration"])
    add_speech(doc, slide["speech"])
    add_tip(doc, slide["tip"])

# Pied de page global
doc.add_page_break()
p = doc.add_paragraph(
    "Club d'IA IMSP — Université d'Abomey Calavi, Bénin — Avril 2026\n"
    "Durée totale estimée de la présentation : 15 à 18 minutes"
)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
for run in p.runs:
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(120, 120, 120)

output = r"c:\Users\SARA\Desktop\Caisse - Copy - Copy\speech_presentation.docx"
doc.save(output)
print(f"✅  Fichier généré : {output}")
