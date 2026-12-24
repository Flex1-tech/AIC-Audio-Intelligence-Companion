# AIC v2.1.1

Cette version corrige l'analyse, qui pouvait échouer sur tous les morceaux dans l'application installée. **La mise à jour est conseillée à tous.**

## Mise à jour depuis la v2.1.0

Installez la v2.1.1 **par-dessus** l'ancienne, sans désinstaller d'abord : le désinstalleur de la v2.1.0 efface tout le dossier d'installation, y compris les fichiers personnels qui s'y trouvent. La v2.1.1 corrige ce problème.

Les morceaux déjà analysés le seront à nouveau une fois, car l'analyse est devenue plus fidèle au modèle.

## Corrections

- L'analyse fonctionne de nouveau dans l'application installée.
- Un fichier défectueux n'interrompt plus l'analyse des autres.
- Un cache interne abîmé ne fait plus planter AIC à chaque lancement.
- Un import qui échoue ne laisse plus l'application bloquée.
- Des fichiers audio valides ne sont plus refusés à l'import.
- La lecture des morceaux et l'ouverture des dossiers sont corrigées sous Windows, Linux et macOS.

## Nouveautés

- **Votre bibliothèque est conservée** : morceaux, likes et réglages sont retrouvés au lancement suivant.
- **L'analyse peut être arrêtée** et affiche sa progression. Les morceaux déjà analysés sont gardés.
- **AIC ménage votre ordinateur** : environ deux fois moins de processeur et de mémoire pendant l'analyse.
- **FFmpeg est fourni** avec les versions Windows et Linux.
- **Recommandations plus justes** : les morceaux sont préparés comme pour l'entraînement du modèle MusiCNN.
- La fenêtre de résultat de la playlist a été refaite.

## Téléchargement

| Système | Fichier | Taille | v2.1.0 |
|---|---|---|---|
| Windows (conseillé) | `AIC-Setup-v2.1.1.exe` | environ 200 Mo | 319 Mo |
| Windows, sans installation | `AIC-Portable-v2.1.1.zip` | environ 350 Mo | 595 Mo |
| Linux | `AIC-v2.1.1.AppImage` | environ 350 Mo | 585 Mo |
| macOS (Apple Silicon) | `AIC-v2.1.1.dmg` | environ 270 Mo | 535 Mo |

`SHA256SUMS.txt` permet de vérifier les fichiers téléchargés.

- **macOS** : FFmpeg n'est pas fourni. Installez-le avec `brew install ffmpeg`.
- **Windows et macOS** : l'application n'est pas signée par un certificat, le système peut donc afficher un avertissement au premier lancement.

## Licence

AIC est réservé à un usage non commercial (PolyForm Noncommercial 1.0.0), tout comme le modèle MusiCNN de l'Universitat Pompeu Fabra. Les licences des composants sont dans `THIRD_PARTY_NOTICES.md`.
