# turborepo-cache-proxy

Proxy for a Phalanx-hosted Turborepo remote cache that exchanges Gafaelfawr auth for a cache token.

This application proxies the [Turborepo remote cache implemented by Ductors](https://github.com/ductors/turborepo-cache). With this cache deployed in [Phalanx](https://phalanx.lsst.io/), clients can use Gafaelfawr access tokens to authenticate with the cache proxy. The proxy streams the request to the Ductors cache, adding a static Bearer token for authentication.
The proxy also handles rewriting the path so that the cache is externally deployed with a URL prefix, such as `/turborepo-cache/`, while the Ductors cache expects requests at the root path (`/`).

The Turborepo cache is used by [Squareone](https://github.com/lsst-sqre/squareone) to speed up CI by caching build and test artifacts centrally across developer and CI environments.

## Development

`make init` sets up a development environment with uv and installs the lint hooks in your clone.
prek runs the hooks in `.pre-commit-config.yaml`.
`uv run --only-group=tox tox run -e lint` runs every hook, and `uv run --only-group=tox tox run -e lint,typing,py,coverage-report` runs all the checks of the `test` job in the CI workflow.

### Hook pins

Each hook repository in `.pre-commit-config.yaml` is pinned to a commit, and a comment names the tag of that commit:

```yaml
rev: 3e8a8703264a2f4a69428a0aa4dcb512790b2c8c  # frozen: v6.0.0
```

`make update-deps` runs `prek autoupdate --freeze --cooldown-days 7`, which moves each hook to its newest tag that is at least seven days old and updates the commit and the comment together.
The command also passes the tag patterns in the `PREK_EXCLUDE_TAGS` variable of the `Makefile` as `--exclude-tag` options, so that a hook doesn't move to a pre-release tag such as `v4.0.0-alpha.8` or `10.0.0b4`.
Don't run a plain `prek autoupdate`: it replaces the commits with tags, and it takes a pre-release when it is the newest tag.
The pin protects against a tag that is moved in the hook repository.
A pinned hook still installs its tool from PyPI.

### Dependency updates

`make update-deps` also updates every package in `uv.lock`, and sets `UV_VERSION` in the workflows and the uv image in the `Dockerfile` to the uv release that `uv.lock` pins.
Like the hooks, the packages and uv itself move to the newest release that is at least seven days old.
`make update` runs `make update-deps` and then `make init`.
The Periodic CI workflow runs `make update-deps` before its tests, so it tests the releases that are past the wait.

The packages that Rubin Observatory publishes are exempt from the wait, so the command takes their newest release.
They are listed in the `UV_COOLDOWN_EXEMPT` variable in the `Makefile`: safir and safir-logging.
To exempt another package, add its name to that variable.

Don't set `exclude-newer` under `[tool.uv]` in `pyproject.toml` to get the wait: it would also apply to Dependabot's uv runs and to every `uv sync`.

#### When the wait blocks a release you need

`make update-deps` can't take a release that is less than seven days old unless the package is exempt.
You see that in two ways:

- `pyproject.toml` requires such a release, because you or a Dependabot security update raised a requirement.
  `make update-deps` stops with "No solution found", and the Periodic CI workflow fails the same way, until the release is seven days old.
- `uv.lock` holds such a release and `pyproject.toml` doesn't require it, for example after a Dependabot security update of a package that only the lock names.
  `make update-deps` moves the package back to an older release.
  `uv lock --upgrade-package <name>` after `make update-deps` takes the newer release again, but the next `make update-deps` moves it back.

To keep the release, exempt the package for now and pin it, in one commit:

1. In the `Makefile`, below the `UV_COOLDOWN_EXEMPT = ...` line:

   ```make
   # Temporary: example-package 1.2.3 (released 2027-01-05).
   # Remove with its constraint in pyproject.toml after 2027-01-12:
   # https://github.com/lsst-sqre/turborepo-cache-proxy/issues/<number>
   UV_COOLDOWN_EXEMPT += example-package
   ```

2. In `pyproject.toml`, add a `[tool.uv]` table, which the file doesn't have otherwise:

   ```toml
   [tool.uv]
   # Temporary: see UV_COOLDOWN_EXEMPT in the Makefile.
   constraint-dependencies = ["example-package==1.2.3"]
   ```

   The pin is needed.
   An exempt package gets its newest release with no wait, so without the pin a later `make update-deps` could take a release that is newer than the one you checked.

3. Run `uv lock` and commit `uv.lock` with the two files.
   `uv.lock` records the constraint, and `uv lock --check` and `uv sync --locked` fail until it does.

4. Open an issue to remove both, and link it in the `Makefile` comment.

When the release is seven days old, delete the `+=` line and the constraint, and run `make update-deps`.

### Dependabot

Dependabot opens a grouped pull request each month for each of:

- the GitHub Actions;
- the Docker base image;
- the dependencies that `pyproject.toml` names, which it updates together with `uv.lock` (the `uv` updates);
- the hooks in `.pre-commit-config.yaml`, where it updates the commit and the comment of each pin together (the `pre-commit` updates).

Each of these updates waits seven days before it takes a release, like `make update-deps`.
Dependabot security updates don't wait.

Dependabot's version updates don't change these:

- A package that is only in `uv.lock`, and not named in `pyproject.toml`.
  It changes with `make update-deps` or with a Dependabot security update.
- `UV_VERSION` in the workflows and the uv image in the `Dockerfile`.
  A Dependabot pull request can raise the `uv` pin in `uv.lock`, or the version of the `uv-lock` hook, past the uv version that the workflows and the image build install.
  Nothing compares these versions, and the next `make update-deps` sets all of them.
