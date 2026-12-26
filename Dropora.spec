# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [
    ('assets', 'assets'),
    ('engines\\7zip', 'engines\\7zip'),
    ('LICENSE', '.'),
    ('LICENSES', 'LICENSES'),
    ('THIRD_PARTY_NOTICES.md', '.'),
    ('CHANGELOG.md', '.'),
]
binaries = []
hiddenimports = ['PyQt5.QtSvg', 'PyQt5.QtPrintSupport', 'PyQt5.QtNetwork', 'pillow_heif', 'psd_tools', 'fitz', 'pdf2docx', 'docx', 'docx.shared', 'cv2', 'numpy', 'qrcode', 'win32com.client', 'pythoncom', 'filee_core.win7_compat', 'filee_core.logging_utils', 'filee_core.archive_ops', 'filee_core.output_naming', 'filee_core.icons', 'filee_core.i18n', 'filee_core.profiles', 'filee_core.converters', 'filee_core.file_ops', 'filee_core.tools_ui', 'filee_core.donut_menu', 'filee_core.toast', 'filee_core.main_window', 'filee_core.theme_tokens', 'filee_core.glass', 'filee_core.motion', 'filee_core.dialog_common', 'filee_core.crop_tool', 'filee_core.widgets', 'filee_core.queue_panel', 'filee_core.presets', 'filee_core.date_shift', 'filee_core.system_check', 'filee_core.downloads', 'filee_core.engine_setup', 'filee_core.update_ui', 'filee_core.ocr', 'filee_core.image_edits', 'filee_core.menu_order', 'filee_core.about_page', 'filee_core.features', 'filee_core.extra_actions', 'filee_core.extra_ops', 'filee_core.pdf_sign', 'filee_core.metadata_tool', 'pyzstd', 'certifi']
tmp_ret = collect_all('py7zr')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


block_cipher = None


a = Analysis(
    ['filee_win7.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
# Do not ship Microsoft Visual C++/Universal CRT redistributable DLLs in the
# application-local folder. Users must install the compatible Microsoft
# runtime using Microsoft's installer and terms.
_microsoft_runtime_names = {
    'ucrtbase.dll',
    'vcruntime140.dll',
    'vcruntime140_1.dll',
}
a.binaries = [
    item for item in a.binaries
    if item[0].replace('\\', '/').rsplit('/', 1)[-1].lower() not in _microsoft_runtime_names
    and not item[0].replace('\\', '/').rsplit('/', 1)[-1].lower().startswith('api-ms-win-crt-')
]
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Dropora',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version_info.txt',
    icon=['assets\\filee.ico'],
    manifest='win7_compat.manifest',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Dropora',
)
