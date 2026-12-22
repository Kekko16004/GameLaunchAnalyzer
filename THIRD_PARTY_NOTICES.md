# Third-party notices

game-launch-strategist installs and runs the MIT-licensed project below as an internal component. Its source is **not** stored in this repository: the skill installer (`node installer/install.mjs install | update`, through `scripts/research/reach_runtime.py`) downloads the pinned release from GitHub, checks it by sha256, installs it into a private Python environment and applies the local modifications listed below.

## 1. Agent Reach

- Repository: https://github.com/Panniantong/agent-reach
- Version: `1.6.1` (release `v1.6.1`, 2026-11-01), file `agent_reach-1.6.1-py3-none-any.whl`, sha256 `6a1085cae53118c5f1271ab24041e55ec17c509932612b919208f04d10183acb`
- License: MIT. Copyright (c) 2025 Agent Eyes
- Installed in: `~/.game-launch-strategist/reach/` (`venv/` = the package and its dependencies, `home/` = its state), linked inside the skill as `tools/agent-reach`. Its own dependencies (requests, loguru, PyYAML, yt-dlp; and, when a channel needs them, OpenCLI, CloakBrowser, bilibili-cli) keep their own licences and are installed into that private folder, never globally.
- Used by: `scripts/research/reach.py` (adapter) and `scripts/research/reach_runtime.py` (install, patches, check, migration).
- Modifications (applied to the installed copy after every install/update, idempotent, each marked `GLS-PATCH:<id>`; `reach_runtime.py check` and `install.mjs doctor` verify them):
  - `home`: the state folder comes from the env `AGENT_REACH_HOME` (set by the skill to its private folder) instead of the fixed `~/.agent-reach` (`utils/paths.py`, `config.py`, `runtime/browser.py`, `runtime/sessions.py`, `runtime/state.py`).
  - `locale`: the dedicated browser takes its language from the env `REACH_BROWSER_LOCALE`, else the system language, else `en-US`, instead of the fixed `zh-CN` (`runtime/browser_watcher.py`).
  - `subs`: default YouTube subtitle languages `en,en-orig,it` instead of `zh-Hans,zh,en,en-orig` (`channels/youtube.py`).
  - `embedded`: when run by the skill (`AGENT_REACH_EMBEDDED`), no skill file or links are written into other AI tools, and `update` / `uninstall` are refused (the skill installer owns the copy) (`runtime/manage.py`).
- Messages that Agent Reach prints in Chinese are replaced by Italian text in `reach.py` before they are shown; the upstream code is not changed for that.

## 2. Barlow (font)

- Source: https://github.com/jpt/barlow, through the npm package `@fontsource/barlow` and `@fontsource/barlow-condensed`
- License: SIL Open Font License 1.1. Copyright 2017 The Barlow Project Authors
- Stored in: `scripts/app/fonts.css` (Barlow 400 and 600, Barlow Condensed 500), as embedded WOFF2
- Modifications: reduced to the characters the app uses

---

## License texts

### Agent Reach

```
MIT License

Copyright (c) 2025 Agent Eyes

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

### Barlow

```
Copyright 2017 The Barlow Project Authors (https://github.com/jpt/barlow)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
http://scripts.sil.org/OFL


-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.
```
