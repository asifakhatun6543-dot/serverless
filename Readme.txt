Universal Video Downloader | Local Windows build

1. Use Extract All in Windows. Keep the extracted folder in a writable location.
2. Use 64-bit Python 3.12 on Windows 10 or 11. If needed, install Python from
   https://www.python.org/downloads/windows/ and enable Add Python to PATH.
3. Double-click Start.cmd. On first launch the script installs packages from
   PyPI in a private .venv folder. It also gets FFmpeg via imageio-ffmpeg.
4. Keep the terminal open. The local app opens at http://127.0.0.1:8765/
   To stop, press Ctrl+C in the terminal. Use Start.cmd again to restart.

Quick check
Click Try sample URL, Extract and Download. The included two-second test
video is served from this machine. Look in your user folder under
Downloads\Universal Video Downloader. The queue and history database stays
inside the storage folder next to this file. No Render account is required.

Use public, unrestricted media that you own or have permission to save.
Remote links contact the original media providers. Access can vary by link.
Some formats contain video only. A successful local sample does not guarantee
downloads from third-party platforms. Keep this app private to your computer.

Based on https://github.com/manishmakwana94/universal-video-downloader
Revision 68d1daf4a101715be68cab78e5cf8392a790b5ce. See LICENSE and UI-Licenses.txt.
Local adaptation includes prebuilt UI, local server and sample, startup and queue
fixes, public-only media checks, and no login cookie imports.
