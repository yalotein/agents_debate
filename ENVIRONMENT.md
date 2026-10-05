# Conda Environment

The project uses a conda environment `agents_debate`.

## Activate the environment

```bash
conda activate agents_debate
```

## Installed package versions

```
langgraph            1.2.9
langgraph-checkpoint 4.1.1
langgraph-prebuilt   1.1.0
langgraph-sdk        0.4.2
langchain-anthropic  1.4.8
langchain-core       1.5.0
langchain-openai     1.3.5
langchain-protocol   0.0.18
pydantic             2.13.4
pydantic_core        2.46.4
```

## Notes

- Dependency floors, caps (`langgraph <1.0`, `langchain-core <0.4`), and the
  optional `server`/`gui`/`memory` extras live in `pyproject.toml`;
  `requirements.txt` installs `-e .[server,gui,memory,dev]` from it.
