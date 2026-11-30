"""System registry: name -> (venv, factory)."""
SYSTEMS = {
    "chroma":             ("chroma",   "rif.adapters.chroma_control:ChromaControl", {}),
    "mem0-oss-1.0.11":    ("mem0v1",   "rif.adapters.mem0_oss:Mem0OSS", {}),
    "mem0-oss-2.2.1":     ("mem0v2",   "rif.adapters.mem0_oss:Mem0OSS", {}),
    "mem0-platform-off":  ("mem0v2",   "rif.adapters.mem0_platform:Mem0Platform", {"decay": False}),
    "mem0-platform-on":   ("mem0v2",   "rif.adapters.mem0_platform:Mem0Platform", {"decay": True}),
    "amem":               ("amem",     "rif.adapters.amem:AMem", {}),
    "langmem":            ("langmem",  "rif.adapters.langmem_adapter:LangMem", {}),
    "memoryos":           ("memoryos", "rif.adapters.memoryos_adapter:MemoryOS", {}),
}

def make(system, run_id, workdir, **extra):
    import importlib
    _, spec, kw = SYSTEMS[system]
    kw = {**kw, **{k: v for k, v in extra.items() if v is not None}}
    mod, cls = spec.split(":")
    return getattr(importlib.import_module(mod), cls)(run_id, workdir, **kw)
