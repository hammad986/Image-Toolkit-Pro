# Release Checklist

Use this checklist before publishing a GitHub Release.

## Preflight

- Confirm `VERSION` matches the release tag.
- Confirm `CHANGELOG.md` has the release notes.
- Confirm `LICENSE` is present.
- Confirm `README.md` has current screenshots, demo link, and download link.
- Confirm `utils/constants.py` has the real GitHub URL.

## Build

```powershell
.\scripts\build_exe.ps1
```

Expected output:

```text
dist\ImageToolkitPro.exe
```

## Smoke Test

- Launch `dist\ImageToolkitPro.exe`.
- Confirm splash screen appears.
- Open an image.
- Save/export an image.
- Run one transform.
- Run one detection workflow.
- Open webcam if available.
- Run one small batch job.

## GitHub Release

- Create a tag matching `VERSION`, for example `v1.0.0`.
- Upload `dist/ImageToolkitPro.exe`.
- Upload demo video or link the README demo section.
- Add release notes from `CHANGELOG.md`.
