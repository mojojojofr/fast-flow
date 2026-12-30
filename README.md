# Fast Flow

## ☕ Buy me a coffee

If Fast Flow saves you time, even a small contribution helps me keep improving it and build more open-source projects like this one.

<img src="assets/upi.png" alt="Scan with a UPI app to buy Moksh Joshi a coffee" width="200">

**UPI ID** `mokshjoshi377@oksbi`

---

**Offline English dictation for GNOME on Linux.** Hold **Ctrl + Space**, speak, and release to paste into the focused app. Fast Flow runs on your CPU and starts automatically when you sign in. No account, API key, GPU or subscription is required.

The microphone opens only during dictation. The floating bars settle into dots when you pause. Long messages are processed in the background as you speak. If no app takes the text, a **Copy** button appears near the bottom of the screen.

## Install

Use a terminal in your **GNOME desktop session** on an **x86-64 Linux** laptop or desktop. Use your regular account. The installer asks for sudo only if system packages are missing. Keep the internet connected during installation. Allow 4 GiB of free disk space for setup and around 2 GiB of available RAM for the service.

### Arch Linux · GNOME

Tested on Arch Linux with GNOME 51 and Wayland. Use an up-to-date Arch installation.

```bash
curl -fsSL https://raw.githubusercontent.com/mojojojofr/fast-flow/main/bootstrap.sh | bash
```

### Ubuntu Desktop · GNOME

Targeted at Ubuntu 26.04 LTS. The package list was checked with APT. On a stock Ubuntu installation, this command also installs curl if needed.

```bash
(command -v curl >/dev/null || (sudo apt-get update && sudo apt-get install -y curl)) && curl -fsSL https://raw.githubusercontent.com/mojojojofr/fast-flow/main/bootstrap.sh | bash
```

### Fedora Workstation · GNOME

Targeted at Fedora Workstation 44. The package list was checked with DNF. The default curl-minimal package works.

```bash
(command -v curl >/dev/null || sudo dnf install -y curl) && curl -fsSL https://raw.githubusercontent.com/mojojojofr/fast-flow/main/bootstrap.sh | bash
```

The same installer detects all three distributions. Ubuntu and Fedora still need live desktop testing. GNOME 48 introduced the [global shortcut portal](https://release.gnome.org/48/developers/index.html). On an older GNOME desktop without the global shortcut settings, use **Ctrl + Alt + Space** to toggle recording. Other desktops, immutable distributions, ARM, Windows and macOS are outside this release's targets.

### What the installer does

1. Checks the desktop and installs missing audio and graphical libraries through the system package manager.
2. Downloads a checksum-verified copy of uv, a private Python 3.12 runtime and pinned Python dependencies.
3. Downloads about 1.1 GiB of model files from Hugging Face, verifying each SHA-256 checksum. A rerun reuses verified models.
4. Registers the app, shortcuts and a systemd user service. Starts Fast Flow immediately.

You can inspect [the bootstrap script](bootstrap.sh), [the installer](install.sh) and [the package lists](dependencies.sh) before running them. To install from a downloaded source archive, extract it, open a terminal in the extracted directory and run `bash install.sh`. The installed app is independent of that directory.

## Dictate

| Action | How |
| --- | --- |
| Hold to speak | Focus a text field, hold **Ctrl + Space**, speak and release. Keep the field focused until insertion finishes. |
| Record hands-free | Press **Ctrl + Alt + Space** once to start and again to stop. By default this copies the result. Enable **Paste after toggle dictation** for automatic paste. |
| Recover a missed paste | Click **Copy** on the popup, then use **Ctrl + V** in a text field. The popup closes after 18 seconds. |
| Choose a microphone | Open **Fast Flow** from Applications and select **Microphone**. System default follows GNOME Sound. |
| Check a correction | Select **Original** to see what the recognizer returned. Select it again to see the edited version. |
| Skip cleanup | Disable **Clean up speech**. Dictionary replacements still apply. |
| Stop an accidental recording | Open Fast Flow and click **Discard**. Locking the screen discards an active recording. |

A five-minute safety timer stops a held recording and copies it without pasting. Use the toggle for longer notes. Closing the window leaves the service running until logout. GNOME may prompt for permission or flag a shortcut conflict. Check **Settings → Keyboard** if another app owns the shortcut.

## How it works

Fast Flow uses [Parakeet TDT v2](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8) for speech recognition, [DistilBERT](https://huggingface.co/stillerman/fdt-disfluency-distilbert-66m-v5) for filler removal and [Proofbird GECToR](https://huggingface.co/proofbird/gector-bert-en) for grammar. Rules also handle repeated phrases, restarts and some self-corrections. Check names, numbers and important wording. The editor can miss errors or remove intentional repetition.

The app uses Python, GTK 4, libadwaita and a separate GTK 3/Cairo overlay on XWayland. PipeWire's PulseAudio interface captures audio. The worker processes batches near pauses, then joins the results. A sentence split between batches can affect accuracy.

### Personal dictionary

Optionally create `~/.config/fast-flow/replacements.json` with recognized phrases on the left and preferred spellings on the right.

```json
{
  "fast flow": "Fast Flow",
  "pie torch": "PyTorch"
}
```

The worker reads the dictionary each time it processes a batch. Replacements are case-insensitive and match whole phrases.

## Privacy and limitations

- Installed dictation runs offline. The systemd service restricts sockets to local Unix and Netlink families. Setup and updates require network access.
- Audio and recent transcripts stay in process memory. Fast Flow does not write audio or transcript files. System swap, clipboard managers and receiving apps have their own retention behavior.
- Auto-paste replaces your clipboard and sends Ctrl+V to the currently focused app through GNOME Mutter. Avoid sensitive fields and terminals where Ctrl+V may have a different meaning.
- The popup checks whether a client requested the clipboard text. A clipboard manager or slow app can mislead this check. Fast Flow does not read the destination field. You can always copy the latest result from its window.

## Update, restore or remove

Rerun the installation command to update or reinstall. After a laptop or OS change, install again and restore `~/.config/fast-flow/` from your own backup if you customized anything. The repository contains no personal settings, audio or transcripts.

```bash
# Check or restart the background service
systemctl --user status fast-flow --no-pager
systemctl --user restart fast-flow

# Remove the app, downloaded models, launcher, shortcuts and service
bash "$HOME/.local/share/fast-flow/uninstall.sh"
```

Uninstall preserves your preferences, dictionary and shared system packages. If the app fails to start, check `journalctl --user -u fast-flow -n 30 --no-pager`. If the bars stay flat, check GNOME Sound input levels and the microphone selector.

## Development

Run `./test_install.sh` for packaging checks and `python3 test_flow.py` for the lightweight tests. For the full suite, install ffmpeg and espeak-ng, then run the following from the repository on a GNOME desktop with PulseAudio-compatible tools.

```bash
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python fetch_models.py
.venv/bin/python test_models.py
FLOW_AUDIO_TEST=1 python3 test_flow.py
```

The tests use generated speech and a virtual audio sink. To prepare an isolated runtime without registering shortcuts or a service, run `bash install.sh --prepare /path/to/new-directory` with curl, tar and sha256sum installed.

## License

Fast Flow's source code is [MIT licensed](LICENSE). The models are downloaded separately and retain their own terms. The filler model's author cautions against commercial deployment. See [third-party notices](THIRD_PARTY.md).
