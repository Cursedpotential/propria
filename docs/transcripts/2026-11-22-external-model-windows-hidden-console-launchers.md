---
title: "External model output: running Node scripts on Windows without a console window"
source: "Pasted by Matt into Claude Code, 2026-11-22 18:50 EST, during the A2A wake watcher work"
service: unknown external chat model (Matt pasted it; service not named)
saved_by: Claude Code · Opus 5.5 · 2026-11-22
status: parked for later discussion (Matt 18:50: "File list for discussion later.")
context: "A2A wake watcher (C:/Users/matts/.a2abridge/watcher/wake-watcher.mjs) is started hidden by start-directory.ps1. Matt asked whether Rust/C++ would avoid terminal windows."
note: verbatim copy, design input only, not owner rulings
tags: [propria, tooling, windows, a2a-bridge, external-transcript, design-input]
---

For small background scripts on Windows where you just want to stop that annoying black terminal window from flashing every time it runs, you don't even need to compile anything or touch Rust/C.
Here are the easiest ways to run existing Node scripts completely invisibly, ranked from simplest to cleanest:
1. The 3-Line VBScript Wrapper (Zero Dependencies)
Windows has a built-in script host (`wscript.exe`) that runs completely silently without creating a console window. You can use a tiny `.vbs` file to launch your Node script invisibly.

1. Create a file named `run-silent.vbs` next to your script.
2. Paste this inside:
vbscript

```
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "node ""C:\path\to\your\script.js""", 0, False

```

Use code with caution.
(The `0` tells Windows to hide the window completely; `False` tells it not to wait for the script to finish).
3. Double-click `run-silent.vbs` (or point Windows Task Scheduler / your startup folder to it). Zero flash.

2. A Tiny C Wrapper (If you want a real `.exe`)
If you actually want a native `.exe` wrapper so you can pin it, name it properly in Task Manager, or distribute it without `.vbs` files, a 10-line C program compiled as a Windows GUI app will never open a console.
Save this as `launcher.c`:
c

```
#include <windows.h>

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    STARTUPINFOA si = { sizeof(si) };
    PROCESS_INFORMATION pi;
    
    // CREATE_NO_WINDOW prevents the console flash completely
    if (CreateProcessA(NULL, "node C:\\path\\to\\script.js", NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) {
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    }
    return 0;
}

```

Use code with caution.
Compile it with GCC/MinGW using `-mwindows` (or MSVC with `/SUBSYSTEM:WINDOWS`):
bash

```
gcc launcher.c -o MyBackgroundTask.exe -mwindows

```

Use code with caution.
Because it uses `WinMain` and `CREATE_NO_WINDOW`, Windows treats it as a GUI app and never allocates a console.
3. Bun Compile (Single Standalone `.exe`)
If your AI-generated scripts have `npm` dependencies and you want everything bundled into one single `.exe` with no `node_modules` folder:
bash

```
bun build ./script.js --compile --windows-hide-console --outfile MyScript.exe

```

Use code with caution.
It runs natively, includes the runtime, and bakes the "no console window" flag directly into the binary header.
Which one should you pick?

* Use the `.vbs` trick if you iterate on the AI scripts often—you can edit `script.js` freely without ever recompiling a wrapper.
* Use Bun `--compile` if you want a clean, portable `.exe` with zero external files.

Are you triggering these scripts via Task Scheduler, startup, or double-clicking, and do you need a quick way to kill or monitor them in the background (like a system tray icon)?
