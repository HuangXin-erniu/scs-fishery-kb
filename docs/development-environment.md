# Reproducible Linux development environment

This guide covers the Linux x86_64 development, retrieval and HTTP-service dependency set. It does not enable a service or scheduler. Keep environments, credentials, data, indexes, caches and run outputs outside version control.

## Interpreter and dependencies

Use CPython 3.11.18 and uv 0.13.10. `requirements-linux.lock` pins the union of `requirements-dev.txt`, `requirements-rag.txt`, and the `rag`, `service` and `dev` project extras for this platform. The RAG requirements include Docling and PyTorch; the resolved Linux packages include CUDA libraries and require substantial download and storage. No embedding model is included in the lock.

Choose a project-specific environment directory outside the repository, then run from a clean checkout:

```sh
export VENV=/absolute/path/to/project-venv
uv venv --python 3.11.18 "$VENV"
uv pip sync --python "$VENV/bin/python" requirements-linux.lock
uv pip install --python "$VENV/bin/python" --no-deps --no-build-isolation .
uv pip check --python "$VENV/bin/python"
```

Use a non-editable project installation so it remains valid after an AgentHub task worktree is removed. The installed package is not a standalone deployment: configuration files are maintained in the checkout, and the documented commands use `PYTHONPATH=src` from that checkout. Installing the project package into an environment updates that environment; do so only from the intended reviewed commit. To recreate the lock after changing input requirements, use the same target platform and interpreter and review the resulting diff:

```sh
uv pip compile --python "$VENV/bin/python" --extra rag --extra service --extra dev requirements-dev.txt requirements-rag.txt pyproject.toml -o requirements-linux.lock
```

The generated lock header can contain a local interpreter path; replace that header with a generic description before committing. Version pins target Linux x86_64 and Python 3.11; re-resolve and test for other platforms or Python versions. The lock records package versions, not distribution hashes.

## Local paths and checks

Configure `SCS_FKB_DATA_ROOT` and `SCS_FKB_RUN_ROOT` as absolute paths to the intended data and run locations. Existing local data and run artifacts are not relocated by this procedure. Do not commit actual `.env` files, API keys or data. The template `.env.example` describes settings; keep web and model access disabled unless explicitly needed.

```sh
export PATH="$VENV/bin:$PATH"
make check
uv pip check --python "$VENV/bin/python"
```

To inspect GPU availability without downloading a model, run `"$VENV/bin/python" -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"`. A `False` result or driver error requires GPU-specific investigation; the dependency lock does not guarantee GPU availability.

`make check` executes lint, formatting checks, tests and public-tree validation. Run it from the isolated task worktree, and report existing failures separately from environment issues. Some optional tests may need local fixtures or other project-specific resources; do not use private data just to make them pass.

## Service and offline boundary

For an intended configured data root, manual startup is:

```sh
export SCS_FKB_DATA_ROOT=/absolute/path/to/data
export SCS_FKB_RUN_ROOT=/absolute/path/to/runs
PYTHONPATH=src "$VENV/bin/python" scripts/serve_v2.py --host 127.0.0.1 --port 8765
# In another local shell:
curl --fail http://127.0.0.1:8765/healthz
```

Stop the server with Ctrl-C. Do not expose it publicly without a separate deployment and access-control design. The real service constructs the retriever at startup and may initialize or download an embedding model. An empty temporary data root alone is not an offline guarantee. Before starting against real resources, inspect model/index availability and network behavior; never download models or access an external model service without authorization. A health check with an injected test service validates HTTP wiring only, not real retrieval or startup.
