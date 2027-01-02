@echo off
rem Opens the editor on Direct3D 12 for a PC where Vulkan freezes on World.tscn (docs/BUGS.md, B-10).
rem Set GODOT to your Godot .exe if it is in another folder.
if not defined GODOT set "GODOT=D:\Programs\Godot\Godot_v4.8-stable_mono_win64\Godot_v4.8-stable_mono_win64.exe"
start "" "%GODOT%" --path "%~dp0.." --editor --rendering-driver d3d12
