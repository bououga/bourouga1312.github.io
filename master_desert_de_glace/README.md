# Désert de glace : masters

Dossier `final/` : la version à écouter et à diffuser, la v7 (MP3 320 kbps et WAV 24 bits, 44,1 kHz).
Mesures : -12,8 LUFS intégrés, true peak -1,75 dBTP (-1,48 dBTP après décodage MP3), mono-compatible.
Chaque version porte désormais son numéro dans le nom du fichier.

## Versions

| Version | Contenu |
|---|---|
| v1 | Mastering classique : EQ, compression, limiteur |
| v2 | Calée sur le mix de référence « J'me barre » : sub synthétique, EQ en boucle fermée |
| v3 | Générateurs d'octave sur tout le mix, voix doublée, 96 kHz. Trop marquée |
| v4 | v2 avec la voix traitée (restauration, correction, émulation TLM 103). Voix trop en avant |
| v5 | v2 avec voix traitée en douceur, aigus régénérés sur l'instru seul, voix recalée dans l'instru. Grave trop fort sur écouteurs filaires, voix doublée en grave |
| v6 | v5 reprise avec nettoyage avant régénération, grave générée depuis l'instru nettoyé seul, grave abaissé de 2,8 dB et contrôlé, voix corrigée par consensus de deux enregistrements |
| v7 (final) | v6 avec le grave reculé d'un palier pendant que la voix chante. L'instru seul ne bouge pas |

## Dossiers

- `final/` : le master retenu (v7).
- `comparaisons/` : extrait de 14 s (113 s à 127 s, le passage le plus chargé en grave), A = v5, B = v6, au même niveau.
- `comparaisons/paliers_grave_voix/` : extrait de 100 s à 114 s (voix et grave ensemble) au palier 0 (v6), 1 (v7), 2 et 3.
- `essais_voix/` : essais sur la voix seule (original contre version corrigée).
- `banc_appareils/` : simulation d'écoute sur 9 classes d'appareils, codecs, voiture, mono. `resultats_paliers.txt` pour la v7.
- `versions_precedentes/` : v1 à v6.
- `scripts/` : toute la chaîne. Les chemins `W` et `O` en tête de script sont à adapter.

## Ce qui change dans la v7

Retour d'écoute sur la v6 : instru parfait, sub un peu fort sur la voix.
Mesure sur les 117 s où la voix chante : sous 120 Hz, la voix pèse 20 à 24 dB de moins que l'instru (1 % de l'énergie). Le sub entendu sur la voix est donc celui de l'instru, qui continue pendant le chant.

Le correctif recule ce grave seulement pendant le chant, piloté par l'enveloppe de la voix séparée (attaque 30 ms, relâche 250 ms). Un palier vaut 1,2 dB sur 25-60 Hz, 0,8 dB sur 60-120 Hz et 0,4 dB sur 120-250 Hz, pour garder le corps de la voix. Le niveau intégré reste à -12,8 LUFS.

| Palier | Grave/médiums, voix active | Grave/médiums, instru seul | AAC 128 kbps après décodage |
|---|---|---|---|
| 0 (v6) | +2,53 dB | +4,57 dB | -0,48 dBTP |
| 1 (v7) | +1,80 dB | +4,50 dB | -0,12 dBTP |
| 2 | +1,08 dB | +4,44 dB | +1,87 dBTP, à corriger avant diffusion |
| 3 | +0,39 dB | +4,38 dB | +0,30 dBTP, à corriger avant diffusion |

Grave/médiums : niveau 25-120 Hz moins niveau 300-3000 Hz. La corrélation voix/grave (voix doublée) reste au niveau de l'instru naturel à tous les paliers.

Essais écartés parce qu'ils modifient l'instru de la v6 : un limiteur sur la bande grave (sub de l'instru seul -0,7 dB, AAC 128 kbps à +1,9 dBTP), le lissage de l'EQ (couleur changée, écart à la référence 4,5 dB au lieu de 4,1) et un multibande grave plus doux.

Le morceau original (175 s) a permis de retrouver le montage de la version courte : coupes vers 4,5 s, 69,6 s et 140,2 s, fondu de sortie de 3,2 s. Il est gardé en réserve, la v7 part de la version courte.

## Ce qui change dans la v6

1. Nettoyage avant toute régénération : restauration spectrale de l'instru et de la voix, atténuation des résonances étroites. Les générateurs travaillent ensuite sur une base propre.
2. Le sub synthétique n'est plus tiré du mix complet mais de l'instru nettoyé seul. Dans v5, la bande 110-200 Hz contenait la voix, et sa descente d'une octave créait un double de la voix dans le grave. Mesure : corrélation entre l'enveloppe de la voix et celle du grave (40-100 Hz) de 0,20 pour v5, 0,05 pour la v6 (0,06 pour l'instru naturel seul, 0,02 pour la référence).
3. Cible de grave abaissée de 2,5 dB sous 100 Hz, un limiteur dynamique de grave (rapport 25-120 Hz sur 300-3000 Hz, 2:1, 4 dB maximum) et un recul de 0,8 dB sur 60-250 Hz quand la voix chante. Le grain d'origine reste : les générateurs s'ajoutent en parallèle, rien n'est remplacé.
4. Résultat sur la simulation d'écouteurs : charge en grave (25-200 Hz moins 300-3000 Hz) abaissée de 2,8 dB en médiane sur tous les appareils à écouteurs, enceinte Bluetooth et voiture. Variation du grave d'une fenêtre à l'autre inchangée (pas de pompage), plage de niveau resserrée de 23 à 19 dB.
5. Correction du micro d'ordi : seules les corrections confirmées par deux enregistrements indépendants sont gardées (la voix du morceau et la prise brute « Prise 9 » d'un autre titre, même chaîne d'enregistrement), à 35 %. Sur la prise brute, le bruit de fond est à -76 dB pour une voix à -24 dB : le micro n'est pas bruyant, le défaut est la coloration. Le nettoyage de bruit reste donc très léger.

Trois réglages de grave ont été comparés (A, B, C). C est retenu pour la v6 : même baisse de grave que A et B, et seul à passer tous les codecs sans dépassement (AAC 128 kbps après décodage : -0,48 dBTP, contre +1,2 et +2,7 dBTP pour A et B).

## Reproduire

1. Séparer la voix : `python3 -m demucs -n htdemucs --two-stems=vocals -o sep2 src.wav`, puis pareil sur la référence.
2. `final_prep.py` prépare le mélange (nettoyage, voix traitée, instru enrichi). Utilise `voc_consensus.json`, produit par `analyse_prises.py`.
3. `run_master.sh v6 2.5 2.0 0.8 0` lance les deux passes de `final_master.py` et donne la v6. Ensuite `run_master.sh v7 2.5 2.0 0.8 1 v6` donne la v7 : palier 1, avec l'EQ de la v6 (`eq_extra_v6.json`) pour que la boucle fermée ne remonte pas le grave reculé. Paliers 2 et 3 : `run_master.sh p2 2.5 2.0 0.8 2 v6` et `run_master.sh p3 2.5 2.0 0.8 3 v6`.
4. `final_export.py` écrit le WAV 24 bits (bruit TPDF), le MP3 320 kbps, les extraits par palier et le graphique. `v6_export.py` fait la même chose pour la v6.
5. `banc_final.py` contrôle le résultat (appareils dont écouteurs filaires, voix doublée, codecs). `mesure_paliers.py v7 p2 p3` compare les paliers à la v6 (voix active contre instru seul, voix doublée, codecs).
Les anciennes versions sont reproductibles avec `v5_prep.py` et `v5_master.py`.

## Limites du banc d'appareils

Les appareils sont des approximations de classes (téléphone, TV, voiture...) et non des mesures de modèles précis.
L'équilibre est comparé au mix de référence, qui a un genre différent. Il ne remplace pas une écoute sur de vrais appareils.
