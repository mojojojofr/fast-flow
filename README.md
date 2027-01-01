# Fast Flow

## ☕ Buy me a coffee

If Fast Flow saves you time, even a small contribution helps me keep improving it and build more open-source projects like this one.

<img src="assets/upi.png" alt="Scan with a UPI app to buy Moksh Joshi a coffee" width="200">

**UPI ID** `mokshjoshi377@oksbi`

---

**Offline English dictation for GNOME on Linux.** Hold **Ctrl + Space**, speak, and release to paste into the focused app. Fast Flow runs on your CPU and starts automatically when you sign in. No account, API key, GPU or subscription is required.

The microphone opens only during dictation. The floating bars settle into dots when you pause. Long messages are processed in the background as you speak. If no app takes the text, a **Copy** button appears near the bottom of the screen.

## New in 0.2.0

- Hold **left + right mouse buttons** together to speak. Release either one to finish.
- A second release check stops **Ctrl + Space** dictation if GNOME misses the usual release signal.
- Cleanup handles more false starts, repeated fillers and corrections. For example, “I want to, um, I need to leave” becomes “I need to leave.”

## Install

**Sign out and back in once after installing or upgrading** to load Fast Flow Holds. The standalone installer and the Ubuntu app's first launch enable this GNOME Shell extension automatically on GNOME 50 and 51. It provides mouse dictation and the backup keyboard release check. If you disabled extensions, enable **Fast Flow Holds** in Extensions. Other GNOME versions still get the text cleanup improvements.

Use a terminal in your **GNOME desktop session** on an **x86-64 Linux** laptop or desktop. Use your regular account. The installer asks for sudo only if system packages are missing. Keep the internet connected during installation. Allow 4 GiB of free disk space for setup and around 2 GiB of available RAM for the service.

### Arch Linux · GNOME

Tested on Arch Linux with GNOME 51 and Wayland. Use an up-to-date Arch installation.

```bash
curl -fsSL https://raw.githubusercontent.com/mojojojofr/fast-flow/main/bootstrap.sh | bash
```

### Ubuntu Desktop · GNOME

[**Download Fast Flow 0.2.0-1 for Ubuntu (.deb, amd64)**](https://raw.githubusercontent.com/mojojojofr/fast-flow/main/dist/fast-flow_0.2.0-1_amd64.deb)

For Ubuntu Desktop 26.04 LTS, open the downloaded package in App Center, install it, then open **Fast Flow** from Applications. Keep the terminal open while it downloads the Python libraries and about 1.1 GiB of models. You can close it once the Fast Flow window appears. Future sessions start automatically at login.

Or paste this command into a GNOME terminal. Only APT needs administrator privileges.

```bash
sudo apt update && sudo apt install -y curl && \
curl -fL --retry 3 https://raw.githubusercontent.com/mojojojofr/fast-flow/main/dist/fast-flow_0.2.0-1_amd64.deb -o fast-flow_0.2.0-1_amd64.deb && \
echo 'f266cd83d6bb7577d28a6be7b737e5365bb0de8853916ea8c62bd05cb09c5d6f  fast-flow_0.2.0-1_amd64.deb' | sha256sum -c - && \
sudo apt install -y ./fast-flow_0.2.0-1_amd64.deb && fast-flow
```

**If setup stops**, run `fast-flow` again as your normal user. The installer reuses verified files and tries to resume partial model downloads. Run `fast-flow --prepare` to recheck the models. Setup needs access to PyPI and Hugging Face. If you need help, [report an issue](https://github.com/mojojojofr/fast-flow/issues) with your Ubuntu version and the last error, omitting any private information.

Already installed with the standalone script? Keep that installation or run `bash ~/.local/share/fast-flow/uninstall.sh` before switching. Switching downloads the models again. Personal preferences are retained.

The package uses Ubuntu's Python in an isolated environment. APT dependency resolution, package unpacking, model verification, offline transcription and virtual display startup were tested on Ubuntu 26.04. Simulated mouse and keyboard releases passed on GNOME Shell 50 in Ubuntu and 51 on Arch. Physical mouse and microphone testing on Ubuntu is still pending.

### Fedora Workstation · GNOME

Targeted at Fedora Workstation 44. The package list was checked with DNF. The default curl-minimal package works.

```bash
(command -v curl >/dev/null || sudo dnf install -y curl) && curl -fsSL https://raw.githubusercontent.com/mojojojofr/fast-flow/main/bootstrap.sh | bash
```

The standalone script also supports Ubuntu. Fedora still needs live desktop testing. GNOME 48 introduced the [global shortcut portal](https://release.gnome.org/48/developers/index.html). On an older GNOME desktop without the global shortcut settings, use **Ctrl + Alt + Space** to toggle recording. Other desktops, immutable distributions, ARM, Windows and macOS are outside this release's targets.

### What the standalone installer does

1. Checks the desktop and installs missing audio and graphical libraries through the system package manager.
2. Downloads a checksum-verified copy of uv, a private Python 3.12 runtime and pinned Python dependencies.
3. Downloads about 1.1 GiB of model files from Hugging Face, verifying each SHA-256 checksum. A rerun reuses verified models.
4. Registers the app, shortcuts and a systemd user service. Starts Fast Flow immediately.

You can inspect [the bootstrap script](bootstrap.sh), [the installer](install.sh) and [the package lists](dependencies.sh) before running them. To install from a downloaded source archive, extract it, open a terminal in the extracted directory and run `bash install.sh`. The installed app is independent of that directory.

## Dictate

| Action | How |
| --- | --- |
| Hold to speak | Focus a text field, hold **Ctrl + Space**, speak and release. Keep the field focused until insertion finishes. |
| Dictate with the mouse | Point at the text field. Press both buttons within 220 ms, hold, then release either. The first click can still move the cursor or open a menu, so press left slightly before right. |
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

- Fast Flow Holds checks left and right button events and watches for Ctrl or Space releases during keyboard dictation. It sends hold and release signals to Fast Flow over the local session bus. It does not store keystrokes.
- Installed dictation runs offline. The systemd service restricts sockets to local Unix and Netlink families. Setup and updates require network access.
- Audio and recent transcripts stay in process memory. Fast Flow does not write audio or transcript files. System swap, clipboard managers and receiving apps have their own retention behavior.
- Auto-paste replaces your clipboard and sends Ctrl+V to the currently focused app through GNOME Mutter. Avoid sensitive fields and terminals where Ctrl+V may have a different meaning.
- The popup checks whether a client requested the clipboard text. A clipboard manager or slow app can mislead this check. Fast Flow does not read the destination field. You can always copy the latest result from its window.

## Update, restore or remove

For Ubuntu packages, download the newer `.deb`, install it with APT, and run `fast-flow` again. To remove the package, run `fast-flow --unregister && sudo apt remove fast-flow`. The downloaded files stay in `~/.local/share/fast-flow-deb/` and can be deleted after removal.

For standalone installations, rerun the installation command to update or reinstall. After a laptop or OS change, install again and restore `~/.config/fast-flow/` from your own backup if you customized anything. The repository contains no personal settings, audio or transcripts.

```bash
# Check or restart the background service
systemctl --user status fast-flow --no-pager
systemctl --user restart fast-flow

# Standalone installation only — remove the app, models, launcher, shortcuts and service
bash "$HOME/.local/share/fast-flow/uninstall.sh"
```

Uninstall preserves your preferences, dictionary and shared system packages. If the app fails to start, check `journalctl --user -u fast-flow -n 30 --no-pager`. If the bars stay flat, check GNOME Sound input levels and the microphone selector.

## Development

Build the Ubuntu package with `bash packaging/build-deb.sh` on Ubuntu with dpkg-deb installed. The output goes in `dist/`. Run `python3 test_holds.py` for shortcut checks and `python3 test_download.py` for resume and checksum tests.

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
