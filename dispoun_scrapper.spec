# dispoun_scrapper.spec
from PyInstaller.utils.hooks import collect_all, collect_submodules

streamlit_datas,  streamlit_bins,  streamlit_hidden  = collect_all('streamlit')
pandas_datas,     pandas_bins,     pandas_hidden      = collect_all('pandas')

a = Analysis(
    ['src/dispoun_scrapper/__main__.py'],
    pathex=['src'],
    binaries=streamlit_bins + pandas_bins,
    datas=streamlit_datas + pandas_datas,
    hiddenimports=(
        streamlit_hidden
        + pandas_hidden
        + collect_submodules('dispoun_scrapper')  # empaqueta todos los submódulos
    ),
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='dispoun',
    debug=False,
    strip=False,
    upx=False,        # --noupx
    console=True,
)