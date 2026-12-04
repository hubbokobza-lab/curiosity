"""Génère les trois lampes Rivage (Boîte à Part, design Bouchaud Architectes) en GDL.

Sources : hsf/Éclairage/Rivage 29, Rivage 22, Rivage 20x50 (lues par le sélecteur Rhino).
Archicad : Bibliothèque Rivage/ (.gsm + icônes _img), à charger dans le Gestionnaire de bibliothèques.

Point de départ : _origine/Rivage_29 (objet HBO BOA 2025), corrigé et complété :
- cotes relevées dans les 3dm envoyés à Malàkio (abat-jour 10 mm : 3 mm droits + chanfrein 7 mm x 10 mm) ;
- globe G95 (Ø95) au lieu de Ø100 ;
- abat-jour oblong 20 x 50 en stade, lampe centrée sur le demi-cercle haut, rotation possible ;
- 3D Simple / Esquisse, faute de frappe LOD_3D_DETAILE corrigée ;
- crédits et contact de prescription (manon@boiteapart.com) dans les paramètres, la liste
  (Fabricant, Note) et la documentation de l'objet.

Usage : python3 build_rivage.py [--gsm]
"""
import os, re, shutil, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))
ORIG = os.path.join(ICI, "_origine", "Rivage_29")
HSF = os.path.join(ICI, "hsf", "Éclairage")
GSM = os.path.join(ICI, "Bibliothèque Rivage")
CONV = ("/Applications/Graphisoft/Archicad 28/Archicad 28.app/Contents/MacOS/"
        "LP_XMLConverter.app/Contents/MacOS/LP_XMLConverter")

CONTACT = "manon@boiteapart.com"
EDITEUR = "Boîte à Part"
DESIGNER = "Bouchaud Architectes"

MODELES = [
    # nom, GUID, forme, rayon (demi-largeur), longueur, coût, libellé
    dict(nom="Rivage 29", guid="280A36A2-2B70-C344-9911-A62FD4A9884E", forme=1, r=0.145, l=0.29,
         cout=550, ligne="Modèle rond, Ø 29 cm", court="29 cm"),
    dict(nom="Rivage 22", guid="9794477F-5AF6-4F98-9BF1-C13BBD254EF3", forme=1, r=0.11, l=0.22,
         cout=0, ligne="Modèle rond, Ø 22 cm", court="22 cm"),
    dict(nom="Rivage 20x50", guid="3A7DB460-A490-4195-8C47-662DFDF6C7D0", forme=2, r=0.10, l=0.50,
         cout=0, ligne="Modèle oblong, 20 x 50 cm", court="oblong 20 x 50"),
]

# ---------------------------------------------------------------------------------------------
MASTER = r'''! Lampe Rivage {nom}
! Édition Boîte à Part, design Bouchaud Architectes (2024-2025)
! Prescription, devis, échantillons : manon@boiteapart.com
! Généré par editeurs/Boîte à Part/build_rivage.py : modifier le générateur, pas ce fichier.

! ==============================================================================
! CONSTANTS

SCALE_DETAILED		= 50
SCALE_SIMPLE		= 200

CAMERA_DETAILED		= 4
CAMERA_SIMPLE		= 12

RESOL_DRAFT			= 6

! ==============================================================================
! ENUMS

LOD_2D_MVO			= 1
LOD_2D_SCALE		= 2
LOD_2D_DETAILED		= 3
LOD_2D_SIMPLE		= 4
LOD_2D_DRAFT		= 5

LOD_3D_MVO			= 1
LOD_3D_SCALE		= 2
LOD_3D_DETAILED		= 3
LOD_3D_SIMPLE		= 4
LOD_3D_DRAFT		= 5
LOD_3D_OFF			= 6
LOD_3D_CAMERA		= 7

FORME_RONDE			= 1
FORME_OBLONGUE		= 2

! ==============================================================================
! DIMENSIONS (relevées sur les 3dm Malàkio et les plans de fabrication)

FORME						= {forme}
SCONE_RADIUS				= {r}		! rayon (rond) ou demi-largeur (oblong)
SCONE_LENGTH				= {l}		! longueur hors tout
SCONE_ENTRAXE				= SCONE_LENGTH - 2 * SCONE_RADIUS	! entre centres des demi-cercles
SCONE_THICKNESS				= 10/1000	! abat-jour Malàkio
CHAMFER_STRAIGHT			= 3/1000	! partie droite côté mur
CHAMFER_WIDTH				= 10/1000	! retrait du chanfrein en façade

HOLE_RADIUS					= 51.1/2000

COVER_HEIGHT				= 50/1000	! bague Malàkio Ø136 x 50
COVER_RADIUS				= 136/2000
COVER_THICKNESS				= 10/1000
COVER_INTERIOR_RADIUS		= COVER_RADIUS - COVER_THICKNESS

HOSE_CLAMP_THICKNESS		= 2.5/1000	! bague de serrage laiton
HOSE_CLAMP_HOLE_RADIUS		= HOLE_RADIUS - HOSE_CLAMP_THICKNESS

LAMPE_RADIUS				= 95/2000	! globe porcelaine G95, culot E27

{rotation}
NSEG						= 24		! segments par demi-cercle (oblong)
NP							= 2 * (NSEG + 1)

! ==============================================================================
! CALCULATIONS

LAMPE_PUSH					= LAMPE_RADIUS - SQR(LAMPE_RADIUS**2 - HOSE_CLAMP_HOLE_RADIUS**2)
LAMPE_ANGLE					= 2 * ASN(HOSE_CLAMP_HOLE_RADIUS / LAMPE_RADIUS)
GLOBE_X						= COVER_HEIGHT + SCONE_THICKNESS + LAMPE_RADIUS - LAMPE_PUSH
DEPTH						= GLOBE_X + LAMPE_RADIUS	! saillie totale depuis le mur
'''

SCRIPT_3D = r'''! ==============================================================================
! MAIN
! Repère : origine au mur sur l'axe de la lampe (à ZZYZX du sol), x = saillie hors du mur.
! ==============================================================================
pen 		xx_cont_pen_3D

if GLOB_FEEDBACK_MODE then
	resol		8
else
	resol		gs_resol
endif

if gs_shadow	then
	shadow on
else
	shadow off
endif

gosub "LODs"

end
! ==============================================================================
! SUBROUTINES
! ==============================================================================

"LODs" :
	detLevel = LOD_3D_DETAILED
	if iDetlevel3D = LOD_3D_MVO then
		projectLOD = 0
		check = libraryglobal("LibraryGlobals13", "iDetlevelMVO3D", projectLOD)
		if check > 0 then
			detLevel = projectLOD
		else
			detLevel = LOD_3D_DETAILED
		endif
	endif

	if iDetLevel3D = LOD_3D_SCALE then
		if GLOB_SCALE < SCALE_DETAILED then
			detLevel = LOD_3D_DETAILED
		else
			if GLOB_SCALE < SCALE_SIMPLE then
				detLevel = LOD_3D_SIMPLE
			else
				detLevel = LOD_3D_DRAFT
			endif
		endif
	endif

	if iDetlevel3D = LOD_3D_CAMERA then
		gosub "LOD_Camera_Calculation"
		if distanceCamera < CAMERA_DETAILED then
			detLevel = LOD_3D_DETAILED
		else
			if distanceCamera < CAMERA_SIMPLE then
				detLevel = LOD_3D_SIMPLE
			else
				detLevel = LOD_3D_DRAFT
			endif
		endif
	endif

	if iDetlevel3D = LOD_3D_DETAILED	then detLevel = LOD_3D_DETAILED
	if iDetlevel3D = LOD_3D_SIMPLE		then detLevel = LOD_3D_SIMPLE
	if iDetlevel3D = LOD_3D_DRAFT		then detLevel = LOD_3D_DRAFT
	if iDetlevel3D = LOD_3D_OFF			then end

	gosub "LOD_selection"
return

! ------------------------------------------------------------------------------
"LOD_Camera_Calculation" :
	distanceX = GLOB_EYEPOS_X - SYMB_POS_X
	distanceY = GLOB_EYEPOS_Y - SYMB_POS_Y
	distanceZ = GLOB_EYEPOS_Z - SYMB_POS_Z
	distanceCamera = sqr(distanceX**2 + distanceY**2 + distanceZ**2)
return

! ------------------------------------------------------------------------------
"LOD_selection" :
	if detLevel = LOD_3D_DRAFT then
		resol RESOL_DRAFT
		gosub "Geometry_Simple"
	endif
	if detLevel = LOD_3D_SIMPLE then
		resol min(gs_resol, 16)
		gosub "Geometry_Simple"
	endif
	if detLevel = LOD_3D_DETAILED then gosub "Geometry_Detailed"
return

! ------------------------------------------------------------------------------
"Geometry_Simple" :
	addz ZZYZX
	gosub "Hotspots_Fixed"
	rotx ROTATION

	material xx_mat_lightshade
	roty 90
	cylind COVER_HEIGHT, COVER_RADIUS
	addz COVER_HEIGHT
	if FORME = FORME_RONDE then
		cylind SCONE_THICKNESS, SCONE_RADIUS
	else
		rr = SCONE_RADIUS
		gosub "Contour_Oblong"
		prism_ NP, SCONE_THICKNESS, get(nsp)
	endif
	del 2

	material xx_mat_light_globe
	addx GLOBE_X
	sphere LAMPE_RADIUS
	del 1

	del 2
return

! ------------------------------------------------------------------------------
"Geometry_Detailed" :
	addz ZZYZX
	gosub "Hotspots_Fixed"
	rotx ROTATION

	! bague Malàkio Ø136 x 50 (côté mur)
	material xx_mat_lightshade
	put 0, COVER_INTERIOR_RADIUS, 0+2,
		COVER_HEIGHT, COVER_INTERIOR_RADIUS, 0+2,
		COVER_HEIGHT, COVER_RADIUS, 0+2,
		0, COVER_RADIUS, 0+2,
		0, COVER_INTERIOR_RADIUS, -1
	revolve nsp/3, 360, 1+2,
		get(nsp)

	! abat-jour Malàkio : 3 mm droits puis chanfrein vers la façade
	if FORME = FORME_RONDE then
		put COVER_HEIGHT, HOLE_RADIUS, 0+2,
			COVER_HEIGHT, SCONE_RADIUS, 0+2,
			COVER_HEIGHT + CHAMFER_STRAIGHT, SCONE_RADIUS, 0+2,
			COVER_HEIGHT + SCONE_THICKNESS, SCONE_RADIUS - CHAMFER_WIDTH, 0+2,
			COVER_HEIGHT + SCONE_THICKNESS, HOLE_RADIUS, 0+2,
			COVER_HEIGHT, HOLE_RADIUS, -1
		revolve nsp/3, 360, 1+2,
			get(nsp)
	else
		gosub "Abat_jour_oblong"
	endif

	! bague de serrage laiton
	material xx_mat_hose_clamp
	put COVER_HEIGHT + SCONE_THICKNESS, HOLE_RADIUS, 0+2,
		COVER_HEIGHT + SCONE_THICKNESS, HOSE_CLAMP_HOLE_RADIUS, 0+2,
		COVER_HEIGHT + SCONE_THICKNESS - HOSE_CLAMP_THICKNESS, HOSE_CLAMP_HOLE_RADIUS, 0+2,
		COVER_HEIGHT + SCONE_THICKNESS - HOSE_CLAMP_THICKNESS, HOLE_RADIUS, 0+2,
		COVER_HEIGHT + SCONE_THICKNESS, HOLE_RADIUS, -1
	revolve nsp/3, 360, 1+2,
		get(nsp)

	! globe porcelaine G95
	material xx_mat_light_globe
	addx GLOBE_X
	sphere LAMPE_RADIUS
	del 1

	del 2
return

! ------------------------------------------------------------------------------
! Abat-jour en stade, dans le plan de la plaque : z local = saillie, x local vers le bas.
! La lampe est au centre du demi-cercle haut.
"Abat_jour_oblong" :
	addx COVER_HEIGHT
	roty 90

	rr = SCONE_RADIUS
	gosub "Contour_Oblong"
	prism_ NP, CHAMFER_STRAIGHT, get(nsp)

	rr = SCONE_RADIUS - CHAMFER_WIDTH
	gosub "Contour_Oblong"
	prism_ NP, SCONE_THICKNESS, get(nsp)

	! facettes du chanfrein
	rOut = SCONE_RADIUS
	rIn  = SCONE_RADIUS - CHAMFER_WIDTH
	for i = 1 to NP
		j = i + 1
		if j > NP then j = 1
		k = i : rr = rOut : gosub "Point_Oblong" : x1 = px : y1 = py
		k = j : gosub "Point_Oblong" : x2 = px : y2 = py
		rr = rIn : gosub "Point_Oblong" : x3 = px : y3 = py
		k = i : gosub "Point_Oblong" : x4 = px : y4 = py
		plane 4,	x1, y1, CHAMFER_STRAIGHT,	x2, y2, CHAMFER_STRAIGHT,
					x3, y3, SCONE_THICKNESS,	x4, y4, SCONE_THICKNESS
	next i

	del 2
return

"Contour_Oblong" :
	for k = 1 to NP
		st = 11
		if k = 1 or k = NSEG + 1 or k = NSEG + 2 or k = NP then st = 15
		gosub "Point_Oblong"
		put px, py, st
	next k
return

"Point_Oblong" :	! k (1..NP), rr -> px, py ; sens trigonométrique
	if k <= NSEG + 1 then
		a = 90 + 180 * (k - 1) / NSEG
		px = rr * cos(a)
	else
		a = 270 + 180 * (k - NSEG - 2) / NSEG
		px = SCONE_ENTRAXE + rr * cos(a)
	endif
	py = rr * sin(a)
return

! ==============================================================================
! HOTSPOTS

"Hotspots_Fixed" :
	h = 100
	hotspot 0, 0, 0, h			: h = h + 1
	hotspot DEPTH, 0, 0, h		: h = h + 1
return
'''

SCRIPT_2D = r'''! ==============================================================================
! MAIN
! ==============================================================================
pen 		gs_cont_pen
line_type	xx_line_type
fill		gs_fill_type

define style	"AnnoStyle" Avenir, 0.5, 7, 0
style 			"AnnoStyle"

gosub "LODs"

end

! ==============================================================================
! SUBROUTINES
! ==============================================================================

"LODs" :
	detLevel = LOD_2D_DETAILED
	if iDetlevel2D = LOD_2D_MVO then
		projectLOD = 0
		check = libraryglobal("LibraryGlobals13", "iDetlevelMVO2D", projectLOD)
		if check > 0 then
			detLevel = projectLOD
		else
			detLevel = LOD_2D_DETAILED
		endif
	endif

	if iDetLevel2D = LOD_2D_SCALE then
		if GLOB_SCALE < SCALE_DETAILED then
			detLevel = LOD_2D_DETAILED
		else
			if GLOB_SCALE < SCALE_SIMPLE then
				detLevel = LOD_2D_SIMPLE
			else
				detLevel = LOD_2D_DRAFT
			endif
		endif
	endif

	if iDetlevel2D = LOD_2D_DETAILED	then detLevel = LOD_2D_DETAILED
	if iDetlevel2D = LOD_2D_SIMPLE		then detLevel = LOD_2D_SIMPLE
	if iDetlevel2D = LOD_2D_DRAFT		then detLevel = LOD_2D_DRAFT

	gosub "Hotspots"
	if detLevel = LOD_2D_DRAFT			then gosub "Geometry_Draft"
	if detLevel = LOD_2D_SIMPLE			then gosub "Geometry_Simple"
	if detLevel = LOD_2D_DETAILED		then gosub "Geometry_Detailed"
return

! ------------------------------------------------------------------------------
"Geometry_Draft" :	! symbole de point lumineux
	circle2 LAMPE_RADIUS, 0, LAMPE_RADIUS
	add2 LAMPE_RADIUS, 0
	for i = 45 to 315 step 90
		line2 0, 0, LAMPE_RADIUS * cos(i), LAMPE_RADIUS * sin(i)
	next i
	del 1
	text2 LAMPE_RADIUS, LAMPE_RADIUS, xx_tag
return

! ------------------------------------------------------------------------------
"Geometry_Simple" :
	if FORME = FORME_RONDE and abs(ROTATION) < 0.01 then
		rect2 0, -SCONE_RADIUS, COVER_HEIGHT + SCONE_THICKNESS, SCONE_RADIUS
		circle2 GLOBE_X, 0, LAMPE_RADIUS
	else
		project2 3, 270, 2
	endif
return

! ------------------------------------------------------------------------------
"Geometry_Detailed" :
	if FORME = FORME_OBLONGUE then
		project2 3, 270, 2
	else
		poly2_ 5, 1+2,
			0, COVER_RADIUS, 1,
			COVER_HEIGHT, COVER_RADIUS, 1,
			COVER_HEIGHT, -COVER_RADIUS, 1,
			0, -COVER_RADIUS, 1,
			0, COVER_RADIUS, -1

		poly2_ 5, 1+2,
			COVER_HEIGHT, SCONE_RADIUS, 1,
			COVER_HEIGHT + CHAMFER_STRAIGHT, SCONE_RADIUS, 1,
			COVER_HEIGHT + CHAMFER_STRAIGHT, -SCONE_RADIUS, 1,
			COVER_HEIGHT, -SCONE_RADIUS, 1,
			COVER_HEIGHT, SCONE_RADIUS, -1

		poly2_ 5, 1+2,
			COVER_HEIGHT + CHAMFER_STRAIGHT, SCONE_RADIUS, 1,
			COVER_HEIGHT + SCONE_THICKNESS, SCONE_RADIUS - CHAMFER_WIDTH, 1,
			COVER_HEIGHT + SCONE_THICKNESS, -SCONE_RADIUS + CHAMFER_WIDTH, 1,
			COVER_HEIGHT + CHAMFER_STRAIGHT, -SCONE_RADIUS, 1,
			COVER_HEIGHT + CHAMFER_STRAIGHT, SCONE_RADIUS, -1

		poly2_ 5, 1+2,
			COVER_HEIGHT + SCONE_THICKNESS, HOSE_CLAMP_HOLE_RADIUS, 1,
			COVER_HEIGHT + SCONE_THICKNESS, -HOSE_CLAMP_HOLE_RADIUS, 1,
			GLOBE_X, 0, 900,
			LAMPE_RADIUS, 360 - LAMPE_ANGLE, 4015,
			COVER_HEIGHT + SCONE_THICKNESS, HOSE_CLAMP_HOLE_RADIUS, -1
	endif
return

! ==============================================================================
! HOTSPOTS

"Hotspots" :
	h = 100
	hotspot2 0, 0, h					: h = h + 1
	hotspot2 DEPTH, 0, h				: h = h + 1
	if abs(ROTATION) < 0.01 then
		hotspot2 0, SCONE_RADIUS, h		: h = h + 1
		hotspot2 0, -SCONE_RADIUS, h	: h = h + 1
	endif
return
'''

SCRIPT_UI = r'''! ==============================================================================
! MAIN
! ==============================================================================

ui_dialog "Lampe Rivage {court}, Boîte à Part"

pages = 3

dim title [3]
	title [1] = "Lampe Rivage"
	title [2] = "Représentation 2D"
	title [3] = "Représentation 3D"

dim icon [3]
	icon [1] = "menu_settings"
	icon [2] = "menu_2D"
	icon [3] = "menu_3D"

for page = 1 to pages
	ui_page page, -1, title[page], icon[page]
	ui_current_page gs_ui_current_page
	gosub page
next page

end

! ==============================================================================
! SUBROUTINES
! ==============================================================================
1 :
	x1 = 5 : x2 = 120 : dx1 = 110 : dx2 = 100 : y = 5

	ui_style 0, 1
	ui_outfield "Lampe Rivage, {court}", x1, y, 220, 18
	ui_style 0, 0
	y = y + 22
	ui_outfield "Applique murale décorative, IP44", x1, y, 220, 15 : y = y + 15
	ui_outfield "{ligne}", x1, y, 220, 15 : y = y + 15
	ui_outfield "Abat-jour Malàkio, globe G95 E27", x1, y, 220, 15 : y = y + 24

	ui_outfield "Hauteur de l'axe", x1, y + 3, dx1, 18
	ui_infield "ZZYZX", x2, y, dx2, 20 : y = y + 25
	ui_outfield "Identifiant", x1, y + 3, dx1, 18
	ui_infield "xx_tag", x2, y, dx2, 20 : y = y + 25
{ui_rotation}
	ui_pict "#logo_boite_a_part", x1, 185, 130, 65, 1+2

	ui_separator 230, 5, 230, 250

	x1 = 245 : x2 = 365
	y = 5
	ui_style 0, 1
	ui_outfield "Matériaux", x1, y, dx1, 18
	ui_style 0, 0
	y = y + 22
	ui_outfield "Abat-jour", x1, y + 3, dx1, 18
	ui_infield "xx_mat_lightshade", x2, y, dx2, 20 : y = y + 25
	ui_outfield "Bague de serrage", x1, y + 3, dx1, 18
	ui_infield "xx_mat_hose_clamp", x2, y, dx2, 20 : y = y + 25
	ui_outfield "Globe", x1, y + 3, dx1, 18
	ui_infield "xx_mat_light_globe", x2, y, dx2, 20 : y = y + 30

	ui_style 0, 1
	ui_outfield "Prescrire Rivage", x1, y, 220, 18
	ui_style 0, 0
	y = y + 20
	ui_outfield "Édition Boîte à Part, design Bouchaud Architectes", x1, y, 225, 15 : y = y + 16
	ui_outfield "Devis, échantillons : Manon, manon@boiteapart.com", x1, y, 225, 15 : y = y + 18
	ui_button ui_link, "Écrire à Manon", x1, y, 105, 22, 11, "mailto:manon@boiteapart.com?subject=Prescription%20lampe%20Rivage%20{court_url}"
	ui_button ui_link, "Bouchaud Architectes", x1 + 110, y, 110, 22, 12, "https://bouchaudarchitectes.com"
	y = y + 28
	ui_outfield "Fabriqué par AzureLighting à Rambouillet", x1, y, 225, 13 : y = y + 14
	ui_outfield "et Malàkio en Pays de la Loire", x1, y, 225, 13
return

! ------------------------------------------------------------------------------
2 :
	id = 1
	n = 1
	ui_listfield id, 0, 5, 444, 266, 1
	ui_listitem n, id, "iDetlevel2D", 0, "list_iDetlevel2D" : n = n + 1
	ui_listitem n, id, "xx_2D" : n = n + 1
	ui_listitem n, id, "gs_cont_pen", 1, "list_pen" : n = n + 1
	ui_listitem n, id, "xx_line_type", 1, "list_line_type" : n = n + 1
	ui_listitem n, id, "gs_fill_type", 1, "list_fill_type" : n = n + 1
return

! ------------------------------------------------------------------------------
3 :
	id = 2
	n = 1
	ui_listfield id, 0, 5, 444, 266, 1
	ui_listitem n, id, "iDetlevel3D", 0, "list_iDetlevel3D" : n = n + 1
	ui_listitem n, id, "xx_3D" : n = n + 1
	ui_listitem n, id, "gs_resol", 1, "list_resol" : n = n + 1
	ui_listitem n, id, "gs_shadow", 1, "list_shadow" : n = n + 1
	ui_listitem n, id, "xx_mat_lightshade" : n = n + 1
	ui_listitem n, id, "xx_mat_hose_clamp" : n = n + 1
	ui_listitem n, id, "xx_mat_light_globe" : n = n + 1
return
'''

UI_ROTATION = '''	ui_outfield "Rotation plaque", x1, y + 3, dx1, 18
	ui_infield "xx_rotation", x2, y, dx2, 20 : y = y + 25
'''

SCRIPT_VL = r'''! ==============================================================================
! MULTIPLE CHOICES

values{{2}} "iDetlevel2D"	LOD_2D_MVO,			"Selon les options de vue",
						LOD_2D_SCALE,		"Selon l'échelle",
						LOD_2D_DETAILED,	"Détaillé",
						LOD_2D_SIMPLE,		"Simple",
						LOD_2D_DRAFT,		"Esquisse"

values{{2}} "iDetlevel3D"	LOD_3D_MVO,			"Selon les options de vue",
						LOD_3D_SCALE,		"Selon l'échelle",
						LOD_3D_CAMERA,		"Selon la distance caméra",
						LOD_3D_DETAILED,	"Détaillé",
						LOD_3D_SIMPLE,		"Simple",
						LOD_3D_DRAFT,		"Esquisse",
						LOD_3D_OFF,			"Masqué"
{vl_rotation}
! ==============================================================================
! PARAMETERS UPDATES

lock "xx_editeur", "xx_designer", "xx_contact"
hideparameter all "A", "B"
'''

VL_ROTATION = '''
values "xx_rotation" range [0, 360)
'''

DOCS = '''﻿<?xml version="1.0" encoding="UTF-8"?>
<libpartdocs>
	<Copyright>
		<Author>Bouchaud Architectes pour Boîte à Part</Author>
		<License>
			<Type>CC BY</Type>
			<Version>4.0</Version>
		</License>
	</Copyright>
	<Keywords SectVersion="1" SectionFlags="0" SubIdent="0">
		<![CDATA[Lampe, Rivage, Applique murale, luminaire, éclairage, décoration, Boîte à Part, Bouchaud Architectes, Malàkio, IP44, Sanitaire, Salle de bains, Extérieur, prescription, ]]>
	</Keywords>
	<CommentSection>
		<![CDATA[Lampe Rivage, {ligne}
Applique murale décorative, IP44 (sanitaires zones 2 et 3, extérieur hors sol)
Abat-jour et bague Malàkio, bague de serrage laiton, globe porcelaine G95 E27
Édition Boîte à Part, design Bouchaud Architectes (2024-2025)
Fabriqué par AzureLighting (Rambouillet) et Malàkio (Pays de la Loire)
Prescription, devis, échantillons : Manon, manon@boiteapart.com]]>
	</CommentSection>
</libpartdocs>
'''


def param_string(name, desc, value):
    return ('\t\t<String Name="%s">\n\t\t\t<Description><![CDATA["%s"]]></Description>\n'
            '\t\t\t<Flags>\n\t\t\t\t<ParFlg_Child/>\n\t\t\t</Flags>\n'
            '\t\t\t<Value><![CDATA["%s"]]></Value>\n\t\t</String>\n' % (name, desc, value))


def set_value(xml, name, value):
    """Remplace la valeur d'un paramètre (premier <Value> après Name="...")."""
    pat = re.compile(r'(Name="%s">.*?<Value>)(.*?)(</Value>)' % re.escape(name), re.S)
    assert pat.search(xml), name
    return pat.sub(lambda m: m.group(1) + value + m.group(3), xml, count=1)


def set_desc(xml, name, desc):
    pat = re.compile(r'(Name="%s">\s*<Description><!\[CDATA\[)(.*?)(\]\]>)' % re.escape(name), re.S)
    assert pat.search(xml), name
    return pat.sub(lambda m: m.group(1) + '"%s"' % desc + m.group(3), xml, count=1)


def lire(fn):
    with open(fn, encoding="utf-8-sig") as f:
        return f.read().replace("\r\n", "\n").replace("\r", "\n")


def ecrire(fn, txt, bom=True):
    os.makedirs(os.path.dirname(fn), exist_ok=True)
    with open(fn, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        f.write(txt.lstrip("﻿").replace("\n", "\r\n"))


def build(m):
    oblong = m["forme"] == 2
    dst = os.path.join(HSF, m["nom"])
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(os.path.join(dst, "scripts"))
    for f in ("ancestry.xml", "calledmacros.xml"):
        shutil.copy(os.path.join(ORIG, f), dst)
    if m["guid"] == "280A36A2-2B70-C344-9911-A62FD4A9884E":  # même objet que Rivage_29.gsm : on garde sa vignette
        shutil.copytree(os.path.join(ORIG, "images"), os.path.join(dst, "images"))
    data = lire(os.path.join(ORIG, "libpartdata.xml"))
    data = re.sub(r"<MainGUID>.*?</MainGUID>", "<MainGUID>%s</MainGUID>" % m["guid"], data, count=1)
    if not os.path.exists(os.path.join(dst, "images")):
        data = re.sub(r"\s*<Picture [^>]*/>", "", data)
    ecrire(os.path.join(dst, "libpartdata.xml"), data)
    ecrire(os.path.join(dst, "libpartdocs.xml"), DOCS.format(**m))

    xml = lire(os.path.join(ORIG, "paramlist.xml"))
    depth = 0.05 + 0.01 + 0.0475 * 2  # saillie approximative, pour A
    xml = set_value(xml, "A", "%.4f" % depth)
    xml = set_value(xml, "B", "%.4f" % (2 * m["r"]))
    xml = set_desc(xml, "ZZYZX", "Hauteur de l'axe de la lampe")
    xml = set_value(xml, "ZZYZX", "1.8")
    xml = set_value(xml, "xx_tag", '<![CDATA["Rivage %s"]]>' % m["court"])
    xml = set_value(xml, "gs_list_cost", str(m["cout"]))
    xml = set_value(xml, "gs_list_manufacturer", '<![CDATA["%s"]]>' % EDITEUR)
    note = "Design %s. Prescription, devis : Manon, %s" % (DESIGNER, CONTACT)
    xml = set_value(xml, "gs_list_note", '<![CDATA["%s"]]>' % note)
    ajout = (param_string("xx_editeur", "Éditeur", EDITEUR)
             + param_string("xx_designer", "Design", DESIGNER)
             + param_string("xx_contact", "Contact prescription", CONTACT))
    if oblong:
        ajout += ('\t\t<Angle Name="xx_rotation">\n\t\t\t<Description><![CDATA["Rotation de la plaque"]]>'
                  '</Description>\n\t\t\t<Flags>\n\t\t\t\t<ParFlg_Child/>\n\t\t\t</Flags>\n'
                  '\t\t\t<Value>0</Value>\n\t\t</Angle>\n')
    i = xml.index("</String>", xml.index('Name="xx_tag"')) + len("</String>\n")
    xml = xml[:i] + ajout + xml[i:]
    ecrire(os.path.join(dst, "paramlist.xml"), xml)

    rot = "ROTATION\t\t\t\t\t= xx_rotation\t! rotation de la plaque autour de l'axe" if oblong \
        else "ROTATION\t\t\t\t\t= 0"
    sc = os.path.join(dst, "scripts")
    ecrire(os.path.join(sc, "1d.gdl"), MASTER.format(rotation=rot, **m))
    ecrire(os.path.join(sc, "2d.gdl"), SCRIPT_2D)
    ecrire(os.path.join(sc, "3d.gdl"), SCRIPT_3D)
    ecrire(os.path.join(sc, "ui.gdl"), SCRIPT_UI.format(
        ui_rotation=UI_ROTATION if oblong else "", court_url=m["court"].replace(" ", "%20"), **m))
    ecrire(os.path.join(sc, "vl.gdl"), SCRIPT_VL.format(vl_rotation=VL_ROTATION if oblong else ""))
    print("HSF", dst)


def gsm():
    if os.path.exists(GSM):
        shutil.rmtree(GSM)
    os.makedirs(GSM)
    r = subprocess.run([CONV, "hsf2l", HSF, GSM], capture_output=True, text=True)
    print(r.stdout[-2000:], r.stderr[-2000:], "code", r.returncode)
    shutil.copytree(os.path.join(ICI, "_img"), os.path.join(GSM, "_img"))


if __name__ == "__main__":
    for m in MODELES:
        build(m)
    if "--gsm" in sys.argv:
        gsm()
