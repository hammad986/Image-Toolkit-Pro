# Architecture Explanation

## Simple Explanation

Image Toolkit Pro is organized like a real desktop product instead of one large script.

The app has three main responsibilities:

- The **GUI layer** shows windows, menus, dialogs, buttons, canvas previews, metadata, and status messages.
- The **core layer** performs image editing, drawing, filters, detection, webcam handling, recording, and batch processing.
- The **utility layer** handles files, image conversions, constants, settings, and reusable support logic.

This separation means the interface can stay clean while the computer vision logic remains reusable and easier to test. A button click in the GUI does not directly contain OpenCV algorithms. It calls a focused function from the core layer, updates the display, updates metadata, and records history when needed.

## Technical Explanation

Image Toolkit Pro follows a modular desktop architecture built around separation of concerns.

`gui/` contains Tkinter-facing components such as the application shell, toolbar, canvas, dialogs, splash screen, metadata panel, and menu callbacks. This layer coordinates user intent, preview dialogs, status updates, and display refreshes.

`core/` contains the processing engines:

- `drawing.py` for annotation primitives
- `transforms.py` for crop, resize, rotate, flip, brightness, and contrast
- `filters.py` for OpenCV image-processing operations
- `detection.py` for Haar cascade loading, cached detectors, overlays, and statistics
- `webcam.py` for camera lifecycle, frame reads, FPS, screenshots, recording, and session stats
- `batch_processor.py` for folder workflows, progress, cancellation, logs, and reports

`utils/` contains reusable infrastructure:

- `file_manager.py` validates image paths and save/export operations
- `image_utils.py` converts between OpenCV, PIL, and Tkinter image formats
- `settings_manager.py` persists preferences, recent files, and session state
- `constants.py` centralizes app metadata, supported formats, paths, and version data

The image editor maintains current image state, display state, history stacks, dirty tracking, and current file path. Destructive image operations push snapshots to the undo stack before committing. Preview operations do not enter history. Batch workflows and webcam frames remain independent from editor history.

The result is a codebase that demonstrates maintainability, product thinking, and practical OpenCV engineering without unnecessary backend or cloud infrastructure.

## Interview Explanation

"I designed Image Toolkit Pro as a local desktop product, not as a collection of OpenCV scripts. The architecture separates Tkinter UI code from image-processing logic. The GUI layer handles user interaction, dialogs, rendering, and status updates. The core layer contains reusable modules for drawing, transforms, filters, detection, webcam, recording, and batch jobs. The utility layer handles file validation, image conversion, settings, constants, and metadata.

This helped avoid a god class and made each feature easier to extend. For example, face detection is implemented in `core/detection.py`, so it can be reused by the image editor, webcam live detection, and batch detection without duplicating cascade logic. Similarly, batch processing reuses existing transform and filter functions instead of creating separate implementations.

I also treated state management as a first-class design problem. Destructive edits push full-resolution image snapshots to a bounded undo stack, while previews, webcam frames, and batch jobs do not pollute editor history. That makes undo/redo predictable and keeps memory controlled.

The overall goal was to demonstrate that I can take a basic OpenCV idea and turn it into a reliable, understandable, release-ready desktop application."
