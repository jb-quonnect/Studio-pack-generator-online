# Third-Party Licenses

The project's own code is licensed under the PolyForm Noncommercial License 1.0.0 (see [LICENSE](LICENSE)). The components below keep their own licenses.

This application uses the following open-source libraries:

## Python Libraries

### Streamlit
- **License:** Apache License 2.0
- **Homepage:** https://streamlit.io
- **Purpose:** Web application framework

### Pillow (PIL)
- **License:** HPND License (Historical Permission Notice and Disclaimer)
- **Homepage:** https://python-pillow.org
- **Purpose:** Image processing and generation

### feedparser
- **License:** BSD License
- **Homepage:** https://github.com/kurtmckee/feedparser
- **Purpose:** RSS/Atom feed parsing

### requests
- **License:** Apache License 2.0
- **Homepage:** https://requests.readthedocs.io
- **Purpose:** HTTP requests for downloading content

### gTTS (Google Text-to-Speech)
- **License:** MIT License
- **Homepage:** https://github.com/pndurette/gTTS
- **Purpose:** Fallback text-to-speech synthesis

---

## External Dependencies

### FFmpeg
- **License:** LGPL v2.1+ / GPL v2+
- **Homepage:** https://ffmpeg.org
- **Purpose:** Audio/video processing and format conversion

### Piper TTS
- **License:** MIT up to piper-tts 1.2 (rhasspy/piper); GPL-3.0 from 1.3 (OHF-Voice/piper1-gpl). The version is not pinned yet.
- **Homepage:** https://github.com/OHF-Voice/piper1-gpl
- **Purpose:** High-quality local text-to-speech synthesis

---

## Inspiration & Related Projects

### jersou/studio-pack-generator
- **License:** MIT License
- **Homepage:** https://github.com/jersou/studio-pack-generator
- **Purpose:** Original project this fork is based on (pack generation logic)
- **Notice** (kept as required by the MIT License for the portions derived from it):

```
MIT License

Copyright (c) 2021 Jérémy Soulary

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Aerion/rss-radio-france-pour-tous
- **License:** MIT License
- **Homepage:** https://github.com/Aerion/rss-radio-france-pour-tous
- **Purpose:** Inspiration for Radio France RSS feed integration

### olup/lunii-admin-web
- **License:** MIT License
- **Homepage:** https://github.com/olup/lunii-admin-web
- **Purpose:** Lunii native format specifications and USB transfer logic

---

## Fonts

The application uses system fonts (Arial, etc.) for image generation.
Users may provide their own fonts for customization.

---

## Disclaimer

This tool is provided for **personal and private use only**.
Users are solely responsible for ensuring compliance with copyright laws
regarding any content they process with this application.

The developers of this tool do not host, store, or distribute any copyrighted content.
Uploaded files are processed on the server and kept in a temporary folder. Generated packs stay downloadable for up to one hour. Automatic deletion right after download is planned (see docs/AUDIT-JURIDIQUE.md).
