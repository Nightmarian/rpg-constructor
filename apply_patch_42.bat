@echo off
chcp 65001 >nul
where python >nul 2>nul && (python apply_patch_42.py) || (py apply_patch_42.py)
