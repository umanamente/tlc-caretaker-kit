window.settingsCatalog = [
  {
    id: "kit", label: "Caretaker Kit",
    sections: [
      {
        id: "wheel", label: "Quick wheel", fields: [
          {
            id: "kitSize", label: "Slot count", type: "segments", default: "8",
            options: [["4", "4"], ["8", "8"], ["12", "12"]]
          },
          {
            id: "kitConfirm", label: "Confirm selection", type: "select", default: "click",
            options: [["click", "Mouse click"], ["release", "Release opening key"]]
          },
          {
            id: "kitPointer", label: "Pointer selection", type: "segments", default: "sector",
            options: [["sector", "By sector"], ["labels", "By label"]]
          },
          {
            id: "kitKey", label: "Open quick wheel", type: "readonly", default: "F1",
            help: "The wheel responds to F1 even when Ctrl, Shift or Alt is held."
          }
        ]
      },
      {
        id: "profile", label: "Profile", fields: [
          {
            id: "kitProfile", label: "Profile name", type: "text", default: "Main",
            maxLength: 32
          },
          {
            id: "kitScale", label: "Interface scale", type: "number", default: 1,
            min: 0.75, max: 2, step: 0.05, unit: "×", help: "1.00 is the standard size."
          },
          {
            id: "kitOrder", label: "Quick-action order", type: "reorder",
            default: ["paint", "ship", "shark"],
            options: [["paint", "Paint collection"], ["ship", "Net panel"], ["shark", "Lure panel"]]
          }
        ]
      }
    ]
  },
  {
    id: "paint", label: "PaintManager",
    sections: [
      {
        id: "collection", label: "Paint collection", fields: [
          {
            id: "paintNames", label: "Show paint names", type: "toggle", default: true
          },
          {
            id: "paintSort", label: "Sort by", type: "select", default: "name",
            options: [["name", "Name"], ["colour", "Color"], ["added", "Date added"]]
          },
          {
            id: "paintDensity", label: "Grid density", type: "segments", default: "normal",
            options: [["normal", "Normal"], ["compact", "Compact"]]
          },
          {
            id: "paintRadius", label: "Ship signal range", type: "slider", default: 35,
            min: 5, max: 60, step: 1, unit: "m"
          }
        ]
      },
      {
        id: "appearance", label: "Appearance", fields: [
          { id: "paintColor", label: "Highlight color", type: "color", default: "#58BBAE" },
          {
            id: "paintTitle", label: "Collection name", type: "text", default: "Ship palette",
            maxLength: 40
          },
          {
            id: "paintNote", label: "Collection note", type: "textarea", default: "",
            maxLength: 200, help: "For example, where you used the selected shade."
          },
          {
            id: "paintDetails", label: "Sample labels", type: "multi",
            default: ["stock", "code"],
            options: [["stock", "Paint stock"], ["code", "Hex code"], ["recipe", "Recipe"]]
          }
        ]
      },
      {
        id: "controls", label: "Controls", fields: [
          { id: "paintKey", label: "Open PaintManager", type: "shortcut", default: "Ctrl+Alt+F10" },
          {
            id: "paintOpen", label: "Collection preview", type: "action",
            action: "palette", buttonLabel: "Open collection"
          }
        ]
      }
    ]
  },
  {
    id: "ship", label: "Ship Net Automation",
    sections: [
      {
        id: "net", label: "Controls", fields: [
          { id: "shipDev", label: "Developer tools", type: "toggle", default: false },
          { id: "shipKey", label: "Open net panel", type: "shortcut", default: "F4" },
          {
            id: "shipCheck", label: "Net diagnostics", type: "action", action: "diagnose",
            buttonLabel: "Check", enabledBy: "shipDev", help: "Available when developer tools are enabled."
          }
        ]
      }
    ]
  },
  {
    id: "shark", label: "SharkLure",
    sections: [
      {
        id: "lure", label: "Lure", fields: [
          {
            id: "sharkTarget", label: "Lure target", type: "segments", default: "boat",
            options: [["boat", "Barge"], ["character", "Character"]]
          },
          {
            id: "sharkDose", label: "Threat increase", type: "select", default: "10",
            options: [["1", "+1"], ["10", "+10"], ["100", "+100"], ["400", "+400"]]
          },
          {
            id: "sharkRange", label: "Observation range", type: "rangePair", default: [15, 80],
            min: 0, max: 150, step: 5, unit: "m", help: "Near and far boundaries around the target."
          }
        ]
      },
      {
        id: "controls", label: "Controls", fields: [
          { id: "sharkKey", label: "Open lure panel", type: "shortcut", default: "Ctrl+Shift+F5" },
          {
            id: "sharkSignal", label: "Test signal", type: "action", action: "signal",
            buttonLabel: "Send signal"
          }
        ]
      }
    ]
  }
];
