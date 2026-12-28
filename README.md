<div align="center">

<img src="web/assets/logo.svg" alt="Bayaan AI logo" height="130">

# Bayaan AI

**A two-way translator for Pakistani Sign Language (PSL)**

ہاتھوں سے بولیں، سب سمجھیں

![Python 3.11 | 3.12](https://img.shields.io/badge/Python-3.11_%7C_3.12-1b2a8a?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-own_networks-b01e2f?logo=pytorch&logoColor=white)
![Windows 10 | 11](https://img.shields.io/badge/Windows-10_%7C_11-1b2a8a)
![788 signs](https://img.shields.io/badge/Dictionary-788_signs-b01e2f)
![Runs offline](https://img.shields.io/badge/Runs-on_your_computer-1b2a8a)

[Quick start](#quick-start) · [Features](#features) · [Results](#results) · [How it works](#how-it-works) · [User guide](docs/USER_GUIDE.md) · [Project report](docs/Project%20report.pdf)

<img src="docs/images/home.jpg" alt="Start page of Bayaan AI: a 3D character greets in sign language" width="860">

</div>

## About

Many deaf people in Pakistan use Pakistani Sign Language, but most hearing people cannot read it. Bayaan AI translates in both
directions: it reads signs from a webcam or a video and writes **whole sentences in English and Urdu**, and it turns typed or
spoken text into signs, shown by a 3D character.

The recognition uses our own neural networks. They were trained on a laptop without a graphics card, and the app runs on such a
laptop too. The camera pictures stay on your computer, unless you switch on the
optional [AI help](docs/USER_GUIDE.md#ai-help-optional-off-at-first), which is off at first.

*Bayaan* (بیان) is Urdu for "statement" or "to express".

## Features

<table>
<tr>
<td width="50%" valign="top">
<h3>Signs to text</h3>
<p>Sign in front of the camera or choose a video. You get full sentences in English and Urdu, and they can be spoken. When the app is not sure, it says so and asks.</p>
<img src="docs/images/signs-to-text.jpg" alt="A video is read as: Where is the hospital?" width="100%">
</td>
<td width="50%" valign="top">
<h3>Text to signs</h3>
<p>Type or speak English, Urdu or Roman Urdu. A 3D character signs the sentence in the word order of PSL. There are six characters.</p>
<img src="docs/images/text-to-signs.jpg" alt="The character signs: I want to go to the hospital" width="100%">
</td>
</tr>
<tr>
<td width="50%" valign="top">
<h3>Teach</h3>
<p>Record a new sign or a whole sentence three times, or use videos. Both networks are then trained with it on your computer, in one to two minutes.</p>
<img src="docs/images/teach.jpg" alt="The page Teach after a training" width="100%">
</td>
<td width="50%" valign="top">
<h3>Meetings</h3>
<p>A browser extension writes your signs as captions into your own video in Google Meet and Zoom. The other people install nothing.</p>
<img src="docs/images/meetings.jpg" alt="Captions in a video call" width="100%">
</td>
</tr>
<tr>
<td width="50%" valign="top">
<h3>Dictionary</h3>
<p>All 788 signs with pictures, in English and Urdu. The character shows each one.</p>
<img src="docs/images/dictionary.jpg" alt="The dictionary" width="100%">
</td>
<td width="50%" valign="top">
<h3>Practise and Results</h3>
<p>The app checks your signing. The page Results shows the measured accuracy of every sign and every test sentence.</p>
<img src="docs/images/results.jpg" alt="The page Results" width="100%">
</td>
</tr>
</table>

## Quick start

You need Windows 10 or 11, [Python 3.11 or 3.12](https://www.python.org/downloads/) (64-bit), Chrome or Edge, and a webcam.

```bash
git clone https://github.com/ABDUL-HANNAN-code/pakistani-sign-language-translator.git
```

Or press **Code**, **Download ZIP** on this page and extract it (about 190 MB).

1. Open the folder and double-click **`run_windows.bat`**.
2. Your browser opens Bayaan AI. Keep the black window open while you use it.

The first start downloads about 450 MB of Python packages and can take ten minutes or more. Later starts take less than a minute
and work offline. Only speech input needs the internet, because the browser does it.

**No camera?** Open **Signs to text**, **Translate a video**, and choose one of the videos in [`samples`](samples).

Tips for good results, the browser extension and teaching new signs are explained in the [user guide](docs/USER_GUIDE.md).

## Results

Every number comes from people whose recordings the tested networks had never seen.

| Test | Right | From person to person | Tests |
|---|---|---|---|
| Single signs, all 788, first guess | **90.6%** | 86.3% to 95.2% | 5,885 |
| Single signs, right sign among the first five | **97.5%** | 95.9% to 99.2% | 5,885 |
| Whole sentences, a short pause after each sign | **89.6%** | 70.1% to 97.7% | 2,646 |
| Whole sentences without a pause | **79.1%** | 59.3% to 90.0% | 2,592 |
| Whole sentences from the clips of the public dictionary | **65.8%** | several people | 441 |
| Spelled names from our name list | **84.4%** | 53.3% to 100.0% | 180 |
| Single signs, camera looking up from below | **73.4%** | 51.3% to 81.7% | 5,097 |

Precision 91.5%, recall 90.6%, F1-score 0.905 over all 788 signs. A sentence counts as right only if the English **and** the Urdu
text are exactly the intended ones. The test sentences were joined by the computer from single recordings of one person.

**A harder test.** We also read webcam recordings of [another project](THIRD_PARTY.md), in which many signs are probably made in
another way. The app was right for 34.5% of 650 letters and only 6.6% of 959 words. Teaching helps here. With recordings from the
same test, measured before and after three other recordings of each sign were taught:

| | Before teaching | After teaching |
|---|---|---|
| 19 words, 380 recordings | 5.3% | **90.3%** |
| 13 Urdu letters, 260 recordings | 34.6% | **83.5%** |

All details, tables and the scripts to repeat the tests are in [`training`](training/README.md) and in the
[project report](docs/Project%20report.pdf).

## How it works

<img src="docs/images/how-it-works.png" alt="Signs to text: camera, tracking, two networks, search, grammar, English and Urdu. Text to signs: text or speech, understand, sign order, movements, joining, 3D character" width="100%">

- **Tracking:** MediaPipe finds the points of the hands and the body. Each sign becomes 32 moments with 288 numbers.
- **Networks:** two networks of our own design (SignNet, convolution and attention, about 2.5 million weights each).
- **Search:** a Viterbi search with a bigram language model finds the most likely order of signs. Grammar rules make the sentence.
- **Training data:** 10,983 recordings of 788 signs, from seven people and from the clips of a public dictionary (HFAD, CC BY 4.0).
- **Training:** 18 to 94 minutes for each network on an Intel i5-7300U with two cores and no graphics card.
- **Speed:** on the same laptop, a word appears less than half a second after the hands go down.
- **Teaching:** the upper layers of both networks are fine-tuned. Old recordings are repeated so that nothing is forgotten, and
  wrong examples are shown so that a part of a sentence is not read as the whole sentence.

**Built with** Python, PyTorch, MediaPipe, OpenCV, FastAPI, WebSocket, JavaScript, three.js, Chrome Extension (Manifest V3), Piper.

## Project structure

```
├── backend/          local server, live camera sessions, voices
│   ├── engine/       from the picture to the signs: tracking, networks, search, teaching
│   └── language/     from signs to English and Urdu sentences, and back
├── web/              the web app (src is the source, app.js is built from it)
├── extension/        captions for Google Meet and Zoom
├── models/           trained networks, Urdu voice
├── data/             dictionary, language model, measured accuracy
├── samples/          videos to try without a camera
├── training/         how the networks were trained and tested, step by step
├── tests/            automatic tests
├── docs/             user guide, project report, list of signs and sentences
├── run_windows.bat   starts Bayaan AI
└── run_tests.bat     runs the tests
```

## Tests

Start Bayaan AI once, so that the packages are installed. Then double-click **`run_tests.bat`**. It runs 66 automatic tests of the
recognition, the sentence search, the grammar, teaching, the server and the project files.

## Limits

- It knows the 788 signs of the dictionary. Some common words, such as "water" or "thank you", are not in it, but they can be taught.
- People who sign in another way than the dictionary are often read wrongly until their signs are taught.
- It works best with a short pause after each sign.
- Facial expressions, which are part of the grammar of sign languages, are not read.
- It has not been tested with deaf users or in a meeting with real participants yet.
- It is a student project. Do not rely on it for medical, legal or emergency matters.

## Team

Air University Islamabad, 2026

- Abdul Hannan Muzaffar ([@ABDUL-HANNAN-code](https://github.com/ABDUL-HANNAN-code))
- M Ahmed
- Abdul Sami
- Siraj Ali

The programming was done with the help of an AI coding assistant (Claude Code).

## Sources and licences

Bayaan AI uses the sign recordings of the **Hamza Foundation Academy for the Deaf, Lahore**, published by the
[sign-language-translator](https://github.com/sign-language-translator/sign-language-datasets) project (CC BY 4.0), and the
**Microsoft Rocketbox** characters (MIT). All sources, changes and licences are listed in [THIRD_PARTY.md](THIRD_PARTY.md).

Bayaan AI replaces our first prototype in this repository, which used Random Forest and LSTM models for 12 signs. It is still
available [in the history](https://github.com/ABDUL-HANNAN-code/pakistani-sign-language-translator/tree/e93e613).
