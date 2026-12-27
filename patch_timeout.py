import pathlib, re
files = ["api.py","api/index.py","api/debug.py","api/holdings.py","api/forecast.py","api/alert.py","api/reliance.py","api/qubit.py"]
patch = """obj = SmartConnect(api_key=os.getenv("API_KEY"))
# patch AngelOne timeout 7s->20s
try:
    import SmartApi.smartConnect as sc
    _orig_post = sc.requests.post
    def _patched_post(*args, **kwargs):
        kwargs['timeout'] = 20
        return _orig_post(*args, **kwargs)
    sc.requests.post = _patched_post
except: pass
"""
for f in files:
    p = pathlib.Path(f)
    if not p.exists(): continue
    t = p.read_text()
    if "_patched_post" in t: continue
    t = t.replace('obj = SmartConnect(api_key=os.getenv("API_KEY"))', patch)
    t = t.replace('obj=SmartConnect(api_key=os.getenv("API_KEY"))', patch)
    p.write_text(t)
    print(f"patched {f}")
