# Désert de glace : masters

Dossier `final/` : la version à écouter et à diffuser (MP3 320 kbps et WAV 24 bits, 44,1 kHz).
Mesures : -12,8 LUFS intégrés, true peak -1,75 dBTP, crête de 11,6 dB, mono-compatible.

## Versions

| Version | Contenu |
|---|---|
| v1 | Mastering classique : EQ, compression, limiteur |
| v2 | Calée sur le mix de référence « J'me barre » : sub synthétique, EQ en boucle fermée |
| v3 | Générateurs d'octave sur tout le mix, voix doublée, 96 kHz. Trop marquée |
| v4 | v2 avec la voix traitée (restauration, correction, émulation TLM 103). Voix trop en avant |
| final | v2 avec voix traitée en douceur, aigus régénérés sur l'instru seul, voix recalée dans l'instru |

## Dossiers

- `final/` : le master retenu.
- `comparaisons/` : extrait de 14 s (23,5 s à 37,5 s), A = v2, B = final, au même niveau.
- `essais_voix/` : essais sur la voix seule (original contre version corrigée).
- `banc_appareils/` : simulation d'écoute sur 9 classes d'appareils, codecs, voiture, mono.
- `versions_precedentes/` : v1 à v4.
- `scripts/` : toute la chaîne. Les chemins `W` et `O` en tête de script sont à adapter.

## Reproduire

1. Séparer la voix : `python3 -m demucs -n htdemucs --two-stems=vocals -o sep2 src.wav`, puis pareil sur la référence.
2. `final_prep.py` prépare le mélange (voix traitée, instru enrichi).
3. `final_master.py` (une première fois sans argument, puis avec un argument pour la seconde passe d'EQ).
4. `banc_appareils.py` contrôle le résultat.

## Limites du banc d'appareils

Les appareils sont des approximations de classes (téléphone, TV, voiture...) et non des mesures de modèles précis.
L'équilibre est comparé au mix de référence, qui a un genre différent. Il ne remplace pas une écoute sur de vrais appareils.
