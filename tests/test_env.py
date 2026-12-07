import sys


def test_python_312():
    assert sys.version_info[:2] == (3, 12)


def test_imports():
    import ptsl, soundfile, yaml, streamlit, send2trash  # noqa: F401, E401
