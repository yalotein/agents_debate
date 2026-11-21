# agents_debate

Python package for the debate engine, CLI, and commands.

| Path | What it is |
| --- | --- |
| [agents/](agents/) | Folder |
| [citations/](citations/) | Folder |
| [core/](core/) | Folder |
| [engine/](engine/) | Folder |
| [migrations/](migrations/) | SQL migrations of schema `agents_debate` (the tenant store) and their rollback twins |
| [prompts/](prompts/) | Folder |
| [providers/](providers/) | Folder |
| [server/](server/) | Folder |
| [utils/](utils/) | Folder |
| [__init__.py](__init__.py) | File |
| [__main__.py](__main__.py) | File |
| [cli.py](cli.py) | File |
| [commands.py](commands.py) | File |
| [provision.py](provision.py) | `agents-debate provision`: debate roles, limits, schema, the grants on the membership lookup |
| [migrate.py](migrate.py) | `agents-debate migrate`: applies `migrations/*.sql` as `ad_migrate` |
| [identity.py](identity.py) | Who is calling: an agents_memory bearer to a principal through `GET /am/v1/me` (cached 30 s, refusals 5 s); the pinned-key workspace rule |
| [web_session.py](web_session.py) | The browser cookie `ad_session` and the allow-listed pass-through of the 20 identity capabilities to agents_memory |
| [errors.py](errors.py) | API error codes (status, exit code); errors from agents_memory pass through unchanged |
