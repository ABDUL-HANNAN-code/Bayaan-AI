# Sources and licences

Bayaan AI stands on the work of other people. This file names them, says what was used, and what was changed.

## Sign recordings

**HFAD, the sign dictionary of the Hamza Foundation Academy for the Deaf, Lahore**, prepared and published by the
contributors of the sign-language-translator project.
Source: https://github.com/sign-language-translator/sign-language-datasets
Licence: Creative Commons Attribution 4.0, https://creativecommons.org/licenses/by/4.0/

| What was used | Where it is in this project | What was changed |
|---|---|---|
| Release v0.0.4: hand and body positions of seven people and of the dictionary videos | `models/signs_1.pt`, `models/signs_2.pt` were trained with them. `tests/data/signs.npz` holds a few of them for the automatic tests | Converted to positions relative to the shoulders |
| Release v0.0.3: the videos of the dictionary | `samples/` | Single signs were joined into sentences with a short pause in between |
| The same videos | One picture in the project report | One moment of the page **Signs to text**. The captions were written by Bayaan AI |
| The same videos | `web/assets/signs/`: six still pictures of every sign; the movements of the avatar in `motions.dat`; the points of one sentence in `web/assets/home/story.json` | Cut out, made smaller; the movements were calculated from the hand and body positions of two cameras |
| The same videos | Pictures of the app in `docs/images`, for the README | Pictures of the pages **Signs to text**, **Teach** and **Dictionary** |
| The word lists `pk-dictionary-mapping.json` and `pk-dictionary-urls.json` | `data/dictionary.json` | Limited to signs that have a video, search words added |

The everyday gestures of the avatar for words that have no sign in the dictionary (thank you, eat, drink, yes and a few
more) were drawn for this project. They are not signs of the dictionary, and the app shows them as gestures.

## Avatars

**Microsoft Rocketbox avatar library**: `Business_Female_02`, `Business_Male_01`, `Female_Adult_05`, `Business_Male_06`,
`Female_Adult_06` and `Male_Adult_15`. The names in the app (Sara, Bilal, Zara, Usman, Fatima, Ahmed) are our own.
Source: https://github.com/microsoft/Microsoft-Rocketbox
Licence: MIT, Copyright (c) Microsoft Corporation (text below)
Changed: converted to GLB, textures made smaller. The portraits in `web/assets/characters` and the sign pictures in `web/assets/home` were made with them.

## Patterns

The patterns in the style of ajrak, in `web/assets/ajrak`, were drawn for this project.

## Logo and loading animation

The lettering of the logo was supplied by the project group. The hands in `web/loading.js` are drawn for this project: their points follow
a PSL dictionary video of the sign CONVERT. The video itself is not part of the project and was not used for training.

## Fonts

- **Readex Pro**, Copyright 2018 The Readex Pro Project Authors, SIL Open Font License 1.1
- **Noto Nastaliq Urdu**, Copyright 2022 The Noto Project Authors, SIL Open Font License 1.1

The licence texts are next to the fonts in `web/fonts` and `extension/fonts`.

## Program libraries inside the project

- **three.js** 0.188.0, MIT, Copyright (c) 2010-2026 three.js authors. It is part of `web/app.js`.
- **MediaPipe body model** `models/pose_landmark_lite.tflite`, Copyright The MediaPipe Authors, Apache License 2.0 (text in
  `models/LICENSE-mediapipe.txt`), not changed. MediaPipe would download this file on first use.

## Program packages that are installed on first start

They are not part of this project. `run_windows.bat` downloads them from the Python Package Index.

| Package | Used for | Licence |
|---|---|---|
| MediaPipe 0.10.21 (Google) | finding hands and body in a picture | Apache 2.0 |
| PyTorch | the neural networks | BSD 3-Clause and others |
| OpenCV | reading pictures and videos | Apache 2.0 |
| NumPy | calculations | BSD 3-Clause |
| FastAPI, Uvicorn, websockets | the local server | MIT, BSD 3-Clause, BSD 3-Clause |
| Piper (`piper-tts`) with ONNX Runtime | the Urdu voice | GPL 3.0 or later, MIT |
| Anthropic SDK (optional) | AI help | Apache 2.0 |
| HTTPX | automatic tests | BSD 3-Clause |

Only for building `web/app.js`: **esbuild**, MIT.

**Urdu voice**: Piper voice `ur_PK/aegis_female/medium` from https://huggingface.co/rhasspy/piper-voices. Its model card names
the MIT licence. The file is in `models/voice`.

**Test recordings of another project**: *Pakistan Sign Language (PSL) Gesture Dataset* by Bakhtyar12, MIT licence,
https://huggingface.co/datasets/Bakhtyar12/Pakistani-Sign-Language. Hand and body positions from a webcam. They were used only
for a test (`training/11_evaluate.py`), never for training, and they are not in this project.

## Earlier versions of Bayaan AI

Bayaan AI began as the project FYP-PSLTS (https://github.com/devHassan007/FYP-PSLTS), which was extended up to version 2.0.
Version 3, which is now called Bayaan AI, was written from the ground up. It contains no program code, icon or trained weights of these versions. Only the
word list `data/dictionary.json` was taken over, and that comes from the public source named above. The other data sets that
version 2.0 had used (Sign Speakly, SignSpeak V2, WLPSL) were not used to train Bayaan AI.

The programming of Bayaan AI was done with the help of an AI coding assistant (Claude Code by Anthropic).

## Text of the MIT licence

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software
is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES
OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR
IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
