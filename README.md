# Larry: a local AI agent for your notes

A small, private AI agent that runs on your own computer. You chat with it, it sorts what you tell it into your Obsidian vault as linked markdown notes, and it can help with code. It uses local models through [Ollama](https://ollama.com), so nothing leaves your machine unless you switch on web search or dictation.

Everything is one web page plus a tiny Python server. There is nothing to install besides Python and Ollama.

## What it does

- **Chat** with a local model. Give it a personality with a text file (see below).
- **Files your notes.** After each message it proposes where the information goes in your vault. You approve every change in the Review tab before anything is written. Existing notes are updated in place (new information merged into the right spot, outdated text corrected) and shown as a before-and-after. The previous version is kept in `Agent/.history`. New notes get `[[wikilinks]]` to existing notes, `#tags` and frontmatter.
- **Attachments.** Drag in, paste (Ctrl+V, also screenshots) or attach images, PDFs and text files. Images are described by a vision model first.
- **Vault tab.** Click a note to read it, double-click to open it in your default app.
- **Dictation** (Chrome or Edge) and **web search** (Wikipedia, or Ollama's search with an API key).
- **Code tab.** Propose changes to, or create, files in any project folder. Changes are shown as before-and-after, and originals are backed up in `.agent-backup`.
- **Animation.** An optional animated character that reacts to what the agent is doing.

## What you need

- Windows, Mac or Linux with **Python 3** ([python.org](https://www.python.org), on Windows tick "Add Python to PATH")
- **[Ollama](https://ollama.com)**, running, with at least one model pulled, for example:
    - a text model (`ollama pull ministral-3:8b`, or any chat model you like)
    - optional: a vision model (such as a Qwen VL model) for images
    - optional: a coding model (such as `qwen2.5-coder:7b`) for the Code tab
- **Chrome or Edge** (needed for dictation; the rest works in any modern browser)
- An 8 GB graphics card is enough for 7-8B models. Smaller models also work, only less well.

## Getting started

1. Download this repository and keep all the files together in one folder.
2. Make sure Ollama is running.
3. **Windows:** double-click `start-agent.bat`.  
    **Mac/Linux:** run `python3 agent-server.py` in a terminal.
4. The first time, a window asks you to choose your **vault folder**. The agent creates an `Agent` folder inside it and keeps its notes there. Your choice is remembered in `agent-config.json`.
5. Your browser opens `http://localhost:8765`. Keep the server window open while you use it.

Choose another vault: delete `agent-config.json` and start again, or run `python agent-server.py "path/to/vault"` for one session.

**Taskbar icon (Windows):** run `make-shortcut.bat`, right-click the new `Agent` shortcut and choose "Pin to taskbar".

## Give it a personality

Create `Agent/_persona.md` inside your vault and describe the character. There is an example in `examples/_persona.md`. Small models follow concrete behaviour and example lines better than backstory. The persona is used in chat only, never when notes are written. Supposedly. 
When Larry keeps track of his own persona in the vault, he is actually adding notes to remember conversations. 
Unclear if this is expected behaviour. I might have created awareness here accidentally.

## Animations (optional)

Put PNG frames (any size, 256x256 recommended) in folders inside `anim/`. They are played in numbered order.

|Folder|When it plays|
|---|---|
|`intro`|once when the page opens; its last frame is the resting pose|
|`think`|looping while the agent is working|
|`answer`|once when an answer appears|
|`idle`|after 10 seconds without activity|
|`listening`|looping while you dictate|

Other folder names and settings go in `anim/settings.json`, for example:

json

```json
{ "think": { "fps": 8 }, "idle": { "after": 20 }, "wave": { "on": "answer" } }
```

`on` can be `open`, `thinking`, `answer`, `idle` or `listening`. Add `"loop": true` to repeat. The animation only shows in windows at least 1100 pixels wide.

## Privacy and safety

- The server only listens on your own computer and only accepts requests from its own page.
- The agent writes only to the `Agent` folder in your vault and to project folders you choose. Every change needs your approval. **Notes have no undo**, so keep your vault under git or backed up.
- Web search sends your query to Wikipedia, or to ollama.com if you add an API key. Dictation in Chrome or Edge sends audio to Google or Microsoft. The PDF reader is downloaded from a CDN the first time you attach a PDF.
- Your Ollama API key is stored in your browser, not in this folder.

## Troubleshooting

- **"Cannot reach Ollama"**: open the Ollama app, then press Check connection.
- **No models in the dropdowns**: pull a model with `ollama pull`, then press Check connection.
- **Double-clicking `agent-server.py` opens an editor**: use `start-agent.bat` instead.
- **Blank or old page**: reload with Ctrl+Shift+R. The version number is next to "Agent" at the top left.