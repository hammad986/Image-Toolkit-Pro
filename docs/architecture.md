# Architecture

Image Toolkit Pro is structured as a local desktop application with a clear separation between GUI orchestration, image-processing logic, file utilities, and persistent settings.

```mermaid
flowchart LR
    User["User"] --> GUI["Tkinter GUI"]
    GUI --> Canvas["Image Workspace"]
    GUI --> Dialogs["Dialogs"]
    GUI --> Core["Core Engines"]
    GUI --> Utils["Utilities"]

    Core --> Drawing["Drawing"]
    Core --> Filters["Filters"]
    Core --> Transforms["Transforms"]
    Core --> Detection["Haar Detection"]
    Core --> Webcam["Webcam Engine"]
    Core --> Batch["Batch Processor"]

    Utils --> FileManager["File Manager"]
    Utils --> ImageUtils["Image Utils"]
    Utils --> Settings["Settings Manager"]

    FileManager --> Outputs["Outputs"]
    Settings --> SettingsJson["outputs/settings.json"]
    Batch --> Reports["Batch Logs and Reports"]
```

## Product Boundaries

- No cloud services
- No database
- No authentication
- No web framework
- No SaaS infrastructure

Everything runs locally.
