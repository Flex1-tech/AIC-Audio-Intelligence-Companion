# Composants tiers

AIC est distribué sous licence PolyForm Noncommercial 1.0.0 (voir `LICENSE`).
Les composants ci-dessous gardent leur propre licence, qui s'applique à la place de celle d'AIC.

## Modèle d'analyse musicale : MusiCNN

- Fichier : `assets/msd-musicnn-1.onnx`, non modifié
- Auteurs : Music Technology Group, Universitat Pompeu Fabra (Barcelone), 2019-2021. Architecture de Jordi Pons.
- Source : https://essentia.upf.edu/models/feature-extractors/musicnn/
- Conditions : https://essentia.upf.edu/models/LICENSE

**Usage non commercial uniquement.** Selon la page consultée, les auteurs citent la licence Creative Commons
[BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode) ou
[BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/legalcode).
Un usage commercial demande une licence distincte, à obtenir auprès d'eux : https://www.upf.edu/web/mtg/contact

L'architecture MusiCNN dérive d'un travail sous licence ISC :

> Copyright (c) Music Technology Group, Universitat Pompeu Fabra 2019. Code developed by Jordi Pons (www.jordipons.me).
>
> Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby
> granted, provided that the above copyright notice and this permission notice appear in all copies.
>
> THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL
> IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
> INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN
> AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
> PERFORMANCE OF THIS SOFTWARE.

## FFmpeg (versions Windows et Linux)

- Dossier : `vendor/ffmpeg/`, non modifié. AIC lance `ffmpeg` et `ffprobe` comme des programmes séparés.
- Version : n8.1.3-1018-g945159fc5b, variante LGPL
- Licence : voir `vendor/ffmpeg/LICENSE.txt`
- Code source : https://github.com/FFmpeg/FFmpeg/tree/945159fc5b
- Construction : https://github.com/BtbN/FFmpeg-Builds/releases/tag/autobuild-2026-11-30-12-45

Vous pouvez remplacer ces fichiers par votre propre version de FFmpeg.

## Police Cinzel Decorative

Copyright (c) 2012 Natanael Gama. SIL Open Font License 1.1, voir `assets/fonts/OFL.txt`.

## Python et Flutter

L'application contient Python (PSF License, https://docs.python.org/3.12/license.html)
et Flutter (BSD-3-Clause, https://github.com/flutter/flutter/blob/master/LICENSE).

## Bibliothèques Python

Le texte des licences fournies par les auteurs se trouve dans les dossiers `*.dist-info` de `site-packages`.

<!-- bibliotheques:debut -->

| Bibliothèque | Licence |
|---|---|
| annotated-types | MIT |
| anyio | MIT |
| audioread | MIT |
| blake3 | CC0-1.0 OR Apache-2.0 |
| certifi | Mozilla Public License 2.0 (MPL 2.0) |
| cffi | MIT-0 |
| charset-normalizer | MIT |
| colorama | BSD License |
| decorator | BSD-2-Clause |
| deprecation | Apache Software License |
| flatbuffers | Apache Software License |
| fleep | MIT License |
| flet | Apache-2.0 |
| h11 | MIT License |
| httpcore | BSD-3-Clause |
| httpx | BSD License |
| idna | BSD-3-Clause |
| joblib | BSD-3-Clause |
| lance-namespace | Apache-2.0 |
| lance-namespace-urllib3-client | Apache-2.0 |
| lancedb | Apache Software License |
| lazy-loader | BSD-3-Clause |
| librosa | ISC License (ISCL) |
| llvmlite | BSD-2-Clause AND Apache-2.0 WITH LLVM-exception |
| msgpack | Apache-2.0 |
| narwhals | MIT |
| numba | BSD License |
| numpy | BSD License |
| oauthlib | BSD-3-Clause |
| onnxruntime | MIT License |
| packaging | Apache-2.0 OR BSD-2-Clause |
| platformdirs | MIT |
| pooch | BSD-3-Clause |
| protobuf | 3-Clause BSD License |
| pyarrow | Apache-2.0 |
| pycparser | BSD-3-Clause |
| pydantic | MIT |
| pydantic-core | MIT |
| python-dateutil | BSD License, Apache Software License |
| repath | MIT License |
| requests | Apache Software License |
| scikit-learn | BSD-3-Clause |
| scipy | BSD License |
| six | MIT License |
| soundfile | BSD License |
| soxr | LGPL-2.1-or-later |
| threadpoolctl | BSD License |
| tqdm | MPL-2.0 AND MIT |
| typing-extensions | PSF-2.0 |
| typing-inspection | MIT |
| urllib3 | MIT |

<!-- bibliotheques:fin -->
