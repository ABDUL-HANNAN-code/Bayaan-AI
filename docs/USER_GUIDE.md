# User guide

How to start Bayaan AI is described in the [README](../README.md#quick-start).

- [The pages](#the-pages)
- [Get the best result](#get-the-best-result)
- [Captions in Google Meet and Zoom](#captions-in-google-meet-and-zoom)
- [Where your own signs are stored](#where-your-own-signs-are-stored)
- [AI help](#ai-help-optional-off-at-first)

## The pages

| Page | What it is for |
|---|---|
| **Signs to text** | Sign in front of the camera or choose a video. You get whole sentences in English and Urdu, and they can be spoken |
| **Text to signs** | Type or speak English, Urdu or Roman Urdu. An avatar signs the sentence, with hands that touch where a signer's hands touch. You can choose between six characters |
| **Dictionary** | All 788 signs with pictures, and the avatar shows each one |
| **Teach** | Teach a new sign or a whole sentence with the camera or with videos. Both neural networks are trained with it on your computer, in one to two minutes |
| **Practise** | Bayaan AI checks your signing. The set **Most used** also teaches Bayaan AI your own way of signing |
| **Meetings** | The browser extension that writes captions into your own video in Google Meet and Zoom |
| **Results** | The measured accuracy of every sign and of every test sentence |
| **Settings** | The character on the screen, day or night, animations, you (a man or a woman, left or right hand), your own names, AI help |

[`samples`](../samples) contains videos to try without a camera. The page **Signs to text** lists them under **Translate a video**.
There you can also choose a video of your own.

## Get the best result

- Put the camera at eye level. Your head, shoulders and both hands have to be in the picture.
- Have light in front of you, not behind you.
- Raise your hands, make the sign, lower them for a moment, make the next sign.
- Do **Practise, Most used** once. These are 30 signs, and Bayaan AI learns the ones that you make in your own way. In our
  tests this set-up raised the number of reliable sentences from 69 to 281.
- Spell a name letter by letter. Bayaan AI knows about 1,100 Pakistani names. If yours is read wrongly, add it under
  **Settings, Names you spell**.
- When Bayaan AI is not sure, it writes "Not sure: tea" beside the sentence and asks. Click the right sign to put it in.
- **Remember it** teaches Bayaan AI your way of making a sign. If your movement is very different from that sign, Bayaan AI
  asks first. You find everything it has learned under **Settings, Your own signs**, and can delete it
  there.
- To teach something new, open **Teach**: type the meaning, press **Start**, make the sign **once**, lower your hands, press
  **Stop**. Do this three times, then press **Train Bayaan AI**. Choose **A whole sentence** when it has more than one sign.
- If a recording is marked "Looks different from the others", delete it and record it again.
- A video of another person is read wrongly? Click the word and choose the right sign. Bayaan AI learns it and reads the video
  again. For signs that the dictionary does not have, use **Teach**, **Choose videos**.
- A thumbs up, a thumbs down, the OK ring and a wave are understood too. Hold them still for a moment.

## Captions in Google Meet and Zoom

Only the person who signs installs the extension. Everybody else in the meeting simply sees the captions.

1. Open `chrome://extensions` (in Edge `edge://extensions`) and switch on **Developer mode**.
2. Click **Load unpacked** and choose the folder `extension`.
3. Keep Bayaan AI running, open the meeting in the browser and turn your camera on. For Zoom choose **Join from your browser**.
4. Press **Start captions** in the Bayaan AI panel and sign.

The captions are painted into the picture that your camera sends, so the other people see them without installing anything.

At the start of every meeting the extension translates **My signs**. To translate somebody else in the call, choose **Another
person** in the panel and click their video. These captions go into your video too, with the line "Another participant is
signing". Choose **My signs** to go back. Only one person is translated at a time. Ask the other person first.

Try it first with the practice call on the page **Meetings**.

## Where your own signs are stored

**If you used an earlier copy:** close its black window. In `chrome://extensions` remove the extension of the old copy and load the
folder `extension` of this copy.

**What you teach is kept.** Your own signs and names are stored in `%LOCALAPPDATA%\BayaanAI`, so every newer copy finds them. A
second copy lies in the project, in `data/my_signs.json`, `my_signs.pt` (the trained layers) and `my_names.json`. On another computer Bayaan AI starts with
these. Only the points of your hands and body are stored, never a picture. The scripts in `training` do not use your own signs,
so the measured results stay the same. In a git copy, these files are ignored, so that your own recordings are not published
by mistake.

## AI help (optional, off at first)

For a sign that Bayaan AI does not recognise, it can ask Claude, an AI model by Anthropic. It sends the pictures of that one
sign together with pictures of the most similar dictionary signs. The answer is always marked as an AI suggestion.

This needs an account at https://platform.claude.com with credit. One request costs about 5 to 8 US cents (our estimate).

```
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

You can also paste an API key under **Settings**. Then switch on **Allow AI help**. The key is stored in your Windows user
folder and never in this project.

If the AI model declines a request, Anthropic passes it on to another of its models by itself. The model used here keeps
requests for 30 days.
